from io import BytesIO
from tempfile import TemporaryDirectory
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test.utils import override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, WORKER, ensure_role_groups
from .forms import MAX_UPLOAD_BYTES
from .models import Category, Department, Issue, IssueUpdate, WorkOrder
from .access import accessible_issues, accessible_orders, visible_issues
from .admin import DepartmentAdminForm


class PublicPageTests(TestCase):
    def test_home_page_uses_shared_layout(self):
        response = self.client.get(reverse('issues:home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'issues/home.html')
        self.assertContains(response, 'Issues In. Solutions Out.')
        self.assertContains(response, 'Create your account')
        self.assertContains(response, 'verify the outcome')
        self.assertContains(response, 'Skip to main content')
        self.assertContains(response, 'id="primary-navigation"')
        self.assertContains(response, 'aria-controls="primary-navigation"')

    def test_about_page_uses_shared_layout(self):
        response = self.client.get(reverse('issues:about'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'issues/about.html')
        self.assertContains(response, 'A report should always have')
        self.assertContains(response, 'People remain responsible for every decision.')
        self.assertNotContains(response, 'Operational features will be added')

    def test_unknown_page_is_not_found(self):
        self.assertEqual(self.client.get('/not-a-page/').status_code, 404)


class DomainModelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='reporter', password='example-password')
        self.department = Department.objects.create(name='Facilities', description='Building and equipment')
        self.issue = Issue.objects.create(
            title='Broken light', description='The hallway light is out.',
            location='North Hall', created_by=self.user,
        )

    def test_issue_and_work_order_defaults_and_references(self):
        order = WorkOrder.objects.create(issue=self.issue, department=self.department, task_description='Replace lamp')
        self.assertEqual(self.issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(self.issue.severity, Issue.Severity.MEDIUM)
        self.assertEqual(self.issue.reference, f'RL-{self.issue.pk:04d}')
        self.assertEqual(order.status, WorkOrder.Status.PENDING_ASSIGNMENT)
        self.assertEqual(order.reference, f'WO-{order.pk:04d}')
        self.assertEqual(self.issue.work_orders.count(), 1)

    def test_many_to_many_membership_does_not_duplicate(self):
        self.issue.affected_users.add(self.user, self.user)
        self.assertEqual(self.issue.affected_users.count(), 1)

    def test_department_is_protected_when_referenced(self):
        WorkOrder.objects.create(issue=self.issue, department=self.department, task_description='Repair')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.department.delete()

    def test_user_can_have_only_one_profile(self):
        UserProfile.objects.create(user=self.user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            UserProfile.objects.create(user=self.user)

    def test_optional_media_fields_are_empty_by_default(self):
        order = WorkOrder.objects.create(issue=self.issue, department=self.department, task_description='Inspect')
        self.assertFalse(self.issue.photo)
        self.assertFalse(self.issue.attachment)
        self.assertFalse(order.resolution_photo)


class ObjectScopeTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.reporter = User.objects.create_user(username='owner', password='valid-password-123')
        self.other = User.objects.create_user(username='other', password='valid-password-123')
        self.manager_a = User.objects.create_user(username='manager-a', password='valid-password-123')
        self.worker_a = User.objects.create_user(username='worker-a', password='valid-password-123')
        self.worker_b = User.objects.create_user(username='worker-b', password='valid-password-123')
        self.department_a = Department.objects.create(name='IT', description='IT support')
        self.department_b = Department.objects.create(name='Facilities', description='Building maintenance')
        self.manager_a.groups.add(Group.objects.get(name=MANAGER))
        self.worker_a.groups.add(Group.objects.get(name=WORKER))
        self.worker_b.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.manager_a, department=self.department_a)
        UserProfile.objects.create(user=self.worker_a, department=self.department_a)
        UserProfile.objects.create(user=self.worker_b, department=self.department_b)
        self.private = Issue.objects.create(title='Private', description='Details', location='A', created_by=self.reporter)
        self.public = Issue.objects.create(title='Public', description='Details', location='B', created_by=self.reporter, is_visible=True)
        self.order_a = WorkOrder.objects.create(issue=self.private, department=self.department_a, task_description='IT task', assigned_to=self.worker_a)
        self.order_b = WorkOrder.objects.create(issue=self.public, department=self.department_b, task_description='Facility task', assigned_to=self.worker_b)

    def test_ordinary_users_see_visible_issues_and_own_private_only(self):
        self.assertQuerySetEqual(visible_issues(self.other), [self.public])
        self.assertQuerySetEqual(visible_issues(self.reporter), [self.private, self.public], ordered=False)

    def test_manager_scope_follows_department_orders(self):
        self.assertQuerySetEqual(accessible_orders(self.manager_a), [self.order_a])
        self.assertQuerySetEqual(accessible_issues(self.manager_a), [self.private, self.public], ordered=False)

    def test_worker_scope_follows_assigned_orders(self):
        self.assertQuerySetEqual(accessible_orders(self.worker_a), [self.order_a])
        self.assertQuerySetEqual(accessible_issues(self.worker_a), [self.private, self.public], ordered=False)

    def test_cancelled_orders_do_not_grant_operational_access(self):
        self.order_a.status = WorkOrder.Status.CANCELLED
        self.order_a.save(update_fields=['status'])

        self.assertQuerySetEqual(accessible_orders(self.worker_a), [])
        self.assertQuerySetEqual(accessible_issues(self.worker_a), [self.public])
        self.assertQuerySetEqual(accessible_orders(self.manager_a), [])
        self.assertQuerySetEqual(accessible_issues(self.manager_a), [self.public])


class ReporterPortalTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.reporter = User.objects.create_user(username='reporter-one', password='valid-password-123')
        self.other = User.objects.create_user(username='reporter-two', password='valid-password-123')
        self.client.force_login(self.reporter)

    def issue_data(self, **overrides):
        data = {
            'title': 'Computer will not start',
            'description': 'The computer in Lab 3 does not start after the power button is pressed.',
            'location': 'Lab 3',
            'asset_identifier': 'Computer 12',
            'severity': Issue.Severity.MEDIUM,
            'is_visible': 'on',
        }
        data.update(overrides)
        return data

    def create_issue(self, **overrides):
        values = {
            'title': 'Shared computer issue',
            'description': 'Details for the shared report.',
            'location': 'Lab 3',
            'created_by': self.reporter,
        }
        values.update(overrides)
        return Issue.objects.create(**values)

    def image_upload(self, name='photo.png', image_format='PNG'):
        from PIL import Image
        content = BytesIO()
        Image.new('RGB', (12, 8), 'blue').save(content, format=image_format)
        return SimpleUploadedFile(name, content.getvalue(), content_type='image/png')

    def test_create_ignores_injected_owner_and_workflow_fields(self):
        data = self.issue_data(
            created_by=self.other.pk, status=Issue.Status.CLOSED,
            routing_method=Issue.RoutingMethod.AI_DIRECT, severity_confirmed='on',
        )
        response = self.client.post(reverse('issues:issue_create'), data)
        issue = Issue.objects.get()
        self.assertRedirects(response, reverse('issues:issue_detail', args=[issue.pk]))
        issue.refresh_from_db()
        self.assertEqual(issue.created_by, self.reporter)
        self.assertEqual(issue.status, Issue.Status.PENDING_REVIEW)
        self.assertEqual(issue.routing_method, Issue.RoutingMethod.MANUAL_REVIEW)
        self.assertFalse(issue.severity_confirmed)
        self.assertEqual(issue.updates.filter(action='issue_created').count(), 1)

    def test_report_form_discloses_hosted_classification_boundary(self):
        response = self.client.get(reverse('issues:issue_create'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Reports are private by default.')
        self.assertContains(response, 'may be sent to the hosted classifier when AI routing is enabled.')
        self.assertContains(response, 'Private and reporter-marked critical reports are not sent.')

    def test_whitespace_required_fields_are_rejected(self):
        response = self.client.post(reverse('issues:issue_create'), self.issue_data(title='   '))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Issue.objects.exists())
        self.assertContains(response, 'Enter a short summary')

    def test_photo_and_pdf_are_validated_and_private_evidence_is_protected(self):
        temp_media = TemporaryDirectory()
        self.addCleanup(temp_media.cleanup)
        with override_settings(MEDIA_ROOT=temp_media.name):
            pdf = SimpleUploadedFile('evidence.pdf', b'%PDF-1.7\nexample', content_type='application/pdf')
            response = self.client.post(
                reverse('issues:issue_create'), self.issue_data(photo=self.image_upload(), attachment=pdf),
            )
            issue = Issue.objects.get()
            self.assertRedirects(response, reverse('issues:issue_detail', args=[issue.pk]))
            self.assertTrue(issue.photo.name.startswith('issues/photos/'))
            self.assertTrue(issue.attachment.name.startswith('issues/attachments/'))
            image_response = self.client.get(reverse('issues:evidence', args=['issue_photo', issue.pk]))
            self.assertEqual(image_response.status_code, 200)
            self.assertIn('inline', image_response['Content-Disposition'])
            pdf_response = self.client.get(reverse('issues:evidence', args=['issue_attachment', issue.pk]))
            self.assertEqual(pdf_response.status_code, 200)
            self.assertIn('attachment', pdf_response['Content-Disposition'])
            self.assertEqual(b''.join(pdf_response.streaming_content), b'%PDF-1.7\nexample')
            self.client.force_login(self.other)
            public_photo = self.client.get(reverse('issues:evidence', args=['issue_photo', issue.pk]))
            self.assertEqual(public_photo.status_code, 200)

    def test_bad_image_pdf_and_oversized_uploads_are_rejected(self):
        response = self.client.post(
            reverse('issues:issue_create'), self.issue_data(photo=SimpleUploadedFile('fake.png', b'not an image')),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Issue.objects.exists())
        response = self.client.post(
            reverse('issues:issue_create'), self.issue_data(attachment=SimpleUploadedFile('bad.pdf', b'not pdf')),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Issue.objects.exists())
        large = SimpleUploadedFile('large.png', b'x' * (MAX_UPLOAD_BYTES + 1))
        response = self.client.post(reverse('issues:issue_create'), self.issue_data(photo=large))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Issue.objects.exists())

    def test_another_reporter_cannot_see_private_issue_or_evidence(self):
        issue = self.create_issue()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse('issues:issue_detail', args=[issue.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('issues:evidence', args=['issue_photo', issue.pk])).status_code, 404)

    def test_community_list_shows_visible_but_not_private_issues(self):
        private = self.create_issue(title='Private title')
        public = self.create_issue(title='Visible title', is_visible=True)
        response = self.client.get(reverse('issues:issue_list'))
        self.assertContains(response, public.title)
        self.assertNotContains(response, private.title)

    def test_impact_count_counts_reporter_once_and_avoids_per_card_count_queries(self):
        issue = self.create_issue(is_visible=True)
        issue.affected_users.add(self.reporter, self.other)

        response = self.client.get(reverse('issues:issue_list'))

        with self.assertNumQueries(0):
            impact_count = response.context['issues'][0].impact_count
        self.assertEqual(impact_count, 2)
        self.assertEqual(len(response.context['issues']), 1)

    def test_visible_issue_search_and_pagination_keep_filters(self):
        for index in range(12):
            self.create_issue(title=f'Printer {index}', is_visible=True)
        response = self.client.get(reverse('issues:issue_list'), {'q': 'Printer', 'page': 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['issues']), 2)
        self.assertContains(response, 'q=Printer&amp;page=1')

    def test_votes_are_idempotent_owner_blocked_and_rejected_after_close(self):
        issue = self.create_issue(is_visible=True)
        vote_url = reverse('issues:issue_vote', args=[issue.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(vote_url, {'action': 'join'}).status_code, 302)
        self.client.post(vote_url, {'action': 'join'})
        issue.refresh_from_db()
        self.assertEqual(issue.affected_users.count(), 1)
        self.assertEqual(issue.updates.filter(action='vote_joined').count(), 1)
        self.assertEqual(self.client.post(vote_url, {'action': 'unjoin'}).status_code, 302)
        self.client.post(vote_url, {'action': 'unjoin'})
        issue.refresh_from_db()
        self.assertEqual(issue.affected_users.count(), 0)
        self.client.force_login(self.reporter)
        self.assertEqual(self.client.post(vote_url, {'action': 'join'}).status_code, 403)
        issue.status = Issue.Status.AWAITING_VERIFICATION
        issue.save()
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(vote_url, {'action': 'join'}).status_code, 403)
        issue.status = Issue.Status.CLOSED
        issue.save()
        self.assertEqual(self.client.post(vote_url, {'action': 'join'}).status_code, 403)

    def test_missing_or_unknown_evidence_returns_not_found(self):
        issue = self.create_issue(is_visible=True)

        self.assertEqual(
            self.client.get(reverse('issues:evidence', args=['issue_photo', issue.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse('issues:evidence', args=['unknown_kind', issue.pk])).status_code,
            404,
        )

    def test_vote_endpoint_requires_post_and_csrf(self):
        issue = self.create_issue(is_visible=True)
        url = reverse('issues:issue_vote', args=[issue.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        csrf_client = self.client_class(enforce_csrf_checks=True)
        csrf_client.force_login(self.other)
        self.assertEqual(csrf_client.post(url, {'action': 'join'}).status_code, 403)

    def test_owner_can_edit_only_before_routing(self):
        issue = self.create_issue()
        edit_url = reverse('issues:issue_edit', args=[issue.pk])
        response = self.client.post(edit_url, self.issue_data(title='Updated title'))
        self.assertRedirects(response, reverse('issues:issue_detail', args=[issue.pk]))
        issue.refresh_from_db()
        self.assertEqual(issue.title, 'Updated title')
        self.assertEqual(issue.updates.filter(action='issue_edited').count(), 1)
        issue.status = Issue.Status.OPEN
        issue.save()
        self.assertEqual(self.client.get(edit_url).status_code, 404)

    def test_owner_cannot_change_visibility_after_votes_exist(self):
        issue = self.create_issue(is_visible=True)
        issue.affected_users.add(self.other)
        response = self.client.post(
            reverse('issues:issue_edit', args=[issue.pk]), self.issue_data(is_visible=''),
        )
        self.assertEqual(response.status_code, 200)
        issue.refresh_from_db()
        self.assertTrue(issue.is_visible)
        self.assertContains(response, 'Visibility cannot be changed after members have voted.')

    def test_owner_cannot_edit_while_a_department_request_is_pending(self):
        issue = self.create_issue()
        IssueUpdate.objects.create(
            issue=issue,
            actor=self.other,
            action='department_request',
            request_type=IssueUpdate.RequestType.CAPACITY,
            request_state=IssueUpdate.RequestState.PENDING,
        )
        edit_url = reverse('issues:issue_edit', args=[issue.pk])

        self.assertEqual(self.client.get(edit_url).status_code, 404)
        response = self.client.post(edit_url, self.issue_data(title='Should not save'))
        self.assertEqual(response.status_code, 404)
        issue.refresh_from_db()
        self.assertEqual(issue.title, 'Shared computer issue')

    def test_my_reports_and_affected_list_are_user_scoped(self):
        owned = self.create_issue(title='My private report')
        joined = self.create_issue(title='Shared incident', is_visible=True)
        joined.affected_users.add(self.reporter)
        self.client.force_login(self.other)
        my_response = self.client.get(reverse('issues:my_reports'))
        affected_response = self.client.get(reverse('issues:affected_issues'))
        self.assertNotContains(my_response, owned.title)
        self.assertNotContains(affected_response, joined.title)

    def test_delete_requires_admin_and_confirmation_post(self):
        issue = self.create_issue()
        delete_url = reverse('issues:issue_delete', args=[issue.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(delete_url).status_code, 403)
        admin_user = get_user_model().objects.create_superuser(username='admin', password='valid-password-123')
        self.client.force_login(admin_user)
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        self.assertTrue(Issue.objects.filter(pk=issue.pk).exists())
        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse('issues:my_reports'))
        self.assertFalse(Issue.objects.filter(pk=issue.pk).exists())


class ManualWorkflowViewTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.department = Department.objects.create(name='Facilities', description='Building support')
        self.other_department = Department.objects.create(name='IT', description='Technology support')
        self.reporter = User.objects.create_user(username='manual-reporter', password='valid-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.reporter)
        self.manager = User.objects.create_user(username='manual-manager', password='valid-password-123')
        self.manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.manager, department=self.department)
        self.other_manager = User.objects.create_user(username='other-manager', password='valid-password-123')
        self.other_manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.other_manager, department=self.other_department)
        self.worker = User.objects.create_user(username='manual-worker', password='valid-password-123')
        self.worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.worker, department=self.department)
        self.admin = User.objects.create_superuser(username='manual-admin', password='valid-password-123')
        self.media_directory = TemporaryDirectory()
        self.addCleanup(self.media_directory.cleanup)
        media_settings = override_settings(MEDIA_ROOT=self.media_directory.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.issue = Issue.objects.create(
            title='Ceiling leak',
            description='Water is leaking from the ceiling in the east corridor.',
            location='East corridor',
            created_by=self.reporter,
        )

    def login(self, user):
        self.client.force_login(user)

    def route_issue(self):
        self.login(self.admin)
        response = self.client.post(reverse('issues:issue_route', args=[self.issue.pk]), {
            'departments-TOTAL_FORMS': '10', 'departments-INITIAL_FORMS': '0',
            'departments-MIN_NUM_FORMS': '1', 'departments-MAX_NUM_FORMS': '10',
            'departments-0-department': self.department.pk,
            'departments-0-task_description': 'Inspect the roof and repair the leak.',
            'severity': self.issue.severity, 'severity_reason': '',
            'confirm_severity': 'on',
        })
        self.assertEqual(response.status_code, 302)
        self.issue.refresh_from_db()
        return self.issue.work_orders.get()

    def acknowledge_order(self, order):
        self.login(self.manager)
        return self.client.post(reverse('issues:workorder_acknowledge', args=[order.pk]), {
            'severity': self.issue.severity,
        })

    def assign_order(self, order):
        deadline = timezone.localtime(timezone.now() + timedelta(days=2)).strftime('%Y-%m-%dT%H:%M')
        return self.client.post(reverse('issues:workorder_assign', args=[order.pk]), {
            'worker': self.worker.pk,
            'deadline': deadline,
            'reason': '',
        })

    def photo_upload(self):
        from PIL import Image
        content = BytesIO()
        Image.new('RGB', (10, 10), 'green').save(content, format='PNG')
        return SimpleUploadedFile('completion.png', content.getvalue(), content_type='image/png')

    def test_admin_route_requires_review_and_sets_manual_state(self):
        self.login(self.admin)
        route_url = reverse('issues:issue_route', args=[self.issue.pk])
        response = self.client.get(reverse('issues:admin_dashboard'))
        self.assertContains(response, self.issue.reference)
        self.assertEqual(self.client.get(route_url).status_code, 200)
        self.assertFalse(WorkOrder.objects.exists())

        response = self.client.post(route_url, {
            'departments-TOTAL_FORMS': '10', 'departments-INITIAL_FORMS': '0',
            'departments-MIN_NUM_FORMS': '1', 'departments-MAX_NUM_FORMS': '10',
            'departments-0-department': self.department.pk,
            'departments-0-task_description': 'Inspect the roof and repair the leak.',
            'severity': self.issue.severity, 'severity_reason': '',
            'confirm_severity': 'on',
        })
        self.assertRedirects(response, reverse('issues:issue_detail', args=[self.issue.pk]))
        self.issue.refresh_from_db()
        order = self.issue.work_orders.get()
        self.assertEqual(self.issue.status, Issue.Status.OPEN)
        self.assertEqual(self.issue.routing_method, Issue.RoutingMethod.MANUAL)
        self.assertTrue(self.issue.severity_confirmed)
        self.assertEqual(order.status, WorkOrder.Status.PENDING_ASSIGNMENT)
        self.assertEqual(order.updates.get(action='issue_routed').new_status, Issue.Status.OPEN)

    def test_admin_resolution_board_uses_real_order_counts_and_same_origin_detail(self):
        first_order = WorkOrder.objects.create(
            issue=self.issue, department=self.department, task_description='Inspect the ceiling',
            status=WorkOrder.Status.COMPLETED,
        )
        WorkOrder.objects.create(
            issue=self.issue, department=self.other_department, task_description='Check electrical safety',
            status=WorkOrder.Status.IN_PROGRESS,
        )
        self.issue.status = Issue.Status.IN_PROGRESS
        self.issue.save(update_fields=['status'])
        self.login(self.admin)

        response = self.client.get(reverse('issues:admin_dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Resolution board')
        self.assertContains(response, '1/2')
        self.assertContains(response, 'Facilities · IT')
        self.assertContains(response, 'data-issue-inspector')
        issue_detail = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertEqual(issue_detail['X-Frame-Options'], 'SAMEORIGIN')
        self.assertEqual(first_order.status, WorkOrder.Status.COMPLETED)

    def test_issue_detail_scopes_explorer_and_timeline_to_the_viewing_role(self):
        department_order = WorkOrder.objects.create(
            issue=self.issue, department=self.department, task_description='Inspect local ceiling',
            assigned_to=self.worker, status=WorkOrder.Status.IN_PROGRESS,
        )
        other_order = WorkOrder.objects.create(
            issue=self.issue, department=self.other_department, task_description='Inspect remote wiring',
            status=WorkOrder.Status.ASSIGNED,
        )
        IssueUpdate.objects.create(
            issue=self.issue, work_order=department_order, actor=self.worker,
            action='work_started', comment='DO_NOT_RENDER_INTERNAL_NOTE',
        )
        IssueUpdate.objects.create(
            issue=self.issue, work_order=other_order, actor=self.other_manager,
            action='work_started', comment='OTHER_DEPARTMENT_INTERNAL_NOTE',
        )

        self.login(self.manager)
        manager_response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertEqual(manager_response.status_code, 200)
        self.assertEqual([order.pk for order in manager_response.context['explorer_work_orders']], [department_order.pk])
        self.assertEqual(len(manager_response.context['timeline_events']), 1)
        self.assertContains(manager_response, 'Work started')
        self.assertNotContains(manager_response, 'DO_NOT_RENDER_INTERNAL_NOTE')
        self.assertNotContains(manager_response, 'OTHER_DEPARTMENT_INTERNAL_NOTE')

        self.login(self.worker)
        worker_response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertEqual([order.pk for order in worker_response.context['explorer_work_orders']], [department_order.pk])
        self.assertEqual(len(worker_response.context['timeline_events']), 1)

        self.login(self.reporter)
        reporter_response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertNotContains(reporter_response, 'DO_NOT_RENDER_INTERNAL_NOTE')
        self.assertNotContains(reporter_response, 'OTHER_DEPARTMENT_INTERNAL_NOTE')

    def test_manager_owner_still_sees_only_their_department_explorer_nodes(self):
        manager_owned_issue = Issue.objects.create(
            title='Manager owned synthetic report', description='Test scope', location='Facilities wing',
            created_by=self.manager,
        )
        own_order = WorkOrder.objects.create(
            issue=manager_owned_issue, department=self.department, task_description='Own department task',
        )
        WorkOrder.objects.create(
            issue=manager_owned_issue, department=self.other_department, task_description='Other department task',
        )
        self.login(self.manager)

        response = self.client.get(reverse('issues:issue_detail', args=[manager_owned_issue.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual([order.pk for order in response.context['explorer_work_orders']], [own_order.pk])
        self.assertNotContains(response, 'Other department task')

    def test_only_super_admin_sees_saved_ai_scores_on_issue_detail(self):
        self.issue.classifier_result = {
            'model': '@cf/cloudflare/clef-flash',
            'scores': [{'department_id': self.department.pk, 'label': 'Facilities', 'score': 0.842}],
            'decision': {'action': 'manual_review', 'reason': 'automatic_routing_disabled', 'message': 'Manual review is required.'},
        }
        self.issue.save(update_fields=['classifier_result'])

        self.login(self.admin)
        admin_response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertContains(admin_response, 'AI suggestion and route decision')
        self.assertContains(admin_response, '0.842')

        self.login(self.reporter)
        reporter_response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertNotContains(reporter_response, 'AI suggestion and route decision')
        self.assertNotContains(reporter_response, '0.842')

    def test_admin_can_route_multiple_distinct_responsibilities_and_reporter_sees_safe_progress(self):
        self.issue.is_visible = True
        self.issue.save(update_fields=['is_visible'])
        self.login(self.admin)
        response = self.client.post(reverse('issues:issue_route', args=[self.issue.pk]), {
            'severity': self.issue.severity, 'severity_reason': '',
            'confirm_severity': 'on',
            'departments-TOTAL_FORMS': '10', 'departments-INITIAL_FORMS': '0',
            'departments-MIN_NUM_FORMS': '1', 'departments-MAX_NUM_FORMS': '10',
            'departments-0-department': self.department.pk,
            'departments-0-task_description': 'Inspect the roof and repair the leak.',
            'departments-1-department': self.department.pk,
            'departments-1-task_description': 'Dry and repaint the east corridor ceiling.',
        })
        self.assertRedirects(response, reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertEqual(self.issue.work_orders.count(), 2)
        self.login(self.reporter)
        response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertContains(response, '0/2 work orders complete')
        self.assertContains(response, 'Pending assignment')
        self.assertNotContains(response, 'Dry and repaint the east corridor ceiling.')
        self.login(self.other_manager)
        response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Dry and repaint the east corridor ceiling.')
        self.login(self.worker)
        response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Dry and repaint the east corridor ceiling.')

    def test_routing_rejects_exact_duplicate_department_task_pair(self):
        self.login(self.admin)
        response = self.client.post(reverse('issues:issue_route', args=[self.issue.pk]), {
            'severity': self.issue.severity, 'severity_reason': '',
            'confirm_severity': 'on',
            'departments-TOTAL_FORMS': '10', 'departments-INITIAL_FORMS': '0',
            'departments-MIN_NUM_FORMS': '1', 'departments-MAX_NUM_FORMS': '10',
            'departments-0-department': self.department.pk,
            'departments-0-task_description': 'Inspect the roof.',
            'departments-1-department': self.department.pk,
            'departments-1-task_description': 'Inspect the roof.',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'duplicate department and work-description')
        self.assertFalse(WorkOrder.objects.exists())

    def test_manager_transfer_request_moves_scope_after_admin_approval(self):
        order = self.route_issue()
        self.login(self.manager)
        request_url = reverse('issues:workorder_request', args=[order.pk])
        response = self.client.post(request_url, {
            'request_type': IssueUpdate.RequestType.TRANSFER,
            'target_department': self.other_department.pk,
            'reason': 'The specialist equipment belongs to IT.',
        })
        self.assertRedirects(response, reverse('issues:workorder_detail', args=[order.pk]))
        request_update = IssueUpdate.objects.get(request_state=IssueUpdate.RequestState.PENDING)
        self.login(self.admin)
        review_url = reverse('issues:request_review', args=[request_update.pk])
        response = self.client.post(review_url, {
            'approved': 'True', 'reason': 'Approved after confirming department responsibility.',
        })
        self.assertRedirects(response, reverse('issues:admin_dashboard'))
        order.refresh_from_db()
        request_update.refresh_from_db()
        replacement = self.issue.work_orders.exclude(pk=order.pk).get()
        self.assertEqual(order.status, WorkOrder.Status.CANCELLED)
        self.assertEqual(replacement.department, self.other_department)
        self.assertEqual(request_update.request_state, IssueUpdate.RequestState.APPROVED)
        self.assertEqual(self.client.get(review_url).status_code, 404)
        self.login(self.manager)
        self.assertEqual(self.client.get(reverse('issues:workorder_detail', args=[order.pk])).status_code, 404)
        self.login(self.other_manager)
        self.assertEqual(self.client.get(reverse('issues:workorder_detail', args=[replacement.pk])).status_code, 200)

    def test_routing_rejects_department_without_active_manager_and_nonadmin(self):
        empty_department = Department.objects.create(name='Library', description='Library support')
        self.login(self.admin)
        response = self.client.post(reverse('issues:issue_route', args=[self.issue.pk]), {
            'departments-TOTAL_FORMS': '10', 'departments-INITIAL_FORMS': '0',
            'departments-MIN_NUM_FORMS': '1', 'departments-MAX_NUM_FORMS': '10',
            'departments-0-department': empty_department.pk,
            'departments-0-task_description': 'Check the reading room.',
            'severity': self.issue.severity, 'severity_reason': '',
            'confirm_severity': 'on',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'active Department Manager')
        self.assertFalse(WorkOrder.objects.exists())
        self.login(self.reporter)
        self.assertEqual(self.client.get(reverse('issues:admin_dashboard')).status_code, 403)


    def test_http_lifecycle_and_evidence_are_scoped(self):
        order = self.route_issue()
        self.assertEqual(self.acknowledge_order(order).status_code, 302)
        response = self.assign_order(order)
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.assigned_to, self.worker)

        self.login(self.worker)
        worker_dashboard = self.client.get(reverse('issues:worker_dashboard'))
        self.assertContains(worker_dashboard, order.reference)
        self.assertContains(worker_dashboard, '0/1 work orders complete')
        self.assertEqual(self.client.get(reverse('issues:workorder_start', args=[order.pk])).status_code, 405)
        start_url = reverse('issues:workorder_start', args=[order.pk])
        csrf_client = self.client_class(enforce_csrf_checks=True)
        csrf_client.force_login(self.worker)
        self.assertEqual(csrf_client.post(start_url).status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, WorkOrder.Status.ASSIGNED)
        self.assertRedirects(self.client.post(start_url), reverse('issues:workorder_detail', args=[order.pk]))
        complete_url = reverse('issues:workorder_complete', args=[order.pk])
        response = self.client.post(complete_url, {'resolution_remarks': '   '})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Completion remarks are required.')
        response = self.client.post(complete_url, {
            'resolution_remarks': 'Repaired the roof flashing.',
            'resolution_photo': self.photo_upload(),
        })
        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.issue.refresh_from_db()
        self.assertEqual(order.status, WorkOrder.Status.COMPLETED)
        self.assertEqual(self.issue.status, Issue.Status.AWAITING_VERIFICATION)
        completion_event = self.issue.updates.get(action='work_completed')
        self.assertTrue(completion_event.evidence)
        evidence_url = reverse('issues:evidence', args=['resolution_photo', order.pk])
        history_url = reverse('issues:evidence', args=['history_evidence', completion_event.pk])
        self.assertEqual(self.client.get(evidence_url).status_code, 200)
        self.assertEqual(self.client.get(history_url).status_code, 200)

        self.login(self.reporter)
        issue_detail = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertContains(issue_detail, 'Department progress')
        self.assertContains(issue_detail, 'Awaiting verification')
        self.assertEqual(self.client.get(evidence_url)['Content-Type'], 'image/png')
        self.assertEqual(self.client.get(reverse('issues:workorder_detail', args=[order.pk])).status_code, 200)
        self.login(self.other_manager)
        self.assertEqual(self.client.get(evidence_url).status_code, 404)
        self.assertEqual(self.client.get(history_url).status_code, 404)
        self.assertEqual(self.client.get(reverse('issues:workorder_detail', args=[order.pk])).status_code, 404)

        self.login(self.reporter)
        verify_url = reverse('issues:issue_verify', args=[self.issue.pk])
        response = self.client.post(verify_url, {'accepted': 'no', 'reason': 'The corridor is still wet.'})
        self.assertRedirects(response, reverse('issues:issue_detail', args=[self.issue.pk]))
        self.issue.refresh_from_db()
        self.assertEqual(self.issue.status, Issue.Status.REOPENED)
        self.login(self.manager)
        rework_url = reverse('issues:issue_rework', args=[self.issue.pk])
        self.assertEqual(self.client.get(rework_url).status_code, 200)
        response = self.client.post(rework_url, {'orders': [order.pk], 'reason': 'The repair did not hold.'})
        self.assertRedirects(response, reverse('issues:issue_detail', args=[self.issue.pk]))
        order.refresh_from_db()
        self.issue.refresh_from_db()
        self.assertEqual(order.status, WorkOrder.Status.PENDING_ASSIGNMENT)
        self.assertEqual(self.issue.status, Issue.Status.OPEN)
        self.assertEqual(self.issue.updates.get(action='work_completed').comment, 'Repaired the roof flashing.')
        self.assertEqual(self.client.get(history_url).status_code, 200)

    def test_manager_and_worker_dashboards_filter_to_their_own_orders(self):
        order = self.route_issue()
        self.login(self.manager)
        response = self.client.get(reverse('issues:manager_dashboard'))
        self.assertContains(response, order.reference)
        self.login(self.other_manager)
        self.assertNotContains(self.client.get(reverse('issues:manager_dashboard')), order.reference)
        self.assertEqual(self.client.get(reverse('issues:workorder_detail', args=[order.pk])).status_code, 404)


class DepartmentDeactivationAdminTests(TestCase):
    def test_department_cannot_be_deactivated_with_active_work_orders(self):
        reporter = get_user_model().objects.create_user(username='department-admin-reporter')
        department = Department.objects.create(name='Active Department', description='Support')
        issue = Issue.objects.create(
            title='Broken item', description='An item is broken.', location='Room 1', created_by=reporter,
        )
        WorkOrder.objects.create(
            issue=issue, department=department, task_description='Repair the item',
            status=WorkOrder.Status.IN_PROGRESS,
        )
        form = DepartmentAdminForm(data={
            'name': department.name, 'description': department.description, 'is_active': False,
        }, instance=department)
        self.assertFalse(form.is_valid())
        self.assertIn('active work orders', str(form.errors))

    def test_department_can_be_deactivated_after_work_is_complete(self):
        reporter = get_user_model().objects.create_user(username='completed-department-reporter')
        department = Department.objects.create(name='Completed Department', description='Support')
        issue = Issue.objects.create(
            title='Fixed item', description='An item was broken.', location='Room 2', created_by=reporter,
        )
        WorkOrder.objects.create(
            issue=issue, department=department, task_description='Repair the item',
            status=WorkOrder.Status.COMPLETED,
        )
        form = DepartmentAdminForm(data={
            'name': department.name, 'description': department.description, 'is_active': False,
        }, instance=department)
        self.assertTrue(form.is_valid(), form.errors)
