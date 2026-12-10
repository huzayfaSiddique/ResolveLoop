import math
import os
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from config.settings import _environment_flag

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, ensure_role_groups
from .ai_utils import MODEL_ID, NONE_LABEL, classify_departments
from .intelligence import decide_routing
from .models import Department, Issue, IssueUpdate, WorkOrder
from .workflow import apply_ai_routing, create_work_orders


class ClassifierAdapterTests(SimpleTestCase):
    def setUp(self):
        self.it = SimpleNamespace(
            pk=1, name='IT', description='Computer and network support', is_active=True,
        )
        self.facilities = SimpleNamespace(
            pk=2, name='Facilities', description='Building and equipment maintenance', is_active=True,
        )
        self.text = 'A workstation cannot connect to the office network.'

    def test_adapter_maps_dynamic_labels_and_keeps_multilabel_scores_independent(self):
        def fake_classifier(text, labels, *, multi_label):
            self.assertEqual(text, self.text)
            self.assertTrue(multi_label)
            self.assertEqual(len(labels), 3)
            return {
                'labels': [labels[1], labels[2], labels[0]],
                'scores': [0.71, 0.08, 0.91],
            }

        result = classify_departments(self.text, [self.it, self.facilities], classifier=fake_classifier)
        self.assertEqual(result['model'], MODEL_ID)
        self.assertEqual(result['scores'][0]['department_id'], self.it.pk)
        self.assertEqual(result['scores'][0]['score'], 0.91)
        self.assertEqual(result['scores'][1]['department_id'], self.facilities.pk)
        self.assertAlmostEqual(sum(item['score'] for item in result['scores']), 1.70)
        self.assertIsNone(result['scores'][-1]['department_id'])
        self.assertEqual(result['scores'][-1]['label'], NONE_LABEL)

    def test_adapter_rejects_invalid_model_outputs(self):
        invalid_outputs = [
            {'labels': ['unknown', 'other', NONE_LABEL], 'scores': [0.9, 0.1, 0.0]},
            {'labels': ['IT — Computer and network support'] * 3, 'scores': [0.9, 0.2, 0.1]},
            {'labels': ['IT — Computer and network support', 'Facilities — Building and equipment maintenance', NONE_LABEL], 'scores': [math.nan, 0.1, 0.0]},
            {'labels': ['IT — Computer and network support'], 'scores': [0.9]},
        ]
        for raw_output in invalid_outputs:
            with self.subTest(raw_output=raw_output):
                result = classify_departments(
                    self.text, [self.it, self.facilities],
                    classifier=lambda *_args, **_kwargs: raw_output,
                )
                self.assertEqual(result['error'], 'invalid_model_response')
                self.assertEqual(result['scores'], [])

    def test_adapter_falls_back_for_overlong_input_and_missing_dependencies(self):
        called = False

        def fake_classifier(*_args, **_kwargs):
            nonlocal called
            called = True
            return {}

        result = classify_departments(
            'x' * 2001, [self.it], classifier=fake_classifier,
        )
        self.assertEqual(result['error'], 'input_too_long')
        self.assertFalse(called)
        with patch('issues.ai_utils._load_classifier', side_effect=ImportError):
            result = classify_departments(self.text, [self.it])
        self.assertEqual(result['error'], 'ai_dependencies_missing')

    def test_adapter_surfaces_unexpected_programming_errors(self):
        with self.assertRaises(TypeError):
            classify_departments(
                self.text, [self.it],
                classifier=lambda *_args, **_kwargs: (_ for _ in ()).throw(TypeError('bug')),
            )


