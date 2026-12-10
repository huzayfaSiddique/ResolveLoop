from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, WORKER, ensure_role_groups
from .ai_utils import MODEL_ID
from .intelligence import calculate_priority, find_duplicates, has_urgent_safety_flag
from .models import Category, Department, Issue, IssueUpdate, WorkOrder


class PriorityCalculationTests(SimpleTestCase):
    def test_score_components_and_bands_match_the_approved_formula(self):
        now = timezone.now()
        high = calculate_priority(Issue.Severity.HIGH, 12, now - timedelta(days=3), now)
        self.assertEqual(high, {
            'score': 64,
            'priority': 'High',
            'severity_points': 40,
            'impact_points': 12,
            'waiting_points': 12,
            'severity_override': False,
        })
        critical = calculate_priority(Issue.Severity.CRITICAL, 1, now, now)
        self.assertEqual(critical['score'], 51)
        self.assertEqual(critical['priority'], 'Critical')
        self.assertTrue(critical['severity_override'])
        maximum = calculate_priority(Issue.Severity.CRITICAL, 100, now - timedelta(days=10), now)
        self.assertEqual(maximum['score'], 100)

    def test_priority_clamps_future_dates_and_counts_but_rejects_invalid_inputs(self):
        now = timezone.now()
        future = calculate_priority(Issue.Severity.LOW, -20, now + timedelta(days=1), now)
        self.assertEqual(future['score'], 11)
        self.assertEqual(future['waiting_points'], 0)
        self.assertEqual(future['impact_points'], 1)
        with self.assertRaises(ValueError):
            calculate_priority('unknown', 1, now, now)
        with self.assertRaises(ValueError):
            calculate_priority([], 1, now, now)
        with self.assertRaises(ValueError):
            calculate_priority(Issue.Severity.LOW, 1.5, now, now)
        with self.assertRaises(ValueError):
            calculate_priority(Issue.Severity.LOW, 1, now.replace(tzinfo=None), now)

    def test_unreviewed_safety_flag_is_urgent_until_severity_is_confirmed(self):
        issue = SimpleNamespace(
            severity=Issue.Severity.MEDIUM,
            severity_confirmed=False,
            classifier_result={
                'critical_safety_score': 0.5,
                'decision': {'reason': 'critical_safety_review'},
            },
        )
        self.assertTrue(has_urgent_safety_flag(issue))
        issue.severity_confirmed = True
        self.assertFalse(has_urgent_safety_flag(issue))
        issue.severity = Issue.Severity.CRITICAL
        self.assertTrue(has_urgent_safety_flag(issue))


class DuplicateSuggestionTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.owner = User.objects.create_user(username='duplicate-owner', password='valid-password-123')
        self.owner.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.owner)
        self.viewer = User.objects.create_user(username='duplicate-viewer', password='valid-password-123')
        self.viewer.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.viewer)

    def create_issue(self, **overrides):
        values = {
            'title': 'Computer 12 will not start',
            'description': 'The computer in Lab 3 does not start after pressing the power button.',
            'location': 'Lab 3',
            'asset_identifier': 'Computer 12',
            'created_by': self.owner,
            'is_visible': True,
        }
        values.update(overrides)
        return Issue.objects.create(**values)

    def find(self, **overrides):
        values = {
            'title': 'Computer 12 will not start!',
            'description': 'The computer in LAB 3 does not start after pressing the power button.',
            'location': ' lab, 3 ',
            'asset_identifier': 'computer 12',
        }
        values.update(overrides)
        return find_duplicates(self.viewer, **values)

    def test_same_asset_and_normalized_location_produce_a_tentative_suggestion(self):
        issue = self.create_issue()
        matches = self.find()
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]['issue'], issue)
        self.assertTrue(matches[0]['asset_match'])
        self.assertGreaterEqual(matches[0]['similarity'], 0.70)

    def test_different_asset_or_location_is_not_suggested_and_missing_asset_is_tentative(self):
        self.create_issue()
        self.assertEqual(self.find(asset_identifier='Computer-15'), [])
        self.assertEqual(self.find(location='Lab 5'), [])
        tentative = self.find(asset_identifier='')
        self.assertEqual(len(tentative), 1)
        self.assertFalse(tentative[0]['asset_match'])

    def test_private_closed_and_awaiting_verification_issues_are_excluded(self):
        self.create_issue(is_visible=False)
        self.create_issue(status=Issue.Status.CLOSED)
        self.create_issue(status=Issue.Status.AWAITING_VERIFICATION)
        self.assertEqual(self.find(), [])

    def test_results_are_limited_to_three_sorted_by_similarity_then_primary_key(self):
        issues = [self.create_issue() for _ in range(4)]
        matches = self.find()
        self.assertEqual(len(matches), 3)
        self.assertEqual([match['issue'].pk for match in matches], [issue.pk for issue in issues[:3]])

    def test_owner_suggestion_is_identified_for_viewing_existing_report(self):
        issue = self.create_issue(created_by=self.viewer)
        matches = find_duplicates(
            self.viewer,
            issue.title,
            issue.description,
            issue.location,
            issue.asset_identifier,
        )
        self.assertTrue(matches[0]['is_owner'])


