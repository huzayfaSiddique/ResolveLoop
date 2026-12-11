"""Read-only policy for classification, priority, monitoring and dashboard metrics."""
import math
import re
from datetime import timedelta
from difflib import SequenceMatcher

from django.conf import settings
from django.db.models import Count, F, Q
from django.utils import timezone

from accounts.permissions import MANAGER, role_of
from .access import accessible_orders
from .ai_utils import MODEL_ID
from .models import Department, Issue, IssueUpdate, WorkOrder

TOP_SCORE_THRESHOLD = 0.85
RUNNER_UP_THRESHOLD = 0.65
MINIMUM_SCORE_GAP = 0.20
CRITICAL_SAFETY_THRESHOLD = 0.50
DUPLICATE_SIMILARITY_THRESHOLD = 0.70
MAX_DUPLICATE_SUGGESTIONS = 3

SEVERITY_POINTS = {
    Issue.Severity.LOW: 10,
    Issue.Severity.MEDIUM: 25,
    Issue.Severity.HIGH: 40,
    Issue.Severity.CRITICAL: 50,
}
MAX_IMPACT_POINTS = 30
MAX_WAITING_POINTS = 20
WAITING_POINTS_PER_DAY = 4
EXCEPTION_GROUPS = (
    ('admin_review_delayed', 'Admin review delayed'),
    ('unacknowledged_orders', 'Work not acknowledged'),
    ('assignment_delayed', 'Assignment delayed'),
    ('start_delayed', 'Work not started'),
    ('overdue_work', 'Overdue work orders'),
    ('pending_transfer', 'Pending transfer requests'),
    ('pending_collaboration', 'Pending collaboration requests'),
    ('capacity_concern', 'Pending capacity requests'),
    ('reopened', 'Reopened issues awaiting review'),
    ('verification_wait', 'Awaiting reporter verification'),
    ('critical_safety', 'Critical safety review'),
)
ACTIVE_ISSUE_STATUSES = (
    Issue.Status.PENDING_REVIEW,
    Issue.Status.OPEN,
    Issue.Status.IN_PROGRESS,
    Issue.Status.AWAITING_VERIFICATION,
    Issue.Status.REOPENED,
)
ACTIVE_WORK_ORDER_STATUSES = (
    WorkOrder.Status.PENDING_ASSIGNMENT,
    WorkOrder.Status.ASSIGNED,
    WorkOrder.Status.IN_PROGRESS,
)
OPEN_WORK_ORDER_STATUSES = ACTIVE_WORK_ORDER_STATUSES

REASON_MESSAGES = {
    'automatic_routing_disabled': 'Automatic routing is disabled; review the suggestions and route manually.',
    'critical_safety_review': 'Critical reports require immediate human review.',
    'private_report_review': 'Private reports are not sent to the external classifier; review and route manually.',
    'classifier_failed': 'The classifier could not provide a valid result; route this report manually.',
    'unclear_candidate': 'No department is a clear match; route this report manually.',
    'score_below_threshold': 'The top model score is below the direct-routing threshold.',
    'possible_multiple_departments': 'More than one candidate scored strongly; decide the required work orders manually.',
    'ambiguous_scores': 'The leading scores are too close for direct routing.',
    'department_unavailable': 'The leading department is inactive or has no active manager.',
    'clear_department_match': 'One eligible department passed the conservative routing thresholds.',
    'issue_no_longer_pending': 'Another authorized action changed this report while classification was running.',
}


def _manual(reason):
    return {
        'action': 'manual_review',
        'reason': reason,
        'message': REASON_MESSAGES[reason],
        'department_id': None,
    }