class RoutingPolicyTests(SimpleTestCase):
    def setUp(self):
        self.result = {
            'model': MODEL_ID,
            'scores': [
                {'department_id': 1, 'label': 'IT — Computers', 'score': 0.94},
                {'department_id': None, 'label': NONE_LABEL, 'score': 0.18},
            ],
        }
        self.issue = SimpleNamespace(severity=Issue.Severity.MEDIUM)

    def decision(self, result=None, *, severity=None, eligible=(1,), enabled=True):
        self.issue.severity = severity or Issue.Severity.MEDIUM
        return decide_routing(
            self.result if result is None else result,
            self.issue,
            eligible,
            enabled=enabled,
        )

    def test_clear_eligible_candidate_direct_routes_only_when_enabled(self):
        self.assertEqual(self.decision()['action'], 'auto_route')
        self.assertEqual(self.decision(enabled=False)['reason'], 'automatic_routing_disabled')

    def test_thresholds_critical_and_eligibility_fail_to_manual_review(self):
        self.assertEqual(self.decision(severity=Issue.Severity.CRITICAL)['reason'], 'critical_safety_review')
        self.assertEqual(self.decision(eligible=(2,))['reason'], 'department_unavailable')
        low = {
            **self.result,
            'scores': [
                {'department_id': 1, 'label': 'IT — Computers', 'score': 0.84},
                {'department_id': None, 'label': NONE_LABEL, 'score': 0.10},
            ],
        }
        self.assertEqual(self.decision(low)['reason'], 'score_below_threshold')
        overlap = {
            **self.result,
            'scores': [
                {'department_id': 1, 'label': 'IT — Computers', 'score': 0.93},
                {'department_id': 2, 'label': 'Facilities — Buildings', 'score': 0.70},
                {'department_id': None, 'label': NONE_LABEL, 'score': 0.05},
            ],
        }
        self.assertEqual(self.decision(overlap)['reason'], 'possible_multiple_departments')
        threshold_edge = {
            **self.result,
            'scores': [
                {'department_id': 1, 'label': 'IT — Computers', 'score': 0.85},
                {'department_id': 2, 'label': 'Facilities — Buildings', 'score': 0.65},
                {'department_id': None, 'label': NONE_LABEL, 'score': 0.05},
            ],
        }
        self.assertEqual(self.decision(threshold_edge)['reason'], 'possible_multiple_departments')
        unclear = {
            **self.result,
            'scores': [
                {'department_id': None, 'label': NONE_LABEL, 'score': 0.91},
                {'department_id': 1, 'label': 'IT — Computers', 'score': 0.08},
            ],
        }
        self.assertEqual(self.decision(unclear)['reason'], 'unclear_candidate')

    def test_policy_rejects_nan_and_scores_without_none_candidate(self):
        malformed = {
            **self.result,
            'scores': [
                {'department_id': 1, 'label': 'IT', 'score': math.nan},
                {'department_id': None, 'label': NONE_LABEL, 'score': 0.1},
            ],
        }
        self.assertEqual(self.decision(malformed)['reason'], 'classifier_failed')
        missing_none = {
            **self.result,
            'scores': [
                {'department_id': 1, 'label': 'IT', 'score': 0.94},
                {'department_id': 2, 'label': 'Facilities', 'score': 0.10},
            ],
        }
        self.assertEqual(self.decision(missing_none)['reason'], 'classifier_failed')

    def test_environment_flags_parse_false_without_python_truthiness(self):
        with patch.dict(os.environ, {'RESOLVELOOP_TEST_FLAG': 'false'}):
            self.assertFalse(_environment_flag('RESOLVELOOP_TEST_FLAG'))
        with patch.dict(os.environ, {'RESOLVELOOP_TEST_FLAG': 'yes'}):
            self.assertTrue(_environment_flag('RESOLVELOOP_TEST_FLAG'))


class AIRoutingWorkflowTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.it = Department.objects.create(name='IT', description='Computer and network support')
        self.facilities = Department.objects.create(name='Facilities', description='Building and equipment maintenance')
        self.unmanaged = Department.objects.create(name='Library', description='Library services')
        self.reporter = User.objects.create_user(username='ai-reporter', password='valid-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.reporter)
        self.manager = User.objects.create_user(username='ai-manager', password='valid-password-123')
        self.manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.manager, department=self.it)
        self.admin = User.objects.create_superuser(username='ai-admin', password='valid-password-123')
        self.client.force_login(self.reporter)

    def post_issue(self, title='Network outage', severity=Issue.Severity.MEDIUM):
        return self.client.post(reverse('issues:issue_create'), {
            'title': title,
            'description': 'The workstation cannot connect to the network.',
            'location': 'Main office',
            'severity': severity,
            'is_visible': '',
        })

    def clear_result(self, department=None):
        department = department or self.it
        return {
            'model': MODEL_ID,
            'scores': [
                {'department_id': department.pk, 'label': f'{department.name} — {department.description}', 'score': 0.94},
                {'department_id': None, 'label': NONE_LABEL, 'score': 0.18},
            ],
        }

    @override_settings(RESOLVELOOP_AI_ENABLED=False, RESOLVELOOP_AUTO_ROUTE_ENABLED=True)
    def test_ai_disabled_does_not_call_classifier_and_keeps_manual_creation(self):
        with patch('issues.views.classify_departments', side_effect=AssertionError('classifier should stay lazy')):
            response = self.post_issue()
        issue = Issue.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(issue.routing_method, Issue.RoutingMethod.MANUAL_REVIEW)
        self.assertFalse(issue.work_orders.exists())

    @override_settings(RESOLVELOOP_AI_ENABLED=True, RESOLVELOOP_AUTO_ROUTE_ENABLED=False)
    def test_suggestions_save_after_report_and_remain_admin_only(self):
        def classify_after_save(text, departments):
            self.assertEqual(Issue.objects.count(), 1)
            self.assertIn('Network outage', text)
            self.assertNotIn('Main office', text)
            self.assertEqual(list(departments), [self.it, self.facilities, self.unmanaged])
            return self.clear_result()

        with patch('issues.views.classify_departments', side_effect=classify_after_save) as classifier:
            response = self.post_issue()
        issue = Issue.objects.get()
        self.assertEqual(response.status_code, 302)
        classifier.assert_called_once()
        self.assertEqual(issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(issue.routing_method, Issue.RoutingMethod.MANUAL_REVIEW)
        self.assertEqual(issue.classifier_result['decision']['reason'], 'automatic_routing_disabled')
        self.assertFalse(issue.work_orders.exists())
        self.assertTrue(issue.updates.filter(action='ai_manual_review').exists())
        self.assertNotContains(self.client.get(issue.get_absolute_url()), 'AI suggestions')
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('issues:admin_dashboard')), 'AI suggestions')
        self.assertContains(self.client.get(reverse('issues:issue_route', args=[issue.pk])), 'not calibrated confidence')

    @override_settings(RESOLVELOOP_AI_ENABLED=True, RESOLVELOOP_AUTO_ROUTE_ENABLED=True)
    def test_eligible_clear_result_creates_one_unassigned_ai_order(self):
        with patch('issues.views.classify_departments', return_value=self.clear_result()):
            response = self.post_issue()
        issue = Issue.objects.get()
        order = issue.work_orders.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(issue.status, Issue.Status.OPEN)
        self.assertEqual(issue.routing_method, Issue.RoutingMethod.AI_DIRECT)
        self.assertEqual(order.department, self.it)
        self.assertIsNone(order.assigned_to)
        self.assertEqual(issue.updates.filter(action='ai_direct').count(), 1)

    @override_settings(RESOLVELOOP_AI_ENABLED=True, RESOLVELOOP_AUTO_ROUTE_ENABLED=True)
    def test_model_failure_and_critical_issue_stay_in_manual_review(self):
        failure = {'model': MODEL_ID, 'scores': [], 'error': 'model_unavailable'}
        with patch('issues.views.classify_departments', return_value=failure):
            response = self.post_issue()
        failed_issue = Issue.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(failed_issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(failed_issue.classifier_result['error'], 'model_unavailable')
        self.assertFalse(failed_issue.work_orders.exists())

        with patch('issues.views.classify_departments', return_value=self.clear_result()):
            response = self.post_issue(title='Critical network outage', severity=Issue.Severity.CRITICAL)
        critical_issue = Issue.objects.latest('pk')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(critical_issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(critical_issue.classifier_result['decision']['reason'], 'critical_safety_review')
        self.assertFalse(critical_issue.work_orders.exists())

    def test_ai_workflow_refuses_managerless_and_stale_direct_routes(self):
        issue = Issue.objects.create(
            title='Library device', description='A device has failed.', location='Library', created_by=self.reporter,
        )
        decision = apply_ai_routing(issue, self.clear_result(self.unmanaged), automatic_enabled=True)
        self.assertEqual(decision['reason'], 'department_unavailable')
        self.assertFalse(issue.work_orders.exists())

        stale_issue = Issue.objects.create(
            title='Already routed', description='Manual route already exists.', location='Main office', created_by=self.reporter,
        )
        create_work_orders(self.admin, stale_issue, [(self.it, 'Inspect the network.')])
        before_result = stale_issue.classifier_result
        decision = apply_ai_routing(stale_issue, self.clear_result(), automatic_enabled=True)
        self.assertEqual(decision['reason'], 'issue_no_longer_pending')
        self.assertEqual(stale_issue.work_orders.count(), 1)
        self.assertEqual(stale_issue.classifier_result, before_result)
