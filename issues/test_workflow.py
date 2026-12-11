from io import BytesIO
from datetime import timedelta
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, WORKER, ensure_role_groups
from .models import Department, Issue, IssueUpdate, WorkOrder
from .workflow import (
    acknowledge_order,
    assign_worker,
    complete_order,
    create_work_orders,
    log_event,
    plan_rework,
    start_order,
    sync_issue_status,
    verify_issue,
)


class WorkflowTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.department = Department.objects.create(name='Facilities', description='Building support')
        self.other_department = Department.objects.create(name='IT', description='Technology support')
        self.reporter = User.objects.create_user(username='reporter', password='test-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        self.manager = User.objects.create_user(username='manager', password='test-password-123')
        self.manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.manager, department=self.department)
        self.other_manager = User.objects.create_user(username='other-manager', password='test-password-123')
        self.other_manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.other_manager, department=self.other_department)
        self.worker = User.objects.create_user(username='worker', password='test-password-123')
        self.worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.worker, department=self.department)
        self.worker_b = User.objects.create_user(username='worker-b', password='test-password-123')
        self.worker_b.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.worker_b, department=self.department)
        self.other_worker = User.objects.create_user(username='other-worker', password='test-password-123')
        self.other_worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.other_worker, department=self.other_department)
        self.unavailable_worker = User.objects.create_user(username='unavailable', password='test-password-123')
        self.unavailable_worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.unavailable_worker, department=self.department, is_available=False)
        self.admin = User.objects.create_superuser(username='admin', password='test-password-123')
        self.issue = Issue.objects.create(
            title='Broken heating',
            description='Heating stopped working in the north room.',
            location='North room',
            created_by=self.reporter,
        )
        self.media_directory = TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)

    def route(self):
        return create_work_orders(
            self.admin,
            self.issue,
            [(self.department, 'Inspect and repair the heating system.')],
        )[0]

    def acknowledge(self, order=None):
        return acknowledge_order(self.manager, order or self.route())

    def assign(self, order, *, worker=None, deadline=None, reason=''):
        return assign_worker(
            self.manager,
            order,
            worker or self.worker,
            deadline or timezone.now() + timedelta(days=2),
            reason=reason,
        )

    def assigned_order(self):
        order = self.route()
        self.acknowledge(order)
        return self.assign(order)

    def started_order(self):
        order = self.assigned_order()
        return start_order(self.worker, order)

    def completed_order(self):
        order = self.started_order()
        return complete_order(self.worker, order, 'Replaced the faulty thermostat.')

    def image_upload(self):
        image_data = BytesIO()
        Image.new('RGB', (8, 8), color='navy').save(image_data, format='PNG')
        return SimpleUploadedFile('resolution.png', image_data.getvalue(), content_type='image/png')

    def test_full_manual_lifecycle_records_statuses_and_audit(self):
        order = self.route()
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.OPEN)
        self.assertEqual(self.issue.routing_method, Issue.RoutingMethod.MANUAL)
        self.assertEqual(order.status, WorkOrder.Status.PENDING_ASSIGNMENT)
        route_event = IssueUpdate.objects.get(action='issue_routed')
        self.assertEqual(route_event.previous_status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(route_event.new_status, Issue.Status.OPEN)

        acknowledged = self.acknowledge(order)
        self.assertIsNotNone(acknowledged.acknowledged_at)
        assigned = self.assign(order)
        self.assertEqual(assigned.status, WorkOrder.Status.ASSIGNED)
        self.assertEqual(assigned.assigned_to, self.worker)
        self.assertIsNotNone(assigned.assigned_at)

        started = start_order(self.worker, assigned)
        self.assertEqual(started.status, WorkOrder.Status.IN_PROGRESS)
        self.assertIsNotNone(started.started_at)
        completed = complete_order(self.worker, started, 'Replaced the faulty thermostat.')
        self.assertEqual(completed.status, WorkOrder.Status.COMPLETED)
        self.assertIsNotNone(completed.completed_at)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.AWAITING_VERIFICATION)
        verification_time = self.issue.awaiting_verification_at
        self.assertIsNotNone(verification_time)

        verified = verify_issue(self.reporter, self.issue, accepted=True)
        self.assertEqual(verified.status, Issue.Status.CLOSED)
        self.assertIsNotNone(verified.closed_at)
        self.assertEqual(verified.awaiting_verification_at, verification_time)
        actions = set(self.issue.updates.values_list('action', flat=True))
        self.assertTrue({'issue_routed', 'order_acknowledged', 'worker_assigned', 'work_started', 'work_completed', 'issue_verified'} <= actions)

    def test_multi_department_parent_waits_for_every_required_order_before_verification(self):
        first_order, second_order = create_work_orders(
            self.admin,
            self.issue,
            [
                (self.department, 'Repair the classroom air-conditioning unit.'),
                (self.other_department, 'Check the unit power supply.'),
            ],
        )

        for order, manager, worker in (
            (first_order, self.manager, self.worker),
            (second_order, self.other_manager, self.other_worker),
        ):
            acknowledge_order(manager, order, severity=self.issue.severity)
            assign_worker(manager, order, worker, timezone.now() + timedelta(days=2))
            start_order(worker, order)
            complete_order(worker, order, 'Completed the assigned synthetic repair.')
            self.issue.refresh_from_db()
            if order == first_order:
                self.assertEqual(self.issue.status, Issue.Status.IN_PROGRESS)
                with self.assertRaises(ValidationError):
                    verify_issue(self.reporter, self.issue, accepted=True)

        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.AWAITING_VERIFICATION)
        self.assertEqual(self.issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED).count(), 2)
        verify_issue(self.reporter, self.issue, accepted=True)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.CLOSED)

    def test_routing_requires_admin_manual_mode_active_department_and_manager(self):
        with self.assertRaises(PermissionDenied):
            create_work_orders(self.manager, self.issue, [(self.department, 'Inspect')])
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [(self.department, 'Inspect')], routing_method=Issue.RoutingMethod.AI_DIRECT)
        no_manager_department = Department.objects.create(name='Electrical', description='Electrical support')
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [(no_manager_department, 'Inspect')])

        self.other_manager.is_active = False
        self.other_manager.save(update_fields=['is_active'])
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [(self.other_department, 'Inspect')])

        inactive_department = Department.objects.create(name='Closed', description='Inactive', is_active=False)
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [(inactive_department, 'Inspect')])
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [(self.department, '   ')])
        self.assertFalse(WorkOrder.objects.exists())

    def test_routing_rejects_manager_account_with_conflicting_role_groups(self):
        department = Department.objects.create(name='Security', description='Security')
        conflicted_manager = get_user_model().objects.create_user(
            username='conflicted-manager', password='test-password-123',
        )
        conflicted_manager.groups.add(Group.objects.get(name=MANAGER), Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=conflicted_manager, department=department)

        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [(department, 'Inspect')])
        self.assertFalse(WorkOrder.objects.exists())

    def test_repeated_route_is_rejected_without_duplicate_order_or_event(self):
        self.route()
        with self.assertRaises(ValidationError):
            self.route()
        self.assertEqual(self.issue.work_orders.count(), 1)
        self.assertEqual(self.issue.updates.filter(action='issue_routed').count(), 1)

    def test_acknowledgement_requires_relevant_manager_and_pending_order(self):
        order = self.route()
        with self.assertRaises(PermissionDenied):
            acknowledge_order(self.other_manager, order)
        with self.assertRaises(PermissionDenied):
            acknowledge_order(self.worker, order)
        acknowledged = acknowledge_order(self.manager, order)
        first_timestamp = acknowledged.acknowledged_at
        with self.assertRaises(ValidationError):
            acknowledge_order(self.manager, acknowledged)
        acknowledged.refresh_from_db()
        self.assertEqual(acknowledged.acknowledged_at, first_timestamp)
        self.assertEqual(self.issue.updates.filter(action='order_acknowledged').count(), 1)

    def test_manager_severity_correction_needs_reason_and_cannot_downgrade_critical(self):
        order = self.route()
        with self.assertRaises(ValidationError):
            acknowledge_order(self.manager, order, severity=Issue.Severity.HIGH)
        self.issue.severity = Issue.Severity.CRITICAL
        self.issue.save(update_fields=['severity'])
        with self.assertRaises(PermissionDenied):
            acknowledge_order(self.manager, order, severity=Issue.Severity.HIGH, reason='Looks safe')
        self.assertIsNone(WorkOrder.objects.get(pk=order.pk).acknowledged_at)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.severity, Issue.Severity.CRITICAL)

    def test_manager_acknowledgement_confirms_unchanged_severity(self):
        order = self.route()
        self.assertFalse(self.issue.severity_confirmed)

        acknowledge_order(self.manager, order, severity=self.issue.severity)

        self.issue.refresh_from_db()
        self.assertTrue(self.issue.severity_confirmed)

    def test_assignment_checks_acknowledgement_worker_scope_availability_and_deadline(self):
        order = self.route()
        future = timezone.now() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            assign_worker(self.manager, order, self.worker, future)
        acknowledge_order(self.manager, order)

        with self.assertRaises(PermissionDenied):
            assign_worker(self.other_manager, order, self.worker, future)
        with self.assertRaises(ValidationError):
            assign_worker(self.manager, order, self.other_worker, future)
        with self.assertRaises(ValidationError):
            assign_worker(self.manager, order, self.unavailable_worker, future)
        with self.assertRaises(ValidationError):
            assign_worker(self.manager, order, self.reporter, future)
        with self.assertRaises(ValidationError):
            assign_worker(self.manager, order, self.worker, timezone.now() - timedelta(minutes=1))
        self.assertIsNone(order.refresh_from_db())
        self.assertIsNone(order.assigned_to_id)

        assigned = assign_worker(self.manager, order, self.worker, future)
        self.assertEqual(assigned.status, WorkOrder.Status.ASSIGNED)
        self.assertEqual(assigned.assigned_to, self.worker)
        self.assertEqual(self.issue.updates.filter(action='worker_assigned').count(), 1)

    def test_reassignment_and_deadline_change_require_a_reason(self):
        order = self.assigned_order()
        changed_deadline = timezone.now() + timedelta(days=3)
        with self.assertRaises(ValidationError):
            assign_worker(self.manager, order, self.worker, changed_deadline)
        with self.assertRaises(ValidationError):
            assign_worker(self.manager, order, self.other_worker, changed_deadline, reason='Change worker')

        reassigned = assign_worker(
            self.manager,
            order,
            self.worker,
            changed_deadline,
            reason='Move the deadline after the parts delivery.',
        )
        self.assertEqual(reassigned.deadline, changed_deadline)
        self.assertEqual(self.issue.updates.filter(action='deadline_changed').count(), 1)

    def test_reassigning_started_order_resets_attempt_and_preserves_history(self):
        order = self.started_order()
        old_started_at = order.started_at
        old_assigned_at = order.assigned_at
        reassigned = assign_worker(
            self.manager,
            order,
            self.worker_b,
            timezone.now() + timedelta(days=2),
            reason='The assigned worker is away.',
        )
        self.assertEqual(reassigned.status, WorkOrder.Status.ASSIGNED)
        self.assertEqual(reassigned.assigned_to, self.worker_b)
        self.assertGreater(reassigned.assigned_at, old_assigned_at)
        self.assertIsNone(reassigned.started_at)
        self.assertIsNone(reassigned.completed_at)
        self.assertEqual(reassigned.resolution_remarks, '')
        reassignment_event = self.issue.updates.get(action='work_reassigned')
        self.assertIn('Previous worker: worker.', reassignment_event.comment)
        self.assertNotEqual(reassigned.started_at, old_started_at)

    def test_deadline_only_change_preserves_in_progress_attempt(self):
        order = self.started_order()
        order.resolution_photo = self.image_upload()
        order.resolution_remarks = 'Work is underway.'
        order.save(update_fields=['resolution_photo', 'resolution_remarks'])
        started_at = order.started_at
        assigned_at = order.assigned_at
        new_deadline = timezone.now() + timedelta(days=4)

        changed = assign_worker(
            self.manager,
            order,
            self.worker,
            new_deadline,
            reason='The replacement part arrives later.',
        )

        self.assertEqual(changed.status, WorkOrder.Status.IN_PROGRESS)
        self.assertEqual(changed.started_at, started_at)
        self.assertEqual(changed.assigned_at, assigned_at)
        self.assertEqual(changed.deadline, new_deadline)
        self.assertEqual(changed.resolution_remarks, 'Work is underway.')
        self.assertEqual(changed.resolution_photo.name, order.resolution_photo.name)
        self.assertEqual(self.issue.updates.filter(action='deadline_changed').count(), 1)

    def test_only_assigned_worker_can_start_and_repeat_start_is_rejected(self):
        order = self.assigned_order()
        with self.assertRaises(PermissionDenied):
            start_order(self.other_worker, order)
        with self.assertRaises(PermissionDenied):
            start_order(self.manager, order)
        started = start_order(self.worker, order)
        first_timestamp = started.started_at
        with self.assertRaises(ValidationError):
            start_order(self.worker, started)
        started.refresh_from_db()
        self.assertEqual(started.started_at, first_timestamp)
        self.assertEqual(self.issue.updates.filter(action='work_started').count(), 1)

    def test_worker_cannot_start_an_order_on_their_own_report(self):
        self.issue.created_by = self.worker
        self.issue.save(update_fields=['created_by'])
        order = self.route()
        self.acknowledge(order)
        order = self.assign(order, worker=self.worker_b)

        with self.assertRaises(PermissionDenied):
            start_order(self.worker, order)
        self.assertEqual(WorkOrder.objects.get(pk=order.pk).status, WorkOrder.Status.ASSIGNED)

    def test_reopened_or_awaiting_issue_requires_valid_parent_state_before_work(self):
        order = self.assigned_order()
        self.issue.status = Issue.Status.REOPENED
        self.issue.save(update_fields=['status'])

        with self.assertRaises(ValidationError):
            start_order(self.worker, order)
        self.assertEqual(WorkOrder.objects.get(pk=order.pk).status, WorkOrder.Status.ASSIGNED)

        self.issue.status = Issue.Status.AWAITING_VERIFICATION
        self.issue.save(update_fields=['status'])
        with self.assertRaises(ValidationError):
            start_order(self.worker, order)

    def test_completion_requires_started_assigned_order_and_nonblank_remarks(self):
        order = self.assigned_order()
        with self.assertRaises(ValidationError):
            complete_order(self.worker, order, 'Done')
        start_order(self.worker, order)
        with self.assertRaises(PermissionDenied):
            complete_order(self.other_worker, order, 'Done')
        with self.assertRaises(ValidationError):
            complete_order(self.worker, order, '   ')
        completed = complete_order(self.worker, order, 'Fixed the heater.')
        first_timestamp = completed.completed_at
        with self.assertRaises(ValidationError):
            complete_order(self.worker, completed, 'Repeat')
        completed.refresh_from_db()
        self.assertEqual(completed.completed_at, first_timestamp)
        self.assertEqual(self.issue.updates.filter(action='work_completed').count(), 1)

    def test_sync_respects_pending_requests_reopened_and_closed_statuses(self):
        order = self.route()
        self.assertEqual(sync_issue_status(self.issue), Issue.Status.OPEN)
        order.status = WorkOrder.Status.COMPLETED
        order.save(update_fields=['status'])
        request = IssueUpdate.objects.create(
            issue=self.issue,
            action='capacity_request',
            request_type=IssueUpdate.RequestType.CAPACITY,
            request_state=IssueUpdate.RequestState.PENDING,
        )
        self.assertEqual(sync_issue_status(self.issue), Issue.Status.IN_PROGRESS)
        request.request_state = IssueUpdate.RequestState.REJECTED
        request.save(update_fields=['request_state'])
        self.assertEqual(sync_issue_status(self.issue), Issue.Status.AWAITING_VERIFICATION)
        self.issue.refresh_from_db()
        first_verification_time = self.issue.awaiting_verification_at
        self.assertIsNotNone(first_verification_time)
        self.assertEqual(sync_issue_status(self.issue), Issue.Status.AWAITING_VERIFICATION)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.awaiting_verification_at, first_verification_time)

        self.issue.status = Issue.Status.REOPENED
        self.issue.save(update_fields=['status'])
        self.assertEqual(sync_issue_status(self.issue), Issue.Status.REOPENED)
        self.issue.status = Issue.Status.CLOSED
        self.issue.save(update_fields=['status'])
        self.assertEqual(sync_issue_status(self.issue, rework=True), Issue.Status.CLOSED)

    def test_verification_rejects_wrong_actor_invalid_state_self_and_missing_reason(self):
        order = self.completed_order()
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.AWAITING_VERIFICATION)
        with self.assertRaises(PermissionDenied):
            verify_issue(self.other_worker, self.issue, accepted=True)
        with self.assertRaises(ValidationError):
            verify_issue(self.reporter, self.issue, accepted='yes')
        with self.assertRaises(ValidationError):
            verify_issue(self.reporter, self.issue, accepted=False, reason='  ')

        self.issue.status = Issue.Status.OPEN
        self.issue.save(update_fields=['status'])
        with self.assertRaises(ValidationError):
            verify_issue(self.reporter, self.issue, accepted=True)
        self.issue.status = Issue.Status.AWAITING_VERIFICATION
        self.issue.save(update_fields=['status'])
        IssueUpdate.objects.create(
            issue=self.issue,
            work_order=order,
            actor=self.reporter,
            action='work_completed',
            comment='Test self-verification guard.',
        )
        with self.assertRaises(PermissionDenied):
            verify_issue(self.reporter, self.issue, accepted=True)
        self.assertNotEqual(Issue.objects.get(pk=self.issue.pk).status, Issue.Status.CLOSED)

    def test_reporter_rejection_requires_reason_then_reopens_without_closing(self):
        self.completed_order()
        self.issue.refresh_from_db()
        rejected = verify_issue(self.reporter, self.issue, accepted=False, reason='The heater still does not work.')
        self.assertEqual(rejected.status, Issue.Status.REOPENED)
        self.assertIsNone(rejected.awaiting_verification_at)
        self.assertIsNone(rejected.closed_at)
        self.assertEqual(self.issue.updates.filter(action='issue_reopened').count(), 1)

    def test_rework_resets_only_selected_completed_order_and_retains_completion_history(self):
        order = self.started_order()
        complete_order(
            self.worker,
            order,
            'Replaced the faulty thermostat.',
            photo=self.image_upload(),
        )
        order.refresh_from_db()
        completed_at = order.completed_at
        evidence_name = order.resolution_photo.name
        self.issue.refresh_from_db()
        verify_issue(self.reporter, self.issue, accepted=False, reason='The repair did not last.')
        self.issue.refresh_from_db()

        reset_orders = plan_rework(self.manager, self.issue, [order], 'Replace the faulty heater part.')

        self.assertEqual([item.pk for item in reset_orders], [order.pk])
        order.refresh_from_db()
        self.issue.refresh_from_db()
        self.assertEqual(order.status, WorkOrder.Status.PENDING_ASSIGNMENT)
        self.assertIsNone(order.assigned_to_id)
        self.assertIsNone(order.assigned_at)
        self.assertIsNone(order.started_at)
        self.assertIsNone(order.completed_at)
        self.assertIsNone(order.deadline)
        self.assertEqual(order.resolution_remarks, '')
        self.assertEqual(order.acknowledged_at is not None, True)
        self.assertEqual(self.issue.status, Issue.Status.OPEN)
        history = self.issue.updates.get(action='work_completed')
        self.assertIn('Replaced the faulty thermostat.', history.comment)
        self.assertEqual(history.evidence.name, evidence_name)
        self.assertTrue(history.evidence.storage.exists(evidence_name))
        rework_event = self.issue.updates.get(action='rework_planned')
        self.assertIn('Replace the faulty heater part.', rework_event.comment)
        self.assertIsNotNone(completed_at)

    def test_rework_requires_reopened_issue_valid_orders_and_relevant_manager(self):
        order = self.completed_order()
        self.issue.refresh_from_db()
        verify_issue(self.reporter, self.issue, accepted=False, reason='Still broken.')
        self.issue.refresh_from_db()
        with self.assertRaises(ValidationError):
            plan_rework(self.manager, self.issue, [order], '')
        with self.assertRaises(PermissionDenied):
            plan_rework(self.other_manager, self.issue, [order], 'Try again.')

        another_issue = Issue.objects.create(
            title='Unrelated issue',
            description='Not related.',
            location='South room',
            created_by=self.reporter,
        )
        unrelated_order = WorkOrder.objects.create(
            issue=another_issue,
            department=self.department,
            task_description='Unrelated work.',
            status=WorkOrder.Status.COMPLETED,
        )
        with self.assertRaises(ValidationError):
            plan_rework(self.manager, self.issue, [unrelated_order], 'Try again.')

        self.issue.status = Issue.Status.CLOSED
        self.issue.save(update_fields=['status'])
        with self.assertRaises(ValidationError):
            plan_rework(self.manager, self.issue, [order], 'Do not reopen.')