def validate_classifier_scores(result):
    if not isinstance(result, dict) or result.get('model') != MODEL_ID:
        return None
    if result.get('error'):
        return None
    scores = result.get('scores')
    if not isinstance(scores, list) or len(scores) < 2:
        return None
    seen_labels = set()
    seen_department_ids = set()
    saw_unclear = False
    checked = []
    for item in scores:
        if not isinstance(item, dict):
            return None
        label = item.get('label')
        department_id = item.get('department_id')
        score = item.get('score')
        if not isinstance(label, str) or not label.strip() or label in seen_labels:
            return None
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return None
        try:
            score = float(score)
        except (OverflowError, ValueError):
            return None
        if not math.isfinite(score) or not 0 <= score <= 1:
            return None
        if department_id is None:
            if saw_unclear or 'none/unclear' not in label.casefold():
                return None
            saw_unclear = True
        elif isinstance(department_id, bool) or not isinstance(department_id, int) or department_id in seen_department_ids:
            return None
        else:
            seen_department_ids.add(department_id)
        seen_labels.add(label)
        checked.append({**item, 'score': score})
    if not saw_unclear:
        return None
    return sorted(checked, key=lambda item: (-item['score'], item['label']))


def decide_routing(result, issue, eligible_department_ids, *, enabled):
    """Apply fixed thresholds to validated independent scores; never mutate data."""
    severity = getattr(issue, 'severity', issue)
    if severity == Issue.Severity.CRITICAL:
        return _manual('critical_safety_review')
    if not getattr(issue, 'is_visible', True):
        return _manual('private_report_review')
    scores = validate_classifier_scores(result)
    if scores is None:
        return _manual('classifier_failed')
    if not enabled:
        return _manual('automatic_routing_disabled')
    safety_score = result.get('critical_safety_score')
    if isinstance(safety_score, bool) or not isinstance(safety_score, (int, float)):
        return _manual('classifier_failed')
    try:
        safety_score = float(safety_score)
    except (OverflowError, ValueError):
        return _manual('classifier_failed')
    if not math.isfinite(safety_score) or not 0 <= safety_score <= 1:
        return _manual('classifier_failed')
    if safety_score >= CRITICAL_SAFETY_THRESHOLD:
        return _manual('critical_safety_review')

    departments = [item for item in scores if item['department_id'] is not None]
    unclear = next(item for item in scores if item['department_id'] is None)
    if not departments:
        return _manual('unclear_candidate')
    ranked_departments = sorted(departments, key=lambda item: (-item['score'], item['label']))
    top = ranked_departments[0]
    runner_up_score = ranked_departments[1]['score'] if len(ranked_departments) > 1 else 0
    if unclear['score'] >= top['score']:
        return _manual('unclear_candidate')
    if top['score'] < TOP_SCORE_THRESHOLD:
        return _manual('score_below_threshold')
    if sum(item['score'] >= RUNNER_UP_THRESHOLD for item in departments) >= 2:
        return _manual('possible_multiple_departments')
    if top['score'] - runner_up_score < MINIMUM_SCORE_GAP:
        return _manual('ambiguous_scores')

    eligible_ids = set(eligible_department_ids)
    if top['department_id'] not in eligible_ids:
        return _manual('department_unavailable')
    return {
        'action': 'auto_route',
        'reason': 'clear_department_match',
        'message': REASON_MESSAGES['clear_department_match'],
        'department_id': top['department_id'],
    }


def _normalize_text(value):
    """Casefold text, replace punctuation and collapse whitespace for suggestions."""
    if not isinstance(value, str):
        return ''
    words = re.sub(r'[^\w\s]', ' ', value.casefold())
    return ' '.join(words.split())


def _normalize_identifier(value):
    """Normalize identifier case and spacing while preserving meaningful punctuation."""
    if not isinstance(value, str):
        return ''
    return ' '.join(value.casefold().split())


