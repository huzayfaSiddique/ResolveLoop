"""Create the synthetic demonstration dataset on an empty local database."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import UserProfile
from accounts.permissions import MANAGER, REPORTER, WORKER, ensure_role_groups
from issues.models import Category, Department, Issue, IssueUpdate, WorkOrder
from issues.workflow import (
    acknowledge_order,
    assign_worker,
    complete_order,
    create_work_orders,
    log_event,
    request_department_change,
    start_order,
    verify_issue,
)


DEPARTMENT_DATA = {
    'IT': 'Computers, networks, classroom technology and account support.',
    'Electrical': 'Lighting, wiring, sockets and safe electrical distribution.',
    'Mechanical': 'Air conditioning, ventilation, pumps and mechanical equipment.',
    'Facilities': 'Buildings, furniture, doors, plumbing and shared spaces.',
}

REPORTER_USERNAMES = ('demo_reporter_a', 'demo_reporter_b')
MANAGER_USERNAMES = {
    'IT': 'demo_manager_it',
    'Electrical': 'demo_manager_electrical',
    'Mechanical': 'demo_manager_mechanical',
    'Facilities': 'demo_manager_facilities',
}
WORKER_USERNAMES = {
    'IT': ('demo_worker_it_a', 'demo_worker_it_b'),
    'Electrical': ('demo_worker_electrical',),
    'Mechanical': ('demo_worker_mechanical',),
    'Facilities': ('demo_worker_facilities', 'demo_worker_facilities_unavailable'),
}
DEMO_USERNAMES = frozenset({
    'demo_admin',
    *REPORTER_USERNAMES,
    *MANAGER_USERNAMES.values(),
    *(username for names in WORKER_USERNAMES.values() for username in names),
})
DEMO_ISSUE_TITLES = (
    'DEMO: Network printer is unavailable',
    'DEMO: Computer in Lab 3 will not start',
    'DEMO: Classroom air conditioning needs two departments',
    'DEMO: Workshop noticeboard repair was rejected',
    'DEMO: Water leak work is overdue',
    'DEMO: Classroom door awaits reporter verification',
    'DEMO: Projector repair is complete and accepted',
    'DEMO: Network cabling needs a transfer',
    'DEMO: Lecture room AV needs collaboration',
    'DEMO: Facilities requests additional capacity',
    'DEMO: Private supply room report',
)


class Command(BaseCommand):
    help = 'Seed synthetic ResolveLoop demo data on an empty local development database.'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Demo seeding is disabled unless DEBUG=True.')

        user_model = get_user_model()
        if self._demo_is_present(user_model):
            self.stdout.write(self.style.SUCCESS('The Phase 10 demo dataset already exists; no records were changed.'))
            return

        if self._database_has_data(user_model):
            raise CommandError(
                'This database already contains users or ResolveLoop records. '
                'Demo seeding only runs on an empty local database and never resets existing data.'
            )

        passwords = {username: secrets.token_urlsafe(18) for username in DEMO_USERNAMES}
        with transaction.atomic():
            ensure_role_groups()
            departments = {
                name: Department.objects.create(name=name, description=description)
                for name, description in DEPARTMENT_DATA.items()
            }
            categories = {
                name: Category.objects.create(
                    name=f'{name} support',
                    description=f'Synthetic {name.lower()} demonstration category.',
                    department=department,
                )
                for name, department in departments.items()
            }

            admin = user_model.objects.create_superuser(
                username='demo_admin',
                email='demo_admin@example.invalid',
                password=passwords['demo_admin'],
            )
            reporters = [
                self._create_user(user_model, username, REPORTER, passwords[username])
                for username in REPORTER_USERNAMES
            ]
            managers = {
                name: self._create_user(
                    user_model,
                    MANAGER_USERNAMES[name],
                    MANAGER,
                    passwords[MANAGER_USERNAMES[name]],
                    department=department,
                )
                for name, department in departments.items()
            }
            workers = {
                name: [
                    self._create_user(
                        user_model,
                        username,
                        WORKER,
                        passwords[username],
                        department=departments[name],
                        available=not username.endswith('_unavailable'),
                    )
                    for username in usernames
                ]
                for name, usernames in WORKER_USERNAMES.items()
            }

            issues = {
                title: self._create_issue(
                    reporters[index % len(reporters)],
                    categories,
                    title,
                    is_visible=title != DEMO_ISSUE_TITLES[-1],
                )
                for index, title in enumerate(DEMO_ISSUE_TITLES)
            }

            # Leave a visible report in the admin review queue.
            self._route(admin, issues[DEMO_ISSUE_TITLES[1]], [
                ('IT', 'Inspect the lab computer and restore normal startup.'),
            ])

            # Show a multi-department issue where one required order is complete.
            air_conditioning = issues[DEMO_ISSUE_TITLES[2]]
            air_orders = self._route(admin, air_conditioning, [
                ('Mechanical', 'Inspect the classroom air-conditioning unit.'),
                ('Electrical', 'Check the unit power supply and isolation switch.'),
            ])
            self._complete_order(
                air_orders[0], managers['Mechanical'], workers['Mechanical'][0],
            )

            rejected_issue = issues[DEMO_ISSUE_TITLES[3]]
            rejected_order = self._route(admin, rejected_issue, [
                ('Facilities', 'Repair the workshop noticeboard mounting.'),
            ])[0]
            self._complete_order(
                rejected_order, managers['Facilities'], workers['Facilities'][0],
            )
            verify_issue(
                rejected_issue.created_by,
                rejected_issue,
                accepted=False,
                reason='The board still moves when touched.',
            )

            overdue_order = self._route(admin, issues[DEMO_ISSUE_TITLES[4]], [
                ('Facilities', 'Find and repair the source of the storage room leak.'),
            ])[0]
            acknowledge_order(managers['Facilities'], overdue_order, severity=Issue.Severity.MEDIUM)
            assign_worker(
                managers['Facilities'],
                overdue_order,
                workers['Facilities'][0],
                timezone.now() + timedelta(days=2),
            )
            # Historical timestamps intentionally make this synthetic order appear overdue.
            overdue_at = timezone.now() - timedelta(hours=8)
            WorkOrder.objects.filter(pk=overdue_order.pk).update(
                assigned_at=overdue_at,
                deadline=timezone.now() - timedelta(hours=1),
            )

            awaiting_issue = issues[DEMO_ISSUE_TITLES[5]]
            awaiting_order = self._route(admin, awaiting_issue, [
                ('Facilities', 'Adjust the classroom door closer.'),
            ])[0]
            self._complete_order(
                awaiting_order, managers['Facilities'], workers['Facilities'][0],
            )

            accepted_issue = issues[DEMO_ISSUE_TITLES[6]]
            accepted_order = self._route(admin, accepted_issue, [
                ('IT', 'Replace the projector remote batteries and test operation.'),
            ])[0]
            self._complete_order(
                accepted_order, managers['IT'], workers['IT'][0],
            )
            verify_issue(accepted_issue.created_by, accepted_issue, accepted=True)

            transfer_order = self._route(admin, issues[DEMO_ISSUE_TITLES[7]], [
                ('IT', 'Identify ownership of the network cabling fault.'),
            ])[0]
            request_department_change(
                managers['IT'], transfer_order, IssueUpdate.RequestType.TRANSFER,
                'The physical cable repair is outside IT responsibility.',
                target_department=departments['Electrical'],
            )

            collaboration_order = self._route(admin, issues[DEMO_ISSUE_TITLES[8]], [
                ('IT', 'Diagnose the lecture room AV signal.'),
            ])[0]
            request_department_change(
                managers['IT'], collaboration_order, IssueUpdate.RequestType.COLLABORATION,
                'Mechanical support is needed to inspect the ceiling-mounted equipment.',
                target_department=departments['Mechanical'],
            )

            capacity_order = self._route(admin, issues[DEMO_ISSUE_TITLES[9]], [
                ('Facilities', 'Inspect the common area storage fixtures.'),
            ])[0]
            request_department_change(
                managers['Facilities'], capacity_order, IssueUpdate.RequestType.CAPACITY,
                'A second worker is needed to move the heavy fixtures safely.',
            )

        self.stdout.write(self.style.SUCCESS('Synthetic Phase 10 demo data created.'))
        self.stdout.write('Generated passwords are shown once; change them after the demonstration:')
        for username in sorted(passwords):
            self.stdout.write(f'  {username}: {passwords[username]}')
        self.stdout.write(
            'Data includes visible and private reports, manual review, a multi-department issue, '
            'rework, overdue work, pending requests, verification and closure examples.'
        )

    @staticmethod
    def _database_has_data(user_model):
        return any((
            user_model.objects.exists(),
            UserProfile.objects.exists(),
            Department.objects.exists(),
            Category.objects.exists(),
            Issue.objects.exists(),
            WorkOrder.objects.exists(),
            IssueUpdate.objects.exists(),
        ))

    @staticmethod
    def _demo_is_present(user_model):
        return (
            set(user_model.objects.filter(username__in=DEMO_USERNAMES).values_list('username', flat=True))
            == DEMO_USERNAMES
            and set(Department.objects.filter(name__in=DEPARTMENT_DATA).values_list('name', flat=True))
            == set(DEPARTMENT_DATA)
            and set(Category.objects.filter(department__name__in=DEPARTMENT_DATA).values_list('name', flat=True))
            == {f'{name} support' for name in DEPARTMENT_DATA}
            and set(Issue.objects.filter(title__in=DEMO_ISSUE_TITLES).values_list('title', flat=True))
            == set(DEMO_ISSUE_TITLES)
        )

    @staticmethod
    def _create_user(user_model, username, role, password, *, department=None, available=True):
        user = user_model.objects.create_user(
            username=username,
            email=f'{username}@example.invalid',
            password=password,
        )
        role_group = Group.objects.get(name=role)
        user.groups.add(role_group)
        if role in {MANAGER, WORKER}:
            UserProfile.objects.create(
                user=user,
                department=department,
                is_available=available,
            )
        return user

    @staticmethod
    def _create_issue(reporter, categories, title, *, is_visible):
        category = categories['IT'] if 'Computer' in title or 'Network' in title or 'Projector' in title else None
        issue = Issue.objects.create(
            title=title,
            description=f'{title.removeprefix("DEMO: ")} is a synthetic example for the local project demonstration.',
            location='Demonstration Building, Room 1',
            category=category,
            created_by=reporter,
            severity=Issue.Severity.MEDIUM,
            is_visible=is_visible,
        )
        log_event(issue, reporter, 'issue_created', comment='Synthetic demonstration report.')
        return issue

    @staticmethod
    def _route(admin, issue, task_rows):
        return create_work_orders(
            admin,
            issue,
            [(Department.objects.get(name=name), description) for name, description in task_rows],
        )

    @staticmethod
    def _complete_order(order, manager, worker):
        acknowledge_order(manager, order, severity=order.issue.severity)
        assign_worker(
            manager,
            order,
            worker,
            timezone.now() + timedelta(days=2),
        )
        start_order(worker, order)
        complete_order(worker, order, 'Synthetic demonstration work completed and checked.')
