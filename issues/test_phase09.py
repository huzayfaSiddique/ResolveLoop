from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, WORKER, ensure_role_groups
from .intelligence import EXCEPTION_GROUPS, get_dashboard_counts, get_exceptions
from .models import Department, Issue, IssueUpdate, WorkOrder


class Phase09MonitoringTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.department = Department.objects.create(name='IT', description='Computer support')
        self.other_department = Department.objects.create(name='Facilities', description='Building support')
        self.reporter = User.objects.create_user(username='monitor-reporter', password='valid-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.reporter)
        self.manager = User.objects.create_user(username='monitor-manager', password='valid-password-123')
        self.manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.manager, department=self.department)
        self.other_manager = User.objects.create_user(username='monitor-other-manager', password='valid-password-123')
        self.other_manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.other_manager, department=self.other_department)
        self.admin = User.objects.create_superuser(username='monitor-admin', password='valid-password-123')
        self.now = timezone.now().replace(microsecond=0)

    def create_issue(self, *, title='Monitor issue', status=Issue.Status.OPEN, **overrides):
        values = {
            'title': title,
            'description': f'Synthetic details for {title}.',
            'location': 'Test lab',
            'created_by': self.reporter,
            'is_visible': True,
            'status': status,
        }
        values.update(overrides)
        return Issue.objects.create(**values)

    def set_issue_times(self, issue, **times):
        Issue.objects.filter(pk=issue.pk).update(**times)
        issue.refresh_from_db()
        return issue

    def create_order(self, issue, *, department=None, status=WorkOrder.Status.PENDING_ASSIGNMENT, **overrides):
        values = {
            'issue': issue,
            'department': department or self.department,
            'task_description': 'Inspect synthetic report',
            'status': status,
            'routed_at': self.now - timedelta(hours=1),
        }
        values.update(overrides)
        return WorkOrder.objects.create(**values)

    def create_request(self, order, request_type, state=IssueUpdate.RequestState.PENDING):
        return IssueUpdate.objects.create(
            issue=order.issue,
            work_order=order,
            actor=self.manager,
            action='department_request',
            comment='Synthetic request reason.',
            request_type=request_type,
            request_state=state,
        )

    def test_admin_review_delay_uses_strict_two_hour_boundary(self):
        exactly = self.create_issue(title='Exactly two hours', status=Issue.Status.PENDING_REVIEW)
        overdue = self.create_issue(title='Over two hours', status=Issue.Status.PENDING_REVIEW)
        self.set_issue_times(exactly, created_at=self.now - timedelta(hours=2))
        self.set_issue_times(overdue, created_at=self.now - timedelta(hours=2, seconds=1))

        exceptions = get_exceptions(self.admin, self.now)

        self.assertEqual(
            [entry['issue'].pk for entry in exceptions['admin_review_delayed']],
            [overdue.pk],
        )

    def test_unacknowledged_order_uses_strict_two_hour_routing_boundary(self):
        exactly_issue = self.create_issue(title='Routed exactly two hours')
        late_issue = self.create_issue(title='Routed over two hours')
        exactly = self.create_order(exactly_issue, routed_at=self.now - timedelta(hours=2))
        late = self.create_order(late_issue, routed_at=self.now - timedelta(hours=2, seconds=1))

        exceptions = get_exceptions(self.admin, self.now)

        self.assertEqual(
            [entry['work_order'].pk for entry in exceptions['unacknowledged_orders']],
            [late.pk],
        )
        self.assertNotIn(exactly.pk, [entry['work_order'].pk for entry in exceptions['unacknowledged_orders']])

    def test_assignment_and_start_delays_use_strict_four_hour_boundary(self):
        acknowledged_issue = self.create_issue(title='Acknowledged at boundary')
        delayed_issue = self.create_issue(title='Acknowledged too long')
        exactly_acknowledged = self.create_order(
            acknowledged_issue,
            acknowledged_at=self.now - timedelta(hours=4),
        )
        delayed_acknowledged = self.create_order(
            delayed_issue,
            acknowledged_at=self.now - timedelta(hours=4, seconds=1),
        )
        self.create_order(
            self.create_issue(title='Assigned at boundary'),
            status=WorkOrder.Status.ASSIGNED,
            acknowledged_at=self.now - timedelta(hours=5),
            assigned_at=self.now - timedelta(hours=4),
        )
        delayed_start = self.create_order(
            self.create_issue(title='Assigned too long'),
            status=WorkOrder.Status.ASSIGNED,
            acknowledged_at=self.now - timedelta(hours=5),
            assigned_at=self.now - timedelta(hours=4, seconds=1),
        )

        exceptions = get_exceptions(self.admin, self.now)

        self.assertEqual(
            [entry['work_order'].pk for entry in exceptions['assignment_delayed']],
            [delayed_acknowledged.pk],
        )
        self.assertNotIn(
            exactly_acknowledged.pk,
            [entry['work_order'].pk for entry in exceptions['assignment_delayed']],
        )
        self.assertEqual(
            [entry['work_order'].pk for entry in exceptions['start_delayed']],
            [delayed_start.pk],
        )

    def test_overdue_queue_omits_completed_cancelled_and_closed_parent_orders(self):
        active = self.create_order(
            self.create_issue(title='Active overdue'),
            status=WorkOrder.Status.IN_PROGRESS,
            deadline=self.now - timedelta(seconds=1),
        )
        self.create_order(
            self.create_issue(title='Deadline is now'),
            status=WorkOrder.Status.IN_PROGRESS,
            deadline=self.now,
        )
        self.create_order(
            self.create_issue(title='Completed deadline passed'),
            status=WorkOrder.Status.COMPLETED,
            deadline=self.now - timedelta(days=1),
        )
        self.create_order(
            self.create_issue(title='Cancelled deadline passed'),
            status=WorkOrder.Status.CANCELLED,
            deadline=self.now - timedelta(days=1),
        )
        closed_issue = self.create_issue(title='Closed parent', status=Issue.Status.CLOSED)
        self.create_order(
            closed_issue,
            status=WorkOrder.Status.IN_PROGRESS,
            deadline=self.now - timedelta(days=1),
        )

        exceptions = get_exceptions(self.admin, self.now)

        self.assertEqual([entry['work_order'].pk for entry in exceptions['overdue_work']], [active.pk])

    def test_pending_request_types_are_grouped_and_decisions_remove_them(self):
        orders = [
            self.create_order(self.create_issue(title=f'Request {request_type}'))
            for request_type in IssueUpdate.RequestType.values
        ]
        requests = [
            self.create_request(order, request_type)
            for order, request_type in zip(orders, IssueUpdate.RequestType.values)
        ]

        exceptions = get_exceptions(self.admin, self.now)

        self.assertEqual(len(exceptions['pending_transfer']), 1)
        self.assertEqual(len(exceptions['pending_collaboration']), 1)
        self.assertEqual(len(exceptions['capacity_concern']), 1)
        requests[0].request_state = IssueUpdate.RequestState.APPROVED
        requests[0].save(update_fields=['request_state'])
        self.assertEqual(len(get_exceptions(self.admin, self.now)['pending_transfer']), 0)

    def test_reopened_and_verification_wait_flags_respect_state_and_strict_48_hours(self):
        reopened = self.create_issue(title='Reopened now', status=Issue.Status.REOPENED)
        exactly = self.create_issue(title='Verification exactly 48 hours', status=Issue.Status.AWAITING_VERIFICATION)
        late = self.create_issue(title='Verification over 48 hours', status=Issue.Status.AWAITING_VERIFICATION)
        self.set_issue_times(exactly, awaiting_verification_at=self.now - timedelta(hours=48))
        self.set_issue_times(late, awaiting_verification_at=self.now - timedelta(hours=48, seconds=1))

        exceptions = get_exceptions(self.admin, self.now)

        self.assertEqual([entry['issue'].pk for entry in exceptions['reopened']], [reopened.pk])
        self.assertEqual([entry['issue'].pk for entry in exceptions['verification_wait']], [late.pk])

    def test_critical_safety_is_immediate_and_unreviewed_flags_are_included(self):
        critical = self.create_issue(title='Reported critical', severity=Issue.Severity.CRITICAL)
        safety_flag = self.create_issue(
            title='Unreviewed model safety flag',
            classifier_result={
                'critical_safety_score': 0.8,
                'decision': {'reason': 'critical_safety_review'},
            },
        )
        self.create_issue(
            title='Reviewed safety flag',
            severity_confirmed=True,
            classifier_result={
                'critical_safety_score': 0.8,
                'decision': {'reason': 'critical_safety_review'},
            },
        )

        exceptions = get_exceptions(self.admin, self.now)

        self.assertEqual(
            {entry['issue'].pk for entry in exceptions['critical_safety']},
            {critical.pk, safety_flag.pk},
        )

    def test_manager_exceptions_are_limited_to_department_and_admin_only_groups_are_empty(self):
        own_issue = self.create_issue(title='Own department delayed')
        own_order = self.create_order(
            own_issue,
            routed_at=self.now - timedelta(hours=3),
        )
        other_issue = self.create_issue(title='Other department delayed')
        other_order = self.create_order(
            other_issue,
            department=self.other_department,
            routed_at=self.now - timedelta(hours=3),
        )
        self.create_request(other_order, IssueUpdate.RequestType.CAPACITY)
        unrelated_pending = self.create_issue(title='Unrouted admin review', status=Issue.Status.PENDING_REVIEW)
        self.set_issue_times(unrelated_pending, created_at=self.now - timedelta(hours=3))

        exceptions = get_exceptions(self.manager, self.now)

        self.assertEqual([entry['work_order'].pk for entry in exceptions['unacknowledged_orders']], [own_order.pk])
        self.assertEqual(exceptions['pending_transfer'], [])
        self.assertEqual(exceptions['capacity_concern'], [])
        self.assertEqual(exceptions['admin_review_delayed'], [])
        self.assertNotIn(other_order.pk, [entry['work_order'].pk for entry in exceptions['unacknowledged_orders']])
        self.client.force_login(self.manager)
        self.assertNotContains(self.client.get(reverse('issues:manager_dashboard')), 'Admin review delayed')

    def test_reporters_receive_empty_exception_groups_and_invalid_now_is_rejected(self):
        groups = get_exceptions(self.reporter, self.now)
        self.assertEqual(tuple(groups), tuple(key for key, _label in EXCEPTION_GROUPS))
        self.assertTrue(all(not entries for entries in groups.values()))
        with self.assertRaises(ValueError):
            get_exceptions(self.admin, self.now.replace(tzinfo=None))

    def test_admin_metrics_count_parents_once_and_skip_invalid_durations(self):
        involved = self.create_issue(title='Multi-department parent')
        self.create_order(involved)
        self.create_order(involved, department=self.other_department)
        closed = self.create_issue(title='Closed report', status=Issue.Status.CLOSED)
        self.set_issue_times(
            closed,
            created_at=self.now - timedelta(hours=10),
            closed_at=self.now - timedelta(hours=2),
        )
        valid_order = self.create_order(
            involved,
            status=WorkOrder.Status.COMPLETED,
            routed_at=self.now - timedelta(hours=4),
            started_at=self.now - timedelta(hours=5),
            completed_at=self.now - timedelta(hours=1),
            assigned_at=self.now - timedelta(hours=3),
        )
        self.create_order(
            involved,
            status=WorkOrder.Status.COMPLETED,
            started_at=None,
            completed_at=self.now,
        )
        self.create_order(
            involved,
            status=WorkOrder.Status.COMPLETED,
            routed_at=self.now - timedelta(hours=1),
            assigned_at=self.now - timedelta(hours=2),
            started_at=self.now,
            completed_at=self.now - timedelta(hours=1),
        )

        metrics = get_dashboard_counts(self.admin, self.now)
        department_rows = {row.pk: row for row in metrics['departments']}

        self.assertEqual(metrics['total_issues'], 2)
        self.assertEqual(metrics['closed_issues'], 1)
        self.assertEqual(metrics['closure_rate'], 50)
        self.assertEqual(metrics['work_duration'], {'average_hours': 4, 'sample_count': 1})
        self.assertEqual(metrics['resolution_time'], {'average_hours': 8, 'sample_count': 1})
        self.assertEqual(metrics['assignment_delay'], {'average_hours': 1, 'sample_count': 1})
        self.assertEqual(department_rows[self.department.pk].issue_involvement_count, 1)
        self.assertEqual(department_rows[self.other_department.pk].issue_involvement_count, 1)
        self.assertEqual(valid_order.status, WorkOrder.Status.COMPLETED)

    def test_empty_metrics_are_zero_safe_and_duration_is_not_available(self):
        metrics = get_dashboard_counts(self.admin, self.now)

        self.assertEqual(metrics['total_issues'], 0)
        self.assertEqual(metrics['closure_rate'], 0)
        self.assertFalse(metrics['has_issue_data'])
        self.assertEqual(metrics['work_duration'], {'average_hours': None, 'sample_count': 0})
        self.assertEqual(metrics['resolution_time'], {'average_hours': None, 'sample_count': 0})

    def test_manager_analytics_include_only_department_metrics(self):
        worker = get_user_model().objects.create_user(username='monitor-worker', password='valid-password-123')
        worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=worker, department=self.department)
        own_issue = self.create_issue(title='Manager department issue')
        self.create_order(
            own_issue,
            status=WorkOrder.Status.ASSIGNED,
            assigned_to=worker,
            assigned_at=self.now - timedelta(hours=1),
        )
        other_issue = self.create_issue(title='Other department issue')
        self.create_order(other_issue, department=self.other_department)

        metrics = get_dashboard_counts(self.manager, self.now)

        self.assertEqual(metrics['department_issue_involvement'], 1)
        self.assertEqual(metrics['department_work_order_count'], 1)
        self.assertNotIn('total_issues', metrics)
        self.assertNotIn('closure_rate', metrics)
        self.assertEqual(
            list(metrics['worker_workloads']),
            [{
                'assigned_to_id': worker.pk,
                'assigned_to__username': worker.username,
                'active_order_count': 1,
            }],
        )

    def test_analytics_view_is_admin_or_manager_only_and_dashboard_get_is_read_only(self):
        self.client.force_login(self.reporter)
        self.assertEqual(self.client.get(reverse('issues:analytics')).status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse('issues:analytics')).status_code, 200)
        manager_dashboard = self.client.get(reverse('issues:manager_dashboard'))
        self.assertEqual(manager_dashboard.status_code, 200)
        self.assertContains(manager_dashboard, 'Worker active workload')
        worker = get_user_model().objects.create_user(username='monitor-view-worker', password='valid-password-123')
        worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=worker, department=self.department)
        self.client.force_login(worker)
        self.assertEqual(self.client.get(reverse('issues:analytics')).status_code, 403)
        self.client.force_login(self.admin)
        issue = self.create_issue(title='Read-only dashboard sample')
        before_updates = IssueUpdate.objects.count()

        admin_response = self.client.get(reverse('issues:admin_dashboard'))
        analytics_response = self.client.get(reverse('issues:analytics'))

        self.assertEqual(admin_response.status_code, 200)
        self.assertEqual(analytics_response.status_code, 200)
        self.assertContains(admin_response, 'Exception center')
        self.assertContains(admin_response, 'Department workload')
        self.assertEqual(IssueUpdate.objects.count(), before_updates)
        issue.refresh_from_db()
        self.assertEqual(issue.status, Issue.Status.OPEN)
        self.assertIsNone(issue.closed_at)

    def test_analytics_status_chart_uses_role_scoped_real_counts(self):
        local_issue = self.create_issue(title='Local department chart issue')
        other_issue = self.create_issue(title='Other department chart issue')
        self.create_order(local_issue, status=WorkOrder.Status.ASSIGNED)
        self.create_order(other_issue, department=self.other_department, status=WorkOrder.Status.COMPLETED)

        self.client.force_login(self.manager)
        manager_response = self.client.get(reverse('issues:analytics'))
        manager_chart = manager_response.context['status_chart']
        self.assertEqual(manager_chart['total'], 1)
        self.assertEqual(manager_chart['heading'], 'IT work-order states')
        self.assertNotContains(manager_response, 'Other department chart issue')

        self.client.force_login(self.admin)
        admin_response = self.client.get(reverse('issues:analytics'))
        self.assertEqual(admin_response.context['status_chart']['total'], 2)
        self.assertContains(admin_response, 'Parent issue states')

    def test_exception_center_links_use_existing_admin_and_scoped_manager_routes(self):
        pending_issue = self.create_issue(
            title='Delayed admin review link',
            status=Issue.Status.PENDING_REVIEW,
        )
        self.set_issue_times(
            pending_issue,
            created_at=timezone.now() - timedelta(hours=3),
        )
        department_issue = self.create_issue(title='Department exception link')
        self.set_issue_times(
            department_issue,
            created_at=timezone.now() - timedelta(hours=4),
        )
        order = self.create_order(
            department_issue,
            routed_at=timezone.now() - timedelta(hours=3),
        )
        request_update = self.create_request(order, IssueUpdate.RequestType.CAPACITY)

        self.client.force_login(self.admin)
        admin_response = self.client.get(reverse('issues:admin_dashboard'))
        self.assertContains(
            admin_response,
            reverse('issues:issue_route', args=[pending_issue.pk]),
        )
        self.assertContains(
            admin_response,
            reverse('issues:request_review', args=[request_update.pk]),
        )

        self.client.force_login(self.manager)
        manager_response = self.client.get(reverse('issues:manager_dashboard'))
        self.assertContains(
            manager_response,
            reverse('issues:workorder_detail', args=[order.pk]),
        )
        self.assertNotContains(manager_response, pending_issue.reference)