class Phase08IntakeAndBoardTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.reporter = User.objects.create_user(username='phase8-reporter', password='valid-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.reporter)
        self.other_reporter = User.objects.create_user(username='phase8-other', password='valid-password-123')
        self.other_reporter.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.other_reporter)
        self.department = Department.objects.create(name='IT', description='Computer support')
        self.other_department = Department.objects.create(name='Facilities', description='Building support')
        self.category = Category.objects.create(name='Equipment', description='Equipment issues')
        self.admin = User.objects.create_superuser(username='phase8-admin', password='valid-password-123')
        self.manager = User.objects.create_user(username='phase8-manager', password='valid-password-123')
        self.manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.manager, department=self.department)
        self.client.force_login(self.reporter)

    def issue_data(self, **overrides):
        values = {
            'title': 'Computer 12 will not start',
            'description': 'The computer in Lab 3 does not start after pressing the power button.',
            'location': 'Lab 3',
            'asset_identifier': 'Computer 12',
            'category': self.category.pk,
            'severity': Issue.Severity.MEDIUM,
            'is_visible': 'on',
        }
        values.update(overrides)
        return values

    def create_issue(self, **overrides):
        values = {
            'title': 'Computer 12 will not start',
            'description': 'The computer in Lab 3 does not start after pressing the power button.',
            'location': 'Lab 3',
            'asset_identifier': 'Computer 12',
            'category': self.category,
            'created_by': self.other_reporter,
            'is_visible': True,
        }
        values.update(overrides)
        return Issue.objects.create(**values)

    @override_settings(RESOLVELOOP_AI_ENABLED=True, RESOLVELOOP_AUTO_ROUTE_ENABLED=True)
    def test_duplicate_review_happens_before_save_and_classifier_call(self):
        existing = self.create_issue()
        with patch('issues.views.classify_departments') as classifier:
            response = self.client.post(reverse('issues:issue_create'), self.issue_data())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'issues/duplicate_review.html')
        self.assertContains(response, existing.reference)
        self.assertContains(response, 'Continue and create a separate report')
        self.assertEqual(Issue.objects.count(), 1)
        classifier.assert_not_called()

    @override_settings(RESOLVELOOP_AI_ENABLED=True, RESOLVELOOP_AUTO_ROUTE_ENABLED=False)
    def test_explicit_continue_revalidates_saves_once_and_runs_classifier_once(self):
        self.create_issue()
        self.client.post(reverse('issues:issue_create'), self.issue_data())
        with patch('issues.views.classify_departments', return_value={
            'model': MODEL_ID, 'scores': [], 'error': 'missing_credentials',
        }) as classifier:
            response = self.client.post(
                reverse('issues:issue_create'),
                self.issue_data(continue_new='1'),
            )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Issue.objects.count(), 2)
        classifier.assert_called_once()

    def test_invalid_final_confirmation_does_not_create_an_issue(self):
        self.create_issue()
        self.client.post(reverse('issues:issue_create'), self.issue_data())
        response = self.client.post(
            reverse('issues:issue_create'),
            self.issue_data(continue_new='1', title='   '),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Issue.objects.count(), 1)

    def test_joining_from_review_votes_only_and_never_creates_a_new_issue(self):
        existing = self.create_issue()
        with patch('issues.views.classify_departments') as classifier:
            review = self.client.post(reverse('issues:issue_create'), self.issue_data())
            self.assertEqual(review.status_code, 200)
            response = self.client.post(
                reverse('issues:issue_vote', args=[existing.pk]),
                {'action': 'join'},
            )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Issue.objects.count(), 1)
        self.assertTrue(existing.affected_users.filter(pk=self.reporter.pk).exists())
        self.assertFalse(WorkOrder.objects.exists())
        classifier.assert_not_called()

    def test_admin_priority_board_sorts_and_annotates_without_mutating_on_get(self):
        ordinary = self.create_issue(status=Issue.Status.OPEN, severity=Issue.Severity.MEDIUM)
        urgent = self.create_issue(
            status=Issue.Status.PENDING_REVIEW,
            severity=Issue.Severity.MEDIUM,
            severity_confirmed=False,
            classifier_result={
                'critical_safety_score': 0.76,
                'decision': {'reason': 'critical_safety_review'},
            },
        )
        updates_before = IssueUpdate.objects.count()
        self.client.force_login(self.admin)
        response = self.client.get(reverse('issues:admin_dashboard'))
        priorities = list(response.context['priority_issues'])
        self.assertEqual(priorities[0].pk, urgent.pk)
        self.assertTrue(priorities[0].priority_details['urgent'])
        self.assertIn(ordinary, priorities)
        self.assertEqual(IssueUpdate.objects.count(), updates_before)

    def test_admin_filters_survive_pagination_and_sorting_occurs_before_page(self):
        issues = []
        for index in range(11):
            issue = self.create_issue(
                title=f'Printer {index}',
                description=f'Printer {index} needs repair in Lab 3.',
                status=Issue.Status.OPEN,
                asset_identifier=f'Printer-{index}',
            )
            WorkOrder.objects.create(
                issue=issue,
                department=self.department,
                task_description='Inspect printer',
            )
            issues.append(issue)
        critical = self.create_issue(
            title='Critical board item',
            description='Urgent synthetic safety report.',
            status=Issue.Status.REOPENED,
            severity=Issue.Severity.CRITICAL,
            asset_identifier='Critical-1',
        )
        WorkOrder.objects.create(issue=critical, department=self.department, task_description='Review report')
        self.client.force_login(self.admin)
        response = self.client.get(reverse('issues:admin_dashboard'), {
            'status': Issue.Status.OPEN,
            'department': self.department.pk,
            'category': self.category.pk,
            'page': 2,
        })
        self.assertEqual(len(response.context['priority_issues']), 1)
        self.assertNotIn(critical, response.context['priority_issues'])
        self.assertIn('status=open', response.context['filter_query'])
        self.assertIn(f'department={self.department.pk}', response.context['filter_query'])
        self.assertIn(f'category={self.category.pk}', response.context['filter_query'])

    def test_votes_change_calculated_priority_and_admin_counts_parent_once(self):
        issue = self.create_issue(status=Issue.Status.OPEN, severity=Issue.Severity.LOW)
        first_order = WorkOrder.objects.create(issue=issue, department=self.department, task_description='IT work')
        WorkOrder.objects.create(issue=issue, department=self.other_department, task_description='Facilities work')
        self.client.force_login(self.admin)
        before = self.client.get(reverse('issues:admin_dashboard'))
        issue_before = next(item for item in before.context['priority_issues'] if item.pk == issue.pk)
        self.assertEqual(before.context['page_obj'].paginator.count, 1)
        old_score = issue_before.priority_details['score']
        self.client.force_login(self.reporter)
        self.client.post(reverse('issues:issue_vote', args=[issue.pk]), {'action': 'join'})
        self.client.force_login(self.admin)
        after = self.client.get(reverse('issues:admin_dashboard'))
        issue_after = next(item for item in after.context['priority_issues'] if item.pk == issue.pk)
        self.assertEqual(issue_after.priority_details['score'], old_score + 1)
        self.assertEqual(WorkOrder.objects.filter(issue=issue).count(), 2)

    def test_manager_priority_board_is_department_scoped_and_filters_cannot_escape(self):
        own_issue = self.create_issue(status=Issue.Status.OPEN)
        own_order = WorkOrder.objects.create(issue=own_issue, department=self.department, task_description='Own task')
        other_issue = self.create_issue(
            status=Issue.Status.OPEN,
            title='Other department report',
            asset_identifier='Other-1',
        )
        other_order = WorkOrder.objects.create(
            issue=other_issue,
            department=self.other_department,
            task_description='Other task',
        )
        self.client.force_login(self.manager)
        response = self.client.get(reverse('issues:manager_dashboard'))
        self.assertEqual([order.pk for order in response.context['priority_orders']], [own_order.pk])
        self.assertNotContains(response, other_order.reference)
        invalid_filter = self.client.get(reverse('issues:manager_dashboard'), {
            'department': self.other_department.pk,
        })
        self.assertEqual([order.pk for order in invalid_filter.context['priority_orders']], [own_order.pk])

    def test_worker_dashboard_shows_inherited_priority_for_assigned_order(self):
        issue = self.create_issue(status=Issue.Status.OPEN, severity=Issue.Severity.HIGH)
        worker = get_user_model().objects.create_user(username='phase8-worker', password='valid-password-123')
        worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=worker, department=self.department)
        order = WorkOrder.objects.create(
            issue=issue,
            department=self.department,
            task_description='Repair the computer',
            status=WorkOrder.Status.ASSIGNED,
            assigned_to=worker,
        )
        self.client.force_login(worker)

        response = self.client.get(reverse('issues:worker_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Priority:')
        self.assertContains(response, 'Community impact')
        self.assertEqual(response.context['assigned_orders'][0].pk, order.pk)
