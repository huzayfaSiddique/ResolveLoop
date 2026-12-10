from django.db.models import Q

from accounts.permissions import MANAGER, WORKER, role_of
from .models import Issue, WorkOrder


def visible_issues(user):
    if not user.is_authenticated:
        return Issue.objects.none()
    return Issue.objects.filter(Q(is_visible=True) | Q(created_by=user)).distinct()


def accessible_orders(user):
    role = role_of(user)
    if role == 'Super Admin':
        return WorkOrder.objects.all()
    if role == MANAGER:
        return WorkOrder.objects.filter(department=user.userprofile.department)
    if role == WORKER:
        return WorkOrder.objects.filter(assigned_to=user)
    return WorkOrder.objects.filter(issue__created_by=user)


def accessible_issues(user):
    role = role_of(user)
    if role == 'Super Admin':
        return Issue.objects.all()
    if role == MANAGER:
        return Issue.objects.filter(Q(created_by=user) | Q(work_orders__department=user.userprofile.department)).distinct()
    if role == WORKER:
        return Issue.objects.filter(Q(created_by=user) | Q(work_orders__assigned_to=user)).distinct()
    return visible_issues(user)
