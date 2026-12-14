
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.forms.models import inlineformset_factory
from django.test import TestCase
from django.urls import reverse

from issues.models import Department, Issue, WorkOrder
from .models import UserProfile
from .permissions import MANAGER, REPORTER, WORKER, department_of, ensure_role_groups, role_of
from .admin import OperationalUserChangeForm, UserProfileInlineFormSet


class SignupAndAuthenticationTests(TestCase):
    def setUp(self):
        ensure_role_groups()

    def test_signup_assigns_reporter_only_ignoring_privilege_fields(self):
        response = self.client.post(reverse('accounts:signup'), {
            'username': 'new-user', 'password1': 'LongExamplePass!73',
            'password2': 'LongExamplePass!73', 'is_superuser': 'true',
            'is_staff': 'true', 'groups': ['2'], 'department': '1',
        })
        self.assertRedirects(response, reverse('issues:dashboard'))
        user = get_user_model().objects.get(username='new-user')
        self.assertEqual(role_of(user), REPORTER)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertIsNone(user.userprofile.department)
        self.assertEqual(list(user.groups.values_list('name', flat=True)), [REPORTER])

    def test_invalid_signup_does_not_create_user_or_profile(self):
        response = self.client.post(reverse('accounts:signup'), {
            'username': 'new-user', 'password1': 'short', 'password2': 'different',
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username='new-user').exists())
        self.assertFalse(UserProfile.objects.exists())

    def test_anonymous_dashboard_redirects_with_next(self):
        response = self.client.get(reverse('issues:dashboard'))
        self.assertRedirects(response, f'{reverse("accounts:login")}?next={reverse("issues:dashboard")}')

    def test_logout_is_post_only(self):
        user = get_user_model().objects.create_user(username='member', password='valid-password-123')
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse('accounts:logout')).status_code, 405)
        response = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(response, reverse('issues:home'))


class RolePermissionTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        self.department = Department.objects.create(name='IT', description='Computers and network support')

    def user_with_role(self, username, role, department=None):
        user = get_user_model().objects.create_user(username=username, password='valid-password-123')
        user.groups.add(Group.objects.get(name=role))
        UserProfile.objects.create(user=user, department=department)
        return user

    def test_invalid_multi_role_and_missing_department_have_no_role(self):
        user = self.user_with_role('manager', MANAGER)
        self.assertIsNone(role_of(user))
        user.userprofile.department = self.department
        user.userprofile.save()
        user.groups.add(Group.objects.get(name=WORKER))
        self.assertIsNone(role_of(user))

    def test_role_and_department_helpers_require_active_membership(self):
        manager = self.user_with_role('manager', MANAGER, self.department)
        self.assertEqual(role_of(manager), MANAGER)
        self.assertEqual(department_of(manager), self.department)
        self.department.is_active = False
        self.department.save()
        self.assertIsNone(role_of(manager))

    def test_reporter_cannot_open_manager_dashboard(self):
        user = self.user_with_role('reporter', REPORTER)
        self.client.force_login(user)
        response = self.client.get(reverse('issues:manager_dashboard'))
        self.assertEqual(response.status_code, 403)

    def test_non_superuser_staff_cannot_open_admin(self):
        user = get_user_model().objects.create_user(username='staff', password='valid-password-123', is_staff=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get('/admin/').status_code, 403)

    def test_admin_user_form_requires_exactly_one_role(self):
        user = get_user_model().objects.create_user(username='configured', password='valid-password-123')
        form = OperationalUserChangeForm(
            data={'username': 'configured', 'groups': [], 'is_superuser': False}, instance=user,
        )
        self.assertFalse(form.is_valid())
        self.assertIn('exactly one operational role', str(form.errors))

    def test_admin_user_form_accepts_one_role(self):
        user = get_user_model().objects.create_user(username='configured', password='valid-password-123')
        reporter = Group.objects.get(name=REPORTER)
        form = OperationalUserChangeForm(
            data={
                'username': 'configured', 'groups': [reporter.pk], 'is_superuser': False,
                'date_joined': user.date_joined.isoformat(),
            }, instance=user,
        )
        self.assertTrue(form.is_valid(), form.errors)

    def test_super_admin_can_create_user_before_role_and_profile_are_assigned(self):
        admin_user = get_user_model().objects.create_superuser(
            username='account-admin', password='valid-password-123', email='admin@example.test',
        )
        self.client.force_login(admin_user)

        response = self.client.post('/admin/auth/user/add/', {
            'username': 'IT-manager',
            'password1': 'LongExamplePass!73',
            'password2': 'LongExamplePass!73',
            'userprofile-TOTAL_FORMS': '1',
            'userprofile-INITIAL_FORMS': '0',
            'userprofile-MIN_NUM_FORMS': '0',
            'userprofile-MAX_NUM_FORMS': '1',
        })

        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username='IT-manager')
        self.assertTrue(user.is_active)
        change_page = self.client.get(f'/admin/auth/user/{user.pk}/change/')
        self.assertEqual(change_page.status_code, 200)
        self.assertContains(change_page, 'userprofile-0-department')

    def test_admin_cannot_deactivate_worker_with_active_assignment(self):
        worker = self.user_with_role('assigned-worker', WORKER, self.department)
        reporter = self.user_with_role('worker-reporter', REPORTER)
        issue = Issue.objects.create(
            title='Broken light', description='The light is broken.', location='Hall', created_by=reporter,
        )
        WorkOrder.objects.create(
            issue=issue, department=self.department, assigned_to=worker,
            task_description='Replace the light', status=WorkOrder.Status.ASSIGNED,
        )
        form = OperationalUserChangeForm(data={
            'username': worker.username, 'groups': [Group.objects.get(name=WORKER).pk],
            'is_superuser': False, 'is_active': False, 'date_joined': worker.date_joined.isoformat(),
        }, instance=worker)
        self.assertFalse(form.is_valid())
        self.assertIn('active work', str(form.errors))

    def test_admin_cannot_make_assigned_worker_unavailable(self):
        worker = self.user_with_role('unavailable-worker', WORKER, self.department)
        reporter = self.user_with_role('availability-reporter', REPORTER)
        issue = Issue.objects.create(
            title='Broken light', description='The light is broken.', location='Hall', created_by=reporter,
        )
        WorkOrder.objects.create(
            issue=issue, department=self.department, assigned_to=worker,
            task_description='Replace the light', status=WorkOrder.Status.IN_PROGRESS,
        )
        formset_class = inlineformset_factory(
            get_user_model(), UserProfile, formset=UserProfileInlineFormSet,
            fields=('department', 'is_available'), extra=0, max_num=1,
        )
        profile = worker.userprofile
        formset = formset_class(data={
            'profile-TOTAL_FORMS': '1', 'profile-INITIAL_FORMS': '1',
            'profile-MIN_NUM_FORMS': '0', 'profile-MAX_NUM_FORMS': '1',
            'profile-0-id': str(profile.pk), 'profile-0-department': str(self.department.pk),
        }, instance=worker, prefix='profile')
        self.assertFalse(formset.is_valid())
        self.assertIn('active work', str(formset.non_form_errors()))

    def test_admin_cannot_deactivate_sole_manager_with_active_department_work(self):
        manager = self.user_with_role('sole-manager', MANAGER, self.department)
        reporter = self.user_with_role('manager-reporter', REPORTER)
        issue = Issue.objects.create(
            title='Broken door', description='The door is broken.', location='Hall', created_by=reporter,
        )
        WorkOrder.objects.create(
            issue=issue, department=self.department, task_description='Repair the door',
            status=WorkOrder.Status.PENDING_ASSIGNMENT,
        )
        form = OperationalUserChangeForm(data={
            'username': manager.username, 'groups': [Group.objects.get(name=MANAGER).pk],
            'is_superuser': False, 'is_active': False, 'date_joined': manager.date_joined.isoformat(),
        }, instance=manager)
        self.assertFalse(form.is_valid())
        self.assertIn('active Department Manager', str(form.errors))
