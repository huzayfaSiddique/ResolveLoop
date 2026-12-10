import math
import os
import json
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

    def response(self, answers=None, *, success=True):
        answers = answers or {
            'department_1': {'type': 'noul', 'noul': 0.91},
            'department_2': {'type': 'noul', 'noul': 0.70},
            'none_unclear': {'type': 'noul', 'noul': 0.08},
            'critical_safety': {'type': 'noul', 'noul': 0.02},
        }
        return {'success': success, 'result': {'model': 'clef-flash', 'answers': answers}}

    def classify(self, departments=None):
        return classify_departments(
            self.text, departments or [self.it, self.facilities],
            account_id='account', api_token='token',
        )

    @patch('issues.ai_utils._request_cloudflare')
    def test_adapter_builds_dynamic_questions_and_maps_independent_scores(self, request):
        request.return_value = self.response()
        result = self.classify()
        payload = request.call_args.args[0]
        self.assertEqual(payload['model'], 'clef-flash')
        self.assertEqual(payload['state'], self.text)
        self.assertEqual(set(payload['questions']), {
            'department_1', 'department_2', 'none_unclear', 'critical_safety',
        })
        self.assertIn('IT', payload['questions']['department_1']['instructions'])
        self.assertIn('Computer and network support', payload['questions']['department_1']['instructions'])
        self.assertEqual(result['model'], MODEL_ID)
        self.assertEqual(result['scores'][0]['department_id'], self.it.pk)
        self.assertEqual(result['scores'][0]['score'], 0.91)
        self.assertEqual(result['scores'][1]['department_id'], self.facilities.pk)
        self.assertEqual(result['critical_safety_score'], 0.02)
        self.assertIsNone(result['scores'][-1]['department_id'])
        self.assertEqual(result['scores'][-1]['label'], NONE_LABEL)

    @patch('issues.ai_utils._request_cloudflare')
    def test_department_updates_are_used_on_next_request_and_inactive_departments_excluded(self, request):
        request.return_value = self.response()
        changed = SimpleNamespace(pk=1, name='Technology', description='Devices and access', is_active=True)
        inactive = SimpleNamespace(pk=3, name='Old', description='Retired', is_active=False)
        self.classify([changed, inactive])
        instructions = request.call_args.args[0]['questions']
        self.assertIn('Technology', instructions['department_1']['instructions'])
        self.assertNotIn('department_3', instructions)

    @patch('issues.ai_utils._request_cloudflare')
    def test_malformed_missing_unknown_and_invalid_scores_fail_safely(self, request):
        malformed_answers = [
            {'department_1': {'type': 'score', 'noul': 0.9}},
            {'department_1': {'type': 'noul', 'noul': 0.9}},
            {**self.response()['result']['answers'], 'unexpected': {'type': 'noul', 'noul': .2}},
            {**self.response()['result']['answers'], 'department_2': {'type': 'noul', 'noul': math.nan}},
            {**self.response()['result']['answers'], 'department_2': {'type': 'noul', 'noul': 1.1}},
            {**self.response()['result']['answers'], 'department_2': {'type': 'noul', 'noul': 10 ** 1000}},
        ]
        for answers in malformed_answers:
            request.return_value = self.response(answers)
            self.assertEqual(self.classify()['error'], 'invalid_provider_response')
        request.return_value = self.response(success=False)
        self.assertEqual(self.classify()['error'], 'invalid_provider_response')

    @patch('issues.ai_utils._request_cloudflare')
    def test_missing_credentials_http_errors_timeout_and_connection_failure(self, request):
        self.assertEqual(classify_departments(self.text, [self.it])['error'], 'missing_credentials')
        from urllib.error import HTTPError, URLError
        for code, expected in [(401, 'authentication_failed'), (403, 'authentication_failed'), (429, 'rate_limited'), (503, 'provider_unavailable')]:
            request.side_effect = HTTPError('https://example.invalid', code, 'private body', {}, None)
            self.assertEqual(self.classify()['error'], expected)
        request.side_effect = TimeoutError()
        self.assertEqual(self.classify()['error'], 'request_timeout')
        request.side_effect = URLError('offline')
        self.assertEqual(self.classify()['error'], 'connection_failed')
        request.side_effect = json.JSONDecodeError('bad', '', 0)
        self.assertEqual(self.classify()['error'], 'invalid_provider_response')

    def test_http_request_uses_expected_endpoint_bearer_and_timeout(self):
        from unittest.mock import Mock
        from .ai_utils import _request_cloudflare
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = b'{"success": true}'
        with patch('issues.ai_utils.urlopen', return_value=response) as urlopen:
            _request_cloudflare(
                {'model': 'clef-flash'}, account_id='acct', api_token='secret-value',
            )
        request, = urlopen.call_args.args
        self.assertEqual(
            request.full_url,
            'https://api.cloudflare.com/client/v4/accounts/acct/ai/run/@cf/cloudflare/clef-flash',
        )
        self.assertEqual(request.get_header('Authorization'), 'Bearer secret-value')
        self.assertEqual(urlopen.call_args.kwargs['timeout'], 10)

    def test_empty_and_single_department_inputs_are_controlled(self):
        self.assertEqual(classify_departments(self.text, [], account_id='a', api_token='t')['error'], 'no_active_departments')
        with patch('issues.ai_utils._request_cloudflare') as request:
            request.return_value = self.response({
                'department_1': {'type': 'noul', 'noul': .91},
                'none_unclear': {'type': 'noul', 'noul': .08},
                'critical_safety': {'type': 'noul', 'noul': .02},
            })
            result = self.classify([self.it])
        self.assertEqual(len(result['scores']), 2)


