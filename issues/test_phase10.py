from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from accounts.permissions import REPORTER, WORKER, ensure_role_groups
from issues.models import Department


class Phase10PresentationAcceptanceTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        self.department = Department.objects.create(name='IT', description='Synthetic test support.')
        User = get_user_model()
        self.reporter = User.objects.create_user(username='presentation-reporter', password='valid-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        self.worker = User.objects.create_user(username='presentation-worker', password='valid-password-123')
        self.worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.worker, department=self.department)

    def test_navigation_and_role_dashboards_render_useful_empty_states(self):
        home_response = self.client.get(reverse('issues:home'))
        self.assertContains(home_response, 'aria-label="Main navigation"')
        self.assertContains(home_response, reverse('accounts:login'))

        self.client.force_login(self.reporter)
        issue_list = self.client.get(reverse('issues:issue_list'))
        self.assertContains(issue_list, 'No issues found')
        self.assertContains(issue_list, 'Report an issue')

        self.client.force_login(self.worker)
        worker_dashboard = self.client.get(reverse('issues:worker_dashboard'))
        self.assertContains(worker_dashboard, 'No assigned work is waiting to start.')
        self.assertContains(worker_dashboard, 'No task is currently in progress.')
        self.assertContains(worker_dashboard, 'No completed tasks yet.')