def find_duplicates(user, title, description, location, asset_identifier=''):
    """Return up to three visible, active, same-location text suggestions.

    This is a review aid only. It never merges reports or includes private issues.
    A missing asset identifier is allowed as a tentative match; differing supplied
    identifiers exclude a candidate.
    """
    if not getattr(user, 'is_authenticated', False):
        return []
    normalized_location = _normalize_text(location)
    submitted_text = _normalize_text(f'{title} {description}')
    if not normalized_location or not submitted_text:
        return []

    active_statuses = (
        Issue.Status.PENDING_REVIEW,
        Issue.Status.OPEN,
        Issue.Status.IN_PROGRESS,
        Issue.Status.REOPENED,
    )
    candidates = Issue.objects.filter(
        is_visible=True,
        status__in=active_statuses,
    ).annotate(
        non_owner_voter_count=Count(
            'affected_users',
            filter=~Q(affected_users__pk=F('created_by_id')),
            distinct=True,
        )
    ).select_related('category').order_by('pk')

    normalized_asset = _normalize_identifier(asset_identifier)
    matches = []
    for issue in candidates:
        if _normalize_text(issue.location) != normalized_location:
            continue
        existing_asset = _normalize_identifier(issue.asset_identifier)
        if normalized_asset and existing_asset and normalized_asset != existing_asset:
            continue
        existing_text = _normalize_text(f'{issue.title} {issue.description}')
        similarity = SequenceMatcher(None, submitted_text, existing_text).ratio()
        if similarity < DUPLICATE_SIMILARITY_THRESHOLD:
            continue
        matches.append({
            'issue': issue,
            'similarity': similarity,
            'is_owner': issue.created_by_id == user.pk,
            'asset_match': bool(normalized_asset and existing_asset),
        })

    matches.sort(key=lambda item: (-item['similarity'], item['issue'].pk))
    return matches[:MAX_DUPLICATE_SUGGESTIONS]


def calculate_priority(severity, affected_count, created_at, now):
    """Calculate an explainable priority score without querying or mutating data."""
    if not isinstance(severity, str) or severity not in SEVERITY_POINTS:
        raise ValueError('Choose a valid issue severity.')
    if isinstance(affected_count, bool) or not isinstance(affected_count, int):
        raise ValueError('Affected count must be a whole number.')
    if not hasattr(created_at, 'tzinfo') or not hasattr(now, 'tzinfo'):
        raise ValueError('Priority timestamps must be timezone-aware datetimes.')
    if not timezone.is_aware(created_at) or not timezone.is_aware(now):
        raise ValueError('Priority timestamps must be timezone-aware datetimes.')

    severity_points = SEVERITY_POINTS[severity]
    impact_points = min(max(affected_count, 1), MAX_IMPACT_POINTS)
    elapsed_days = max((now - created_at).days, 0)
    waiting_points = min(elapsed_days * WAITING_POINTS_PER_DAY, MAX_WAITING_POINTS)
    score = severity_points + impact_points + waiting_points
    if severity == Issue.Severity.CRITICAL:
        priority = 'Critical'
    elif score <= 34:
        priority = 'Low'
    elif score <= 59:
        priority = 'Medium'
    elif score <= 79:
        priority = 'High'
    else:
        priority = 'Critical'
    return {
        'score': score,
        'priority': priority,
        'severity_points': severity_points,
        'impact_points': impact_points,
        'waiting_points': waiting_points,
        'severity_override': severity == Issue.Severity.CRITICAL,
    }


def has_urgent_safety_flag(issue):
    """Keep an unreviewed model safety flag urgent until Super Admin review."""
    if issue.severity == Issue.Severity.CRITICAL:
        return True
    if getattr(issue, 'severity_confirmed', False):
        return False
    result = getattr(issue, 'classifier_result', {})
    if not isinstance(result, dict):
        return False
    decision = result.get('decision', {})
    score = result.get('critical_safety_score')
    if not isinstance(decision, dict) or decision.get('reason') != 'critical_safety_review':
        return False
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return False
    try:
        score = float(score)
    except (OverflowError, ValueError):
        return False
    return math.isfinite(score) and score >= CRITICAL_SAFETY_THRESHOLD


def _monitoring_link(issue, work_order, request_update, role):
    if request_update is not None:
        if role == 'Super Admin':
            return 'issues:request_review', request_update.pk
        return 'issues:workorder_detail', request_update.work_order_id
    if work_order is not None:
        return 'issues:workorder_detail', work_order.pk
    if role == 'Super Admin' and issue.status == Issue.Status.PENDING_REVIEW:
        return 'issues:issue_route', issue.pk
    return 'issues:issue_detail', issue.pk


