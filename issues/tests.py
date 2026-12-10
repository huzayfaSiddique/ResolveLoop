from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, WORKER
from accounts.permissions import ensure_role_groups
from .models import Category, Department, Issue, WorkOrder
from .access import accessible_issues, accessible_orders, visible_issues


class PublicPageTests(TestCase):
    def test_home_page_uses_shared_layout(self):
        response = self.client.get(reverse('issues:home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'issues/home.html')
        self.assertContains(response, 'Issues In. Solutions Out.')

    def test_about_page_uses_shared_layout(self):
        response = self.client.get(reverse('issues:about'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'issues/about.html')
        self.assertContains(response, 'semester MVP')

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
        self.assertQuerySetEqual(accessible_issues(self.manager_a), [self.private])

    def test_worker_scope_follows_assigned_orders(self):
        self.assertQuerySetEqual(accessible_orders(self.worker_a), [self.order_a])
        self.assertQuerySetEqual(accessible_issues(self.worker_a), [self.private])
