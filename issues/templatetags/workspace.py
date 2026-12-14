"""Pure presentation helpers; workflow state and priority remain server-owned."""
import math

from django import template

register = template.Library()

PARENT_STAGES = [('pending_review', 'Reported'), ('open', 'Routed'), ('in_progress', 'Work underway'), ('awaiting_verification', 'Verify'), ('closed', 'Closed')]
ORDER_STAGES = [('pending_assignment', 'Pending assignment'), ('assigned', 'Assigned'), ('in_progress', 'In progress'), ('completed', 'Completed')]


@register.inclusion_tag('components/resolution_loop.html')
def resolution_loop(status, kind='issue', compact=False):
    stages = ORDER_STAGES if kind == 'order' else PARENT_STAGES
    keys = [key for key, label in stages]
    index = keys.index(status) if status in keys else -1
    if status == 'reopened' and kind != 'order':
        index = keys.index('in_progress')
    segments = []
    length = 100 / len(stages)
    for position, (key, label) in enumerate(stages):
        segments.append({'label': label, 'offset': -position * length, 'dash': length - 3, 'gap': 100 - length + 3, 'state': 'done' if position < index else 'current' if position == index else 'future'})
    cancelled = status == 'cancelled'
    reopened = status == 'reopened' and kind != 'order'
    label = 'Cancelled · historical' if cancelled else 'Rework branch' if reopened else dict(stages).get(status, 'Not available')
    description = (
        'Cancelled work order, retained as history and excluded from required completion.' if cancelled
        else 'Issue reopened for another work attempt after reporter rejection.' if reopened
        else f'{label} stage in the {"work-order" if kind == "order" else "parent issue"} lifecycle.'
    )
    return {
        'segments': segments, 'loop_label': label, 'compact': compact, 'status': status,
        'cancelled': cancelled, 'reopened': reopened, 'description': description,
    }


@register.inclusion_tag('components/collaboration_loop.html')
def collaboration_loop(completed, required, compact=False):
    required = max(int(required or 0), 0)
    completed = min(max(int(completed or 0), 0), required)
    return {
        'complete': completed, 'required': required,
        'fraction': completed / required * 100 if required else 0,
        'compact': compact,
        'description': (
            f'{completed} of {required} required departmental work orders complete.'
            if required else 'Not routed. No required departmental work orders.'
        ),
    }


@register.inclusion_tag('components/resolution_explorer.html')
def resolution_explorer(issue, work_orders, completed, required, role, pending_request_count=0, is_owner=False, has_pending_request=False):
    """Render the authorized department graph and its equivalent task list."""
    orders = list(work_orders)
    nodes = []
    if len(orders) <= 8:
        center_x, center_y = 380, 250
        radius = 176 if len(orders) <= 5 else 194
        for index, order in enumerate(orders):
            angle = -math.pi / 2 + (2 * math.pi * index / max(len(orders), 1))
            nodes.append({
                'order': order,
                'x': round(center_x + math.cos(angle) * radius, 1),
                'y': round(center_y + math.sin(angle) * radius, 1),
            })
    return {
        'issue': issue, 'orders': orders, 'nodes': nodes, 'completed': completed,
        'required': required, 'role': role, 'pending_request_count': pending_request_count,
        'is_owner': is_owner, 'has_pending_request': has_pending_request,
        'show_graph': bool(orders) and len(orders) <= 8,
        'fraction': completed / required * 100 if required else 0,
        'visible_count': len(orders),
    }


@register.inclusion_tag('components/priority_breakdown.html')
def priority_breakdown(details):
    components = []
    offset = 0
    for key, label, class_name in (
        ('severity_points', 'Severity', 'severity'),
        ('impact_points', 'Community impact', 'impact'),
        ('waiting_points', 'Time waiting', 'waiting'),
    ):
        value = max(int((details or {}).get(key, 0) or 0), 0)
        components.append({
            'label': label, 'value': value, 'class_name': class_name,
            'offset': -offset, 'gap': 100 - value,
        })
        offset += value
    return {'details': details or {}, 'components': components}


@register.filter
def event_label(value):
    return str(value).replace('_', ' ').capitalize()