def _monitoring_record(
    group, issue, now, role, *, work_order=None, request_update=None, when=None, reason='',
):
    """Return display-ready exception metadata without changing its source row."""
    when = when or now
    target = work_order or request_update or issue
    url_name, url_id = _monitoring_link(issue, work_order, request_update, role)
    elapsed = max(now - when, timedelta(0))
    return {
        'group': group,
        'kind': 'request' if request_update else 'work_order' if work_order else 'issue',
        'target': target,
        'issue': issue,
        'work_order': work_order,
        'request': request_update,
        'reference': work_order.reference if work_order else issue.reference,
        'status': work_order.get_status_display() if work_order else issue.get_status_display(),
        'department': work_order.department.name if work_order else '',
        'when': when,
        'elapsed_hours': elapsed.total_seconds() / 3600,
        'reason': reason,
        'urgent': has_urgent_safety_flag(issue),
        'url_name': url_name,
        'url_id': url_id,
    }


def get_exceptions(user, now):
    """Build role-scoped, read-only exception queues as of one aware timestamp."""
    if not timezone.is_aware(now):
        raise ValueError('Exception monitoring requires a timezone-aware timestamp.')
    role = role_of(user)
    groups = {key: [] for key, _label in EXCEPTION_GROUPS}
    if role not in {'Super Admin', MANAGER}:
        return groups

    admin_view = role == 'Super Admin'
    if admin_view:
        orders = WorkOrder.objects.filter(
            issue__status__in=ACTIVE_ISSUE_STATUSES,
        ).select_related('issue', 'department').order_by('pk')
        issues = Issue.objects.filter(status__in=ACTIVE_ISSUE_STATUSES).order_by('pk')
        requests = IssueUpdate.objects.filter(
            request_state=IssueUpdate.RequestState.PENDING,
        ).select_related('issue', 'work_order', 'work_order__department').order_by('pk')
    else:
        department_id = user.userprofile.department_id
        orders = accessible_orders(user).filter(
            issue__status__in=ACTIVE_ISSUE_STATUSES,
        ).select_related('issue', 'department').order_by('pk')
        order_by_issue = {}
        for order in orders:
            order_by_issue.setdefault(order.issue_id, order)
        issue_ids = orders.values_list('issue_id', flat=True).distinct()
        issues = Issue.objects.filter(
            pk__in=issue_ids,
            status__in=ACTIVE_ISSUE_STATUSES,
        ).order_by('pk')
        requests = IssueUpdate.objects.filter(
            request_state=IssueUpdate.RequestState.PENDING,
            work_order__department_id=department_id,
        ).exclude(
            work_order__status=WorkOrder.Status.CANCELLED,
        ).select_related('issue', 'work_order', 'work_order__department').order_by('pk')

    thresholds = {
        'admin_review_delayed': getattr(settings, 'RESOLVELOOP_ADMIN_REVIEW_DELAY_HOURS', 2),
        'unacknowledged_orders': getattr(settings, 'RESOLVELOOP_UNACKNOWLEDGED_DELAY_HOURS', 2),
        'assignment_delayed': getattr(settings, 'RESOLVELOOP_ASSIGNMENT_DELAY_HOURS', 4),
        'start_delayed': getattr(settings, 'RESOLVELOOP_START_DELAY_HOURS', 4),
        'verification_wait': getattr(settings, 'RESOLVELOOP_VERIFICATION_WAIT_HOURS', 48),
    }

    if admin_view:
        cutoff = now - timedelta(hours=thresholds['admin_review_delayed'])
        delayed_issues = issues.filter(
            status=Issue.Status.PENDING_REVIEW,
            created_at__lt=cutoff,
        ).select_related('created_by', 'category')
        for issue in delayed_issues:
            groups['admin_review_delayed'].append(_monitoring_record(
                'admin_review_delayed', issue, now, role, when=issue.created_at,
                reason='Waiting for Super Admin review.',
            ))

    cutoff = now - timedelta(hours=thresholds['unacknowledged_orders'])
    for order in orders.filter(
        status=WorkOrder.Status.PENDING_ASSIGNMENT,
        acknowledged_at__isnull=True,
        routed_at__lt=cutoff,
    ):
        groups['unacknowledged_orders'].append(_monitoring_record(
            'unacknowledged_orders', order.issue, now, role, work_order=order,
            when=order.routed_at, reason='No manager acknowledgement has been recorded.',
        ))

    cutoff = now - timedelta(hours=thresholds['assignment_delayed'])
    for order in orders.filter(
        status=WorkOrder.Status.PENDING_ASSIGNMENT,
        acknowledged_at__isnull=False,
        acknowledged_at__lt=cutoff,
    ):
        groups['assignment_delayed'].append(_monitoring_record(
            'assignment_delayed', order.issue, now, role, work_order=order,
            when=order.acknowledged_at, reason='Acknowledged work has not been assigned.',
        ))

    cutoff = now - timedelta(hours=thresholds['start_delayed'])
    for order in orders.filter(
        status=WorkOrder.Status.ASSIGNED,
        started_at__isnull=True,
        assigned_at__isnull=False,
        assigned_at__lt=cutoff,
    ):
        groups['start_delayed'].append(_monitoring_record(
            'start_delayed', order.issue, now, role, work_order=order,
            when=order.assigned_at, reason='The assigned worker has not started the task.',
        ))

    for order in orders.filter(
        status__in=ACTIVE_WORK_ORDER_STATUSES,
        deadline__isnull=False,
        deadline__lt=now,
    ):
        groups['overdue_work'].append(_monitoring_record(
            'overdue_work', order.issue, now, role, work_order=order,
            when=order.deadline, reason='The active work order is past its deadline.',
        ))

    request_groups = {
        IssueUpdate.RequestType.TRANSFER: 'pending_transfer',
        IssueUpdate.RequestType.COLLABORATION: 'pending_collaboration',
        IssueUpdate.RequestType.CAPACITY: 'capacity_concern',
    }
    for update in requests:
        group = request_groups.get(update.request_type)
        if group:
            groups[group].append(_monitoring_record(
                group, update.issue, now, role, work_order=update.work_order,
                request_update=update, when=update.created_at,
                reason=f'{update.get_request_type_display()} request needs a recorded decision.',
            ))

    for issue in issues.filter(status=Issue.Status.REOPENED).select_related('created_by', 'category'):
        order = order_by_issue.get(issue.pk) if not admin_view else None
        groups['reopened'].append(_monitoring_record(
            'reopened', issue, now, role, work_order=order, when=issue.updated_at,
            reason='Reopened work requires an explicit review and rework plan.',
        ))

    cutoff = now - timedelta(hours=thresholds['verification_wait'])
    waiting_issues = issues.filter(
        status=Issue.Status.AWAITING_VERIFICATION,
        awaiting_verification_at__isnull=False,
        awaiting_verification_at__lt=cutoff,
    ).select_related('created_by', 'category')
    for issue in waiting_issues:
        order = order_by_issue.get(issue.pk) if not admin_view else None
        groups['verification_wait'].append(_monitoring_record(
            'verification_wait', issue, now, role, work_order=order,
            when=issue.awaiting_verification_at,
            reason='This is a reminder only; reporter verification is never automatic.',
        ))

    for issue in issues.select_related('created_by', 'category'):
        if has_urgent_safety_flag(issue):
            order = order_by_issue.get(issue.pk) if not admin_view else None
            groups['critical_safety'].append(_monitoring_record(
                'critical_safety', issue, now, role, work_order=order,
                when=issue.created_at,
                reason='Follow the organization emergency procedure; ResolveLoop is not an emergency service.',
            ))

    for entries in groups.values():
        entries.sort(key=lambda entry: (
            not entry['urgent'], entry['when'], entry['target'].pk,
        ))
    return groups


