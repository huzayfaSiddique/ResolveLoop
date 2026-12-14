from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, WORKER, ensure_role_groups
from .models import Department, Issue, IssueUpdate, WorkOrder


class FrontendV3PresentationTests(TestCase):
    def setUp(self):
        ensure_role_groups()
        User = get_user_model()
        self.it = Department.objects.create(name='IT', description='Computer and network support')
        self.facilities = Department.objects.create(name='Facilities', description='Building maintenance')
        self.reporter = User.objects.create_user(username='v3-reporter', password='valid-password-123')
        self.reporter.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.reporter)
        self.voter = User.objects.create_user(username='v3-voter', password='valid-password-123')
        self.voter.groups.add(Group.objects.get(name=REPORTER))
        UserProfile.objects.create(user=self.voter)
        self.manager = User.objects.create_user(username='v3-manager', password='valid-password-123')
        self.manager.groups.add(Group.objects.get(name=MANAGER))
        UserProfile.objects.create(user=self.manager, department=self.it)
        self.worker = User.objects.create_user(username='v3-worker', password='valid-password-123')
        self.worker.groups.add(Group.objects.get(name=WORKER))
        UserProfile.objects.create(user=self.worker, department=self.it)
        self.admin = User.objects.create_superuser(username='v3-admin', password='valid-password-123')
        self.issue = Issue.objects.create(
            title='Network and door access issue',
            description='Wi-Fi is unavailable and the side door does not latch.',
            location='Synthetic review building',
            created_by=self.reporter,
            is_visible=True,
            status=Issue.Status.IN_PROGRESS,
        )
        self.it_order = WorkOrder.objects.create(
            issue=self.issue,
            department=self.it,
            task_description='Inspect the access point and test the network.',
            status=WorkOrder.Status.ASSIGNED,
            assigned_to=self.worker,
        )
        self.facilities_order = WorkOrder.objects.create(
            issue=self.issue,
            department=self.facilities,
            task_description='Inspect and repair the side door latch.',
            status=WorkOrder.Status.COMPLETED,
            resolution_remarks='The latch was adjusted.',
        )

    def test_parent_order_and_collaboration_loops_render_distinct_real_states(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-loop-status="in_progress"')
        self.assertContains(response, 'data-loop-status="assigned"')
        self.assertContains(response, 'data-completed="1" data-required="2"')
        self.assertContains(response, 'Inspect the access point and test the network.')
        self.assertContains(response, 'Inspect and repair the side door latch.')

    def test_reopened_and_cancelled_states_are_not_mislabeled_as_completion(self):
        self.client.force_login(self.admin)
        self.issue.status = Issue.Status.REOPENED
        self.issue.save(update_fields=['status'])
        response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertContains(response, 'Reopened for rework')
        cancelled = WorkOrder.objects.create(
            issue=self.issue,
            department=self.facilities,
            task_description='Superseded synthetic task.',
            status=WorkOrder.Status.CANCELLED,
        )
        task_response = self.client.get(reverse('issues:workorder_detail', args=[cancelled.pk]))
        self.assertContains(task_response, 'Cancelled · historical')
        self.assertNotContains(task_response, 'data-completed="2"')

    def test_svg_explorer_is_scoped_and_reporter_never_receives_internal_task_text(self):
        manager_detail = reverse('issues:issue_detail', args=[self.issue.pk])
        self.client.force_login(self.manager)
        response = self.client.get(manager_detail)
        self.assertContains(response, 'class="explorer-graph"')
        self.assertContains(response, self.it_order.reference)
        self.assertNotContains(response, self.facilities_order.reference)
        self.assertContains(response, 'Inspect the access point and test the network.')
        self.assertNotContains(response, 'Inspect and repair the side door latch.')

        self.client.force_login(self.reporter)
        reporter_response = self.client.get(manager_detail)
        self.assertContains(reporter_response, self.it_order.reference)
        self.assertNotContains(reporter_response, 'Inspect the access point and test the network.')
        self.assertNotContains(reporter_response, 'Assigned worker: v3-worker')

    def test_board_has_server_filter_context_and_display_controls(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('issues:admin_dashboard'), {'board-status': Issue.Status.IN_PROGRESS})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['board_page'].paginator.count, 1)
        self.assertContains(response, 'data-board-sort')
        self.assertContains(response, 'data-board-view="list"')
        self.assertContains(response, 'data-priority-score=')
        self.assertContains(response, 'data-completed="1" data-required="2"')

    def test_reporter_dashboard_shows_scoped_real_activity_and_verification_link(self):
        self.issue.status = Issue.Status.AWAITING_VERIFICATION
        self.issue.save(update_fields=['status'])
        self.client.force_login(self.reporter)
        response = self.client.get(reverse('issues:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['reporter_total_reports'], 1)
        self.assertEqual(response.context['reporter_verification_count'], 1)
        self.assertContains(response, 'Review completed work')
        self.assertContains(response, reverse('issues:issue_verify', args=[self.issue.pk]))

    def test_reporter_sees_generic_pending_coordination_blocker_without_internal_request_text(self):
        self.issue.status = Issue.Status.AWAITING_VERIFICATION
        self.issue.save(update_fields=['status'])
        IssueUpdate.objects.create(
            issue=self.issue,
            work_order=self.it_order,
            actor=self.manager,
            action='department_request',
            comment='INTERNAL: mechanical review reason',
            request_type=IssueUpdate.RequestType.COLLABORATION,
            request_state=IssueUpdate.RequestState.PENDING,
            requested_department=self.facilities,
        )
        self.client.force_login(self.reporter)
        response = self.client.get(reverse('issues:issue_detail', args=[self.issue.pk]))
        self.assertContains(response, 'department coordination request is awaiting review')
        self.assertNotContains(response, 'INTERNAL: mechanical review reason')
        self.assertFalse(response.context['can_verify'])
        self.assertNotContains(response, reverse('issues:issue_verify', args=[self.issue.pk]))

    def test_community_vote_form_and_analytics_drilldowns_use_existing_routes(self):
        self.client.force_login(self.voter)
        community = self.client.get(reverse('issues:issue_list'))
        self.assertContains(community, 'data-async-vote')
        self.assertContains(community, 'of 100 priority points')
        self.client.post(reverse('issues:issue_vote', args=[self.issue.pk]), {'action': 'join'})
        refreshed = self.client.get(reverse('issues:issue_list'))
        self.assertContains(refreshed, '2 reporting affected')
        self.assertContains(refreshed, 'Remove my vote')

        self.client.force_login(self.manager)
        analytics = self.client.get(reverse('issues:analytics'))
        self.assertContains(analytics, 'Open matching work')
        self.assertContains(analytics, reverse('issues:manager_dashboard') + '?status=assigned')
