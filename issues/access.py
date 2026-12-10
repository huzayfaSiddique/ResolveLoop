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
        return WorkOrder.objects.filter(
            department=user.userprofile.department,
        ).exclude(status=WorkOrder.Status.CANCELLED)
    if role == WORKER:
        return WorkOrder.objects.filter(assigned_to=user).exclude(status=WorkOrder.Status.CANCELLED)
    return WorkOrder.objects.filter(issue__created_by=user).exclude(status=WorkOrder.Status.CANCELLED)


def accessible_issues(user):
    role = role_of(user)
    if role == 'Super Admin':
        return Issue.objects.all()
    if role == MANAGER:
        relevant_order = Q(work_orders__department=user.userprofile.department) & ~Q(
            work_orders__status=WorkOrder.Status.CANCELLED
        )
        return Issue.objects.filter(Q(is_visible=True) | Q(created_by=user) | relevant_order).distinct()
    if role == WORKER:
        relevant_order = Q(work_orders__assigned_to=user) & ~Q(work_orders__status=WorkOrder.Status.CANCELLED)
        return Issue.objects.filter(Q(is_visible=True) | Q(created_by=user) | relevant_order).distinct()
    return visible_issues(user)


def can_view_evidence(user, kind, issue):
    """Allow only known issue evidence to viewers who can access its report."""
    if kind not in {'issue_photo', 'issue_attachment'}:
        return False
    return user.is_authenticated and accessible_issues(user).filter(pk=issue.pk).exists()