def _duration_summary(rows, start_field, end_field):
    """Average valid nonnegative durations; omit missing or impossible pairs."""
    durations = []
    for row in rows:
        start = getattr(row, start_field)
        end = getattr(row, end_field)
        if start is None or end is None or not timezone.is_aware(start) or not timezone.is_aware(end):
            continue
        duration = (end - start).total_seconds()
        if duration >= 0:
            durations.append(duration / 3600)
    average = round(sum(durations) / len(durations), 1) if durations else None
    return {'average_hours': average, 'sample_count': len(durations)}


def get_dashboard_counts(user, now, *, exceptions=None):
    """Return safe, role-scoped dashboard metrics without writing calculated values."""
    if not timezone.is_aware(now):
        raise ValueError('Dashboard metrics require a timezone-aware timestamp.')
    role = role_of(user)
    if role == 'Super Admin':
        total_issues = Issue.objects.count()
        closed_issues = Issue.objects.filter(status=Issue.Status.CLOSED).count()
        active_statuses = (
            Issue.Status.PENDING_REVIEW,
            Issue.Status.OPEN,
            Issue.Status.IN_PROGRESS,
            Issue.Status.REOPENED,
        )
        exceptions = exceptions or get_exceptions(user, now)
        departments = Department.objects.annotate(
            non_cancelled_work_order_count=Count(
                'work_orders', filter=~Q(work_orders__status=WorkOrder.Status.CANCELLED),
            ),
            cancelled_work_order_count=Count(
                'work_orders', filter=Q(work_orders__status=WorkOrder.Status.CANCELLED),
            ),
            issue_involvement_count=Count(
                'work_orders__issue',
                filter=~Q(work_orders__status=WorkOrder.Status.CANCELLED),
                distinct=True,
            ),
        ).order_by('name', 'pk')
        return {
            'role': role,
            'as_of': now,
            'total_issues': total_issues,
            'active_unresolved_issues': Issue.objects.filter(status__in=active_statuses).count(),
            'awaiting_verification_issues': Issue.objects.filter(status=Issue.Status.AWAITING_VERIFICATION).count(),
            'closed_issues': closed_issues,
            'closure_rate': round(closed_issues / total_issues * 100, 1) if total_issues else 0,
            'has_issue_data': bool(total_issues),
            'open_work_orders': WorkOrder.objects.filter(status__in=OPEN_WORK_ORDER_STATUSES).count(),
            'overdue_work_orders': len(exceptions['overdue_work']),
            'pending_requests': sum(
                len(exceptions[group])
                for group in ('pending_transfer', 'pending_collaboration', 'capacity_concern')
            ),
            'work_duration': _duration_summary(
                WorkOrder.objects.filter(status=WorkOrder.Status.COMPLETED).only('started_at', 'completed_at'),
                'started_at', 'completed_at',
            ),
            'assignment_delay': _duration_summary(
                WorkOrder.objects.filter(assigned_at__isnull=False).only('routed_at', 'assigned_at'),
                'routed_at', 'assigned_at',
            ),
            'resolution_time': _duration_summary(
                Issue.objects.filter(status=Issue.Status.CLOSED).only('created_at', 'closed_at'),
                'created_at', 'closed_at',
            ),
            'departments': departments,
        }
    if role == MANAGER:
        department_id = user.userprofile.department_id
        department_orders = WorkOrder.objects.filter(department_id=department_id)
        active_orders = department_orders.exclude(status=WorkOrder.Status.CANCELLED)
        exceptions = exceptions or get_exceptions(user, now)
        pending_requests = sum(
            len(exceptions[group])
            for group in ('pending_transfer', 'pending_collaboration', 'capacity_concern')
        )
        worker_workloads = active_orders.filter(
            status__in=(WorkOrder.Status.ASSIGNED, WorkOrder.Status.IN_PROGRESS),
            assigned_to__isnull=False,
            issue__status__in=(Issue.Status.OPEN, Issue.Status.IN_PROGRESS, Issue.Status.REOPENED),
        ).values(
            'assigned_to_id', 'assigned_to__username',
        ).annotate(active_order_count=Count('pk')).order_by('assigned_to__username')
        return {
            'role': role,
            'as_of': now,
            'department': user.userprofile.department,
            'department_work_order_count': active_orders.count(),
            'cancelled_work_orders': department_orders.filter(status=WorkOrder.Status.CANCELLED).count(),
            'department_issue_involvement': active_orders.values('issue_id').distinct().count(),
            'open_work_orders': active_orders.filter(status__in=OPEN_WORK_ORDER_STATUSES).count(),
            'overdue_work_orders': len(exceptions['overdue_work']),
            'pending_requests': pending_requests,
            'work_duration': _duration_summary(
                active_orders.filter(status=WorkOrder.Status.COMPLETED).only('started_at', 'completed_at'),
                'started_at', 'completed_at',
            ),
            'assignment_delay': _duration_summary(
                active_orders.filter(assigned_at__isnull=False).only('routed_at', 'assigned_at'),
                'routed_at', 'assigned_at',
            ),
            'worker_workloads': worker_workloads,
        }
    return {'role': role, 'as_of': now}
