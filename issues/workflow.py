from .models import IssueUpdate


def log_event(issue, actor, action, work_order=None, comment=''):
    """Append one audit event for a completed explicit workflow action."""
    return IssueUpdate.objects.create(
        issue=issue,
        work_order=work_order,
        actor=actor,
        action=action,
        comment=comment,
        previous_status=issue.status,
        new_status=issue.status,
    )
