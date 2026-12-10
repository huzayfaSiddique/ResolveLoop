from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, ensure_role_groups
from .models import Department, Issue, IssueUpdate, WorkOrder
from .workflow import (
    create_work_orders,
    request_department_change,
    review_department_request,
    plan_rework,
    sync_issue_status,
)


class DepartmentRequestWorkflowTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.facilities = Department.objects.create(name='Facilities', description='Building support')
        self.it = Department.objects.create(name='IT', description='Technology support')
        self.reporter = User.objects.create_user(username='reporter', password='test-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        self.manager = User.objects.create_user(username='facilities-manager', password='test-password-123')
        self.manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.manager, department=self.facilities)
        self.it_manager = User.objects.create_user(username='it-manager', password='test-password-123')
        self.it_manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.it_manager, department=self.it)
        self.admin = User.objects.create_superuser(username='admin', password='test-password-123')
        self.issue = Issue.objects.create(
            title='Network outage', description='The office network is unavailable.',
            location='Main office', created_by=self.reporter,
        )
        self.order = create_work_orders(
            self.admin, self.issue, [(self.facilities, 'Inspect the network cabinet.')],
        )[0]

    def request(self, kind, target=None):
        return request_department_change(
            self.manager, self.order, kind, 'Current department needs coordinated help.', target,
        )

    def test_initial_multi_routing_is_atomic_and_allows_distinct_same_department_tasks(self):
        extra_issue = Issue.objects.create(
            title='Power and network', description='Multiple work areas.',
            location='Office', created_by=self.reporter,
        )
        orders = create_work_orders(self.admin, extra_issue, [
            (self.facilities, 'Inspect the power supply.'),
            (self.facilities, 'Test the network cabinet.'),
            (self.it, 'Check the router configuration.'),
        ])
        self.assertEqual(len(orders), 3)
        self.assertEqual(extra_issue.work_orders.count(), 3)

        failed_issue = Issue.objects.create(
            title='Invalid route', description='Bad second row.',
            location='Office', created_by=self.reporter,
        )
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, failed_issue, [
                (self.facilities, 'Valid first task.'), (self.it, '   '),
            ])
        self.assertFalse(failed_issue.work_orders.exists())
        self.assertFalse(failed_issue.updates.exists())

    def test_initial_routing_rejects_exact_duplicate_rows_and_repeat_route(self):
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [
                (self.facilities, 'Same task'), (self.facilities, 'Same task'),
            ])
        self.assertEqual(self.issue.work_orders.count(), 1)
        with self.assertRaises(ValidationError):
            create_work_orders(self.admin, self.issue, [(self.it, 'Another initial route')])
        self.assertEqual(self.issue.updates.filter(action='issue_routed').count(), 1)

    def test_request_checks_manager_scope_target_and_pending_duplicate(self):
        with self.assertRaises(PermissionDenied):
            request_department_change(self.it_manager, self.order, IssueUpdate.RequestType.CAPACITY, 'Need help')
        with self.assertRaises(ValidationError):
            request_department_change(self.manager, self.order, IssueUpdate.RequestType.TRANSFER, 'Move work')
        with self.assertRaises(ValidationError):
            self.request(IssueUpdate.RequestType.TRANSFER, self.facilities)
        event = self.request(IssueUpdate.RequestType.TRANSFER, self.it)
        self.assertEqual(event.request_state, IssueUpdate.RequestState.PENDING)
        self.assertEqual(event.requested_department, self.it)
        with self.assertRaises(ValidationError):
            self.request(IssueUpdate.RequestType.TRANSFER, self.it)

    def test_pending_request_blocks_verification_and_request_clears_verification_state(self):
        self.order.status = WorkOrder.Status.COMPLETED
        self.order.save(update_fields=['status'])
        self.issue.status = Issue.Status.AWAITING_VERIFICATION
        self.issue.awaiting_verification_at = self.issue.created_at
        self.issue.save(update_fields=['status', 'awaiting_verification_at'])
        event = request_department_change(
            self.manager, self.order, IssueUpdate.RequestType.CAPACITY, 'Need another team to help.',
        )
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.IN_PROGRESS)
        self.assertIsNone(self.issue.awaiting_verification_at)
        self.assertTrue(self.issue.updates.filter(request_state=IssueUpdate.RequestState.PENDING).exists())
        self.assertEqual(event.actor, self.manager)

    def test_transfer_approval_cancels_source_and_preserves_request_audit(self):
        event = self.request(IssueUpdate.RequestType.TRANSFER, self.it)
        original = (event.actor_id, event.comment, event.requested_department_id, event.created_at)
        review_department_request(self.admin, event, True, 'IT has the required equipment.')
        self.order.refresh_from_db()
        event.refresh_from_db()
        replacement = self.issue.work_orders.exclude(pk=self.order.pk).get()
        self.assertEqual(self.order.status, WorkOrder.Status.CANCELLED)
        self.assertEqual(replacement.department, self.it)
        self.assertEqual(event.request_state, IssueUpdate.RequestState.APPROVED)
        self.assertEqual((event.actor_id, event.comment, event.requested_department_id, event.created_at), original)
        self.assertEqual(self.issue.updates.filter(action='department_request_reviewed').count(), 1)
        with self.assertRaises(ValidationError):
            review_department_request(self.admin, event, True, 'Duplicate decision')
        self.assertEqual(self.issue.work_orders.count(), 2)

    def test_collaboration_approval_adds_target_order_and_capacity_adds_none(self):
        collaboration = self.request(IssueUpdate.RequestType.COLLABORATION, self.it)
        review_department_request(
            self.admin, collaboration, True, 'IT will test network routing.',
            task_description='Test network routing and document results.',
        )
        self.assertEqual(self.issue.work_orders.count(), 2)
        self.assertEqual(self.issue.work_orders.filter(department=self.it).count(), 1)

        capacity = request_department_change(
            self.manager, self.order, IssueUpdate.RequestType.CAPACITY, 'Need temporary capacity.',
        )
        before = self.issue.work_orders.count()
        review_department_request(self.admin, capacity, True, 'Capacity request approved.')
        self.assertEqual(self.issue.work_orders.count(), before)
        capacity.refresh_from_db()
        self.assertEqual(capacity.request_state, IssueUpdate.RequestState.APPROVED)

    def test_rejection_keeps_source_and_repeat_review_has_no_side_effects(self):
        event = self.request(IssueUpdate.RequestType.TRANSFER, self.it)
        review_department_request(self.admin, event, False, 'Facilities should finish the current task.')
        self.order.refresh_from_db()
        self.assertNotEqual(self.order.status, WorkOrder.Status.CANCELLED)
        self.assertEqual(self.issue.work_orders.count(), 1)
        with self.assertRaises(ValidationError):
            review_department_request(self.admin, event, False, 'A second rejection.')
        self.assertEqual(self.issue.updates.filter(action='department_request_reviewed').count(), 1)

    def test_each_request_type_can_be_rejected_without_order_side_effects(self):
        requests = [
            self.request(IssueUpdate.RequestType.TRANSFER, self.it),
            self.request(IssueUpdate.RequestType.COLLABORATION, self.it),
            self.request(IssueUpdate.RequestType.CAPACITY),
        ]
        for request in requests:
            review_department_request(self.admin, request, False, f'Rejected {request.request_type}.')
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, WorkOrder.Status.PENDING_ASSIGNMENT)
        self.assertEqual(self.issue.work_orders.count(), 1)
        self.assertEqual(
            set(self.issue.updates.filter(action='department_request').values_list('request_state', flat=True)),
            {IssueUpdate.RequestState.REJECTED},
        )
        self.assertEqual(self.issue.updates.filter(action='department_request_reviewed').count(), 3)

    def test_review_requires_admin_pending_request_and_reason(self):
        event = self.request(IssueUpdate.RequestType.CAPACITY)
        with self.assertRaises(PermissionDenied):
            review_department_request(self.manager, event, True, 'No')
        with self.assertRaises(ValidationError):
            review_department_request(self.admin, event, True, '  ')
        self.assertEqual(IssueUpdate.objects.get(pk=event.pk).request_state, IssueUpdate.RequestState.PENDING)

    def test_all_cancelled_orders_sync_to_pending_review_and_request_blocks_it(self):
        self.order.status = WorkOrder.Status.CANCELLED
        self.order.save(update_fields=['status'])
        sync_issue_status(self.issue)
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.PENDING_REVIEW)

        another_issue = Issue.objects.create(
            title='Another report', description='Work required.', location='Office', created_by=self.reporter,
        )
        order = create_work_orders(self.admin, another_issue, [(self.facilities, 'Inspect equipment.')])[0]
        event = request_department_change(
            self.manager, order, IssueUpdate.RequestType.CAPACITY, 'Need additional capacity.',
        )
        self.assertEqual(event.request_state, IssueUpdate.RequestState.PENDING)
        self.assertTrue(another_issue.updates.filter(request_state=IssueUpdate.RequestState.PENDING).exists())

    def test_manager_cannot_coordinate_rework_for_multiple_required_orders(self):
        second = create_work_orders(
            self.admin, Issue.objects.create(
                title='Separate report', description='Two tasks.', location='Office', created_by=self.reporter,
            ), [(self.facilities, 'First task.'), (self.it, 'Second task.')],
        )[0]
        # Exercise a parent with multiple required orders through the same workflow boundary.
        second_issue = second.issue
        second_issue.status = Issue.Status.REOPENED
        second_issue.save(update_fields=['status'])
        for order in second_issue.work_orders.all():
            order.status = WorkOrder.Status.COMPLETED
            order.save(update_fields=['status'])
        with self.assertRaises(PermissionDenied):
            plan_rework(self.manager, second_issue, list(second_issue.work_orders.all()), 'Coordinate repairs.')