class RoutingPolicyTests(SimpleTestCase):
    def setUp(self):
        self.result = {
            'model': MODEL_ID,
            'critical_safety_score': 0.02,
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
        self.assertEqual(self.decision({**self.result, 'critical_safety_score': 10 ** 1000})['reason'], 'classifier_failed')
        missing_none = {
            **self.result,
            'scores': [
                {'department_id': 1, 'label': 'IT', 'score': 0.94},
                {'department_id': 2, 'label': 'Facilities', 'score': 0.10},
            ],
        }
        self.assertEqual(self.decision(missing_none)['reason'], 'classifier_failed')

    def test_safety_none_unclear_and_single_department_rules(self):
        self.assertEqual(self.decision({**self.result, 'critical_safety_score': .50})['reason'], 'critical_safety_review')
        unclear_tie = {**self.result, 'scores': [
            {'department_id': 1, 'label': 'IT', 'score': .91},
            {'department_id': None, 'label': NONE_LABEL, 'score': .91},
        ]}
        self.assertEqual(self.decision(unclear_tie)['reason'], 'unclear_candidate')
        single = {**self.result, 'scores': [
            {'department_id': 1, 'label': 'IT', 'score': .85},
            {'department_id': None, 'label': NONE_LABEL, 'score': .10},
        ]}
        self.assertEqual(self.decision(single)['action'], 'auto_route')
        self.assertEqual(self.decision(single, eligible=())['reason'], 'department_unavailable')
        tie = {**self.result, 'scores': [
            {'department_id': 1, 'label': 'IT', 'score': .90},
            {'department_id': 2, 'label': 'Facilities', 'score': .90},
            {'department_id': None, 'label': NONE_LABEL, 'score': .01},
        ]}
        self.assertEqual(self.decision(tie)['reason'], 'possible_multiple_departments')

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

    def post_issue(
        self,
        title='Network outage',
        severity=Issue.Severity.MEDIUM,
        *,
        visible=True,
        description='The workstation cannot connect to the network.',
        location='Main office',
    ):
        return self.client.post(reverse('issues:issue_create'), {
            'title': title,
            'description': description,
            'location': location,
            'severity': severity,
            'is_visible': 'on' if visible else '',
        })

    def clear_result(self, department=None):
        department = department or self.it
        return {
            'model': MODEL_ID,
            'critical_safety_score': 0.02,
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
        def classify_after_save(text, departments, **kwargs):
            self.assertEqual(Issue.objects.count(), 1)
            self.assertIn('Network outage', text)
            self.assertNotIn('Main office', text)
            self.assertEqual(list(departments), [self.it, self.facilities, self.unmanaged])
            self.assertEqual(kwargs['model'], MODEL_ID)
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
        apply_ai_routing(issue, self.clear_result(), automatic_enabled=True)
        self.assertEqual(issue.work_orders.count(), 1)

    @override_settings(RESOLVELOOP_AI_ENABLED=True, RESOLVELOOP_AUTO_ROUTE_ENABLED=True)
    def test_model_failure_and_critical_issue_stay_in_manual_review(self):
        failure = {'model': MODEL_ID, 'scores': [], 'error': 'provider_unavailable'}
        with patch('issues.views.classify_departments', return_value=failure):
            response = self.post_issue()
        failed_issue = Issue.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(failed_issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(failed_issue.classifier_result['error'], 'provider_unavailable')
        self.assertFalse(failed_issue.work_orders.exists())

        with patch('issues.views.classify_departments') as classifier:
            response = self.post_issue(
                title='Critical network outage',
                severity=Issue.Severity.CRITICAL,
                description='Smoke is coming from the laboratory heating unit.',
                location='Science laboratory',
            )
        critical_issue = Issue.objects.latest('pk')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(critical_issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(critical_issue.classifier_result['decision']['reason'], 'critical_safety_review')
        classifier.assert_not_called()
        self.assertFalse(critical_issue.work_orders.exists())

    @override_settings(RESOLVELOOP_AI_ENABLED=True, RESOLVELOOP_AUTO_ROUTE_ENABLED=True)
    def test_private_issue_is_saved_and_reviewed_without_external_inference(self):
        with patch('issues.views.classify_departments') as classifier:
            response = self.post_issue(visible=False)
        issue = Issue.objects.get()
        self.assertEqual(response.status_code, 302)
        classifier.assert_not_called()
        self.assertEqual(issue.classifier_result['error'], 'private_report')
        self.assertEqual(issue.classifier_result['decision']['reason'], 'private_report_review')
        self.assertFalse(issue.work_orders.exists())

    def test_ai_workflow_refuses_managerless_and_stale_direct_routes(self):
        issue = Issue.objects.create(
            title='Library device', description='A device has failed.', location='Library',
            created_by=self.reporter, is_visible=True,
        )
        decision = apply_ai_routing(issue, self.clear_result(self.unmanaged), automatic_enabled=True)
        self.assertEqual(decision['reason'], 'department_unavailable')
        self.assertFalse(issue.work_orders.exists())

        inactive = Department.objects.create(name='Inactive', description='Retired service', is_active=False)
        inactive_issue = Issue.objects.create(
            title='Retired service request', description='Synthetic test only.', location='Test',
            created_by=self.reporter, is_visible=True,
        )
        decision = apply_ai_routing(inactive_issue, self.clear_result(inactive), automatic_enabled=True)
        self.assertEqual(decision['reason'], 'department_unavailable')
        self.assertFalse(inactive_issue.work_orders.exists())

        stale_issue = Issue.objects.create(
            title='Already routed', description='Manual route already exists.', location='Main office', created_by=self.reporter,
        )
        create_work_orders(self.admin, stale_issue, [(self.it, 'Inspect the network.')])
        before_result = stale_issue.classifier_result
        decision = apply_ai_routing(stale_issue, self.clear_result(), automatic_enabled=True)
        self.assertEqual(decision['reason'], 'issue_no_longer_pending')
        self.assertEqual(stale_issue.work_orders.count(), 1)
        self.assertEqual(stale_issue.classifier_result, before_result)
