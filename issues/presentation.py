"""Read-only, scoped descriptors used by the server-rendered workspace."""
from django.urls import reverse
from .models import Issue, WorkOrder


def board_lanes(items, *, orders=False):
    choices = WorkOrder.Status.choices if orders else Issue.Status.choices
    labels = {'pending_review': 'Needs review', 'open': 'Ready', 'awaiting_verification': 'Verify', 'reopened': 'Rework'}
    lanes = {key: {'key': key, 'label': labels.get(key, label), 'items': []} for key, label in choices}
    for record in items:
        issue = record.issue if orders else record
        lane = lanes.get(record.status)
        if lane is None:
            continue
        lane['items'].append({
            'reference': record.reference, 'title': issue.title, 'location': issue.location,
            'record_id': record.pk, 'parent_id': issue.pk,
            'created_at': record.routed_at if orders else record.created_at,
            'status': record.status, 'status_label': record.get_status_display(),
            'kind': 'order' if orders else 'issue',
            'department': record.department.name if orders else '',
            'assigned_to': record.assigned_to.get_username() if orders and record.assigned_to_id else '',
            'deadline': record.deadline if orders else None,
            'detail_url': reverse('issues:workorder_detail' if orders else 'issues:issue_detail', args=[record.pk]),
            'priority_details': getattr(record, 'priority_details', None),
            'impact': issue.impact_count,
            'required_orders': getattr(record, 'required_order_count', 0) if not orders else 0,
            'completed_orders': getattr(record, 'completed_order_count', 0) if not orders else 0,
            'departments': list(dict.fromkeys(
                order.department.name for order in issue.work_orders.all()
                if order.status != WorkOrder.Status.CANCELLED
            )) if not orders else [],
        })
    return list(lanes.values())
