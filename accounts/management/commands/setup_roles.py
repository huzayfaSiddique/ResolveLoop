from django.core.management.base import BaseCommand

from accounts.permissions import ensure_role_groups


class Command(BaseCommand):
    help = 'Create the standard operational role groups if missing.'

    def handle(self, *args, **options):
        ensure_role_groups()
        self.stdout.write(self.style.SUCCESS('Reporter, Department Manager, and Worker groups are ready.'))
