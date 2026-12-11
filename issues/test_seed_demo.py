from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import UserProfile
from issues.management.commands.seed_demo import DEMO_ISSUE_TITLES, DEMO_USERNAMES
from issues.models import Category, Department, Issue, IssueUpdate, WorkOrder


class SeedDemoCommandTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_creates_complete_synthetic_dataset_with_valid_workflow_states(self):
        output = StringIO()

        call_command('seed_demo', stdout=output)

        User = get_user_model()
        self.assertEqual(set(User.objects.values_list('username', flat=True)), DEMO_USERNAMES)
        self.assertEqual(set(Issue.objects.values_list('title', flat=True)), set(DEMO_ISSUE_TITLES))
        self.assertEqual(Department.objects.count(), 4)
        self.assertEqual(Category.objects.count(), 4)
        self.assertEqual(WorkOrder.objects.count(), 10)
        self.assertTrue(output.getvalue().startswith('Synthetic Phase 10 demo data created.'))
        self.assertIn('Generated passwords are shown once', output.getvalue())
        self.assertNotIn('password123', output.getvalue())

        private_issue = Issue.objects.get(title=DEMO_ISSUE_TITLES[-1])
        self.assertFalse(private_issue.is_visible)
        self.assertEqual(private_issue.status, Issue.Status.PENDING_REVIEW)
        self.assertFalse(private_issue.classifier_result)

        air_conditioning = Issue.objects.get(title=DEMO_ISSUE_TITLES[2])
        self.assertEqual(air_conditioning.status, Issue.Status.IN_PROGRESS)
        self.assertCountEqual(
            air_conditioning.work_orders.values_list('status', flat=True),
            [WorkOrder.Status.COMPLETED, WorkOrder.Status.PENDING_ASSIGNMENT],
        )

        rejected_issue = Issue.objects.get(title=DEMO_ISSUE_TITLES[3])
        self.assertEqual(rejected_issue.status, Issue.Status.REOPENED)
        self.assertTrue(rejected_issue.updates.filter(action='issue_reopened').exists())

        overdue_order = WorkOrder.objects.get(issue__title=DEMO_ISSUE_TITLES[4])
        self.assertEqual(overdue_order.status, WorkOrder.Status.ASSIGNED)
        self.assertLess(overdue_order.deadline, timezone.now())

        awaiting_issue = Issue.objects.get(title=DEMO_ISSUE_TITLES[5])
        self.assertEqual(awaiting_issue.status, Issue.Status.AWAITING_VERIFICATION)
        self.assertIsNotNone(awaiting_issue.awaiting_verification_at)

        closed_issue = Issue.objects.get(title=DEMO_ISSUE_TITLES[6])
        self.assertEqual(closed_issue.status, Issue.Status.CLOSED)
        self.assertIsNotNone(closed_issue.closed_at)
        self.assertEqual(IssueUpdate.objects.filter(request_state=IssueUpdate.RequestState.PENDING).count(), 3)

        UserProfile.objects.get(user__username='demo_worker_facilities_unavailable', is_available=False)

    @override_settings(DEBUG=True)
    def test_second_seed_is_idempotent_and_does_not_change_records(self):
        call_command('seed_demo', stdout=StringIO())
        before = (
            get_user_model().objects.count(),
            Department.objects.count(),
            Issue.objects.count(),
            WorkOrder.objects.count(),
            IssueUpdate.objects.count(),
        )
        output = StringIO()

        call_command('seed_demo', stdout=output)

        after = (
            get_user_model().objects.count(),
            Department.objects.count(),
            Issue.objects.count(),
            WorkOrder.objects.count(),
            IssueUpdate.objects.count(),
        )
        self.assertEqual(after, before)
        self.assertIn('already exists; no records were changed', output.getvalue())

    @override_settings(DEBUG=True)
    def test_nonempty_database_is_refused_without_changing_existing_rows(self):
        User = get_user_model()
        User.objects.create_user(username='existing-user', password='valid-password-123')
        Department.objects.create(name='Existing department', description='Keep existing data.')
        before = (User.objects.count(), Department.objects.count())

        with self.assertRaisesMessage(CommandError, 'only runs on an empty local database'):
            call_command('seed_demo', stdout=StringIO())

        self.assertEqual((User.objects.count(), Department.objects.count()), before)
        self.assertEqual(Issue.objects.count(), 0)

    @override_settings(DEBUG=False)
    def test_command_refuses_when_debug_is_disabled(self):
        with self.assertRaisesMessage(CommandError, 'disabled unless DEBUG=True'):
            call_command('seed_demo', stdout=StringIO())

        self.assertEqual(get_user_model().objects.count(), 0)
        self.assertEqual(Department.objects.count(), 0)
