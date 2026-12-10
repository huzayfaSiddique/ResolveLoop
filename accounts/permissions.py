from django.contrib.auth.models import Group

REPORTER = 'Reporter'
MANAGER = 'Department Manager'
WORKER = 'Worker'
ROLE_GROUPS = (REPORTER, MANAGER, WORKER)


def role_of(user):
    """Return a single valid operational role or None for invalid membership."""
    if not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return 'Super Admin'
    roles = list(user.groups.filter(name__in=ROLE_GROUPS).values_list('name', flat=True))
    if len(roles) != 1:
        return None
    if roles[0] in (MANAGER, WORKER):
        profile = getattr(user, 'userprofile', None)
        if not profile or not profile.department_id or not profile.department.is_active:
            return None
    return roles[0]


def department_of(user):
    role = role_of(user)
    if role not in (MANAGER, WORKER):
        return None
    return user.userprofile.department


def ensure_role_groups():
    for name in ROLE_GROUPS:
        Group.objects.get_or_create(name=name)
