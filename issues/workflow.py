import math

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.permissions import MANAGER, REPORTER, WORKER, role_of
from .ai_utils import SAFE_ERROR_CODES
from .intelligence import REASON_MESSAGES, decide_routing, validate_classifier_scores
from .models import Department, Issue, IssueUpdate, WorkOrder

MAX_INITIAL_WORK_ORDERS = 10


def log_event(
    issue,
    actor,
    action,
    work_order=None,
    comment='',
    *,
    previous_status=None,
    new_status=None,
    evidence=None,
):
    """Append one audit event for a completed workflow action."""
    return IssueUpdate.objects.create(
        issue=issue,
        work_order=work_order,
        actor=actor,
        action=action,
        comment=comment,
        previous_status=issue.status if previous_status is None else previous_status,
        new_status=issue.status if new_status is None else new_status,
        evidence=evidence,
    )


def _role_required(actor, expected_role):
    if role_of(actor) != expected_role:
        raise PermissionDenied('You are not allowed to perform this workflow action.')


def _locked_issue(issue):
    issue_id = issue.pk if isinstance(issue, Issue) else issue
    try:
        return Issue.objects.select_for_update().get(pk=issue_id)
    except Issue.DoesNotExist as error:
        raise ValidationError('This issue no longer exists.') from error


def _locked_order(order):
    order_id = order.pk if isinstance(order, WorkOrder) else order
    try:
        return WorkOrder.objects.select_for_update().select_related('issue', 'department').get(pk=order_id)
    except WorkOrder.DoesNotExist as error:
        raise ValidationError('This work order no longer exists.') from error


def _copy_fields(source, destination, field_names):
    """Keep a caller's model instance in sync with the transaction's fresh row."""
    if isinstance(destination, Issue):
        for field_name in field_names:
            setattr(source, field_name, getattr(destination, field_name))


def _ensure_issue_open(issue):
    if issue.status == Issue.Status.CLOSED:
        raise ValidationError('Closed issues cannot be changed.')
    if issue.status in {
        Issue.Status.PENDING_REVIEW,
        Issue.Status.AWAITING_VERIFICATION,
        Issue.Status.REOPENED,
    }:
        raise ValidationError('This issue is not accepting work in its current state.')


def _manager_owns_order(actor, order):
    _role_required(actor, MANAGER)
    if actor.userprofile.department_id != order.department_id:
        raise PermissionDenied('This work order belongs to another department.')


def _worker_owns_order(actor, order):
    _role_required(actor, WORKER)
    if order.issue.created_by_id == actor.pk:
        raise PermissionDenied('A reporter cannot perform work on their own issue.')
    if order.assigned_to_id != actor.pk:
        raise PermissionDenied('This work order is not assigned to you.')


def _active_manager_exists(department):
    profiles = department.profiles.filter(
        user__is_active=True,
        user__groups__name=MANAGER,
    ).select_related('user', 'department').distinct()
    for profile in profiles:
        profile.user.userprofile = profile
        if role_of(profile.user) == MANAGER:
            return True
    return False


def _eligible_ai_departments():
    return [
        department
        for department in Department.objects.filter(is_active=True).order_by('pk')
        if _active_manager_exists(department)
    ]


def _record_ai_manual_review(issue, classifier_result, decision):
    issue.classifier_result = classifier_result
    issue.routing_method = Issue.RoutingMethod.MANUAL_REVIEW
    issue.save(update_fields=['classifier_result', 'routing_method', 'updated_at'])
    log_event(
        issue,
        None,
        'ai_manual_review',
        comment=decision['message'],
        previous_status=issue.status,
        new_status=issue.status,
    )


@transaction.atomic
def apply_ai_routing(issue, classifier_result, *, automatic_enabled=False):
    """Persist one validated classification and optionally apply one direct route."""
    current_issue = _locked_issue(issue)
    if (
        current_issue.status != Issue.Status.PENDING_REVIEW
        or current_issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED).exists()
    ):
        return {
            'action': 'manual_review',
            'reason': 'issue_no_longer_pending',
            'message': REASON_MESSAGES['issue_no_longer_pending'],
            'department_id': None,
        }

    eligible_departments = _eligible_ai_departments()
    decision = decide_routing(
        classifier_result,
        current_issue,
        {department.pk for department in eligible_departments},
        enabled=automatic_enabled,
    )
    validated_scores = validate_classifier_scores(classifier_result)
    safe_result = {
        'model': classifier_result.get('model') if isinstance(classifier_result, dict) else '',
        'scores': validated_scores or [],
    }
    safety_score = classifier_result.get('critical_safety_score') if isinstance(classifier_result, dict) else None
    if isinstance(safety_score, (int, float)) and not isinstance(safety_score, bool):
        try:
            safety_score = float(safety_score)
        except (OverflowError, ValueError):
            safety_score = None
        if safety_score is not None and math.isfinite(safety_score) and 0 <= safety_score <= 1:
            safe_result['critical_safety_score'] = safety_score
    error_code = classifier_result.get('error') if isinstance(classifier_result, dict) else None
    if error_code:
        safe_result['error'] = (
            error_code if isinstance(error_code, str) and error_code in SAFE_ERROR_CODES
            else 'classifier_failed'
        )
    elif validated_scores is None:
        safe_result['error'] = 'invalid_model_response'
    safe_result['decision'] = decision

    if decision['action'] != 'auto_route':
        _record_ai_manual_review(current_issue, safe_result, decision)
        if isinstance(issue, Issue):
            _copy_fields(issue, current_issue, ['classifier_result', 'routing_method', 'updated_at'])
        return decision

    try:
        department = Department.objects.select_for_update().get(
            pk=decision['department_id'], is_active=True,
        )
    except Department.DoesNotExist:
        decision = {
            'action': 'manual_review',
            'reason': 'department_unavailable',
            'message': REASON_MESSAGES['department_unavailable'],
            'department_id': None,
        }
        safe_result['decision'] = decision
        _record_ai_manual_review(current_issue, safe_result, decision)
        return decision
    if not _active_manager_exists(department):
        decision = {
            'action': 'manual_review',
            'reason': 'department_unavailable',
            'message': REASON_MESSAGES['department_unavailable'],
            'department_id': None,
        }
        safe_result['decision'] = decision
        _record_ai_manual_review(current_issue, safe_result, decision)
        return decision

    previous_status = current_issue.status
    order = WorkOrder.objects.create(
        issue=current_issue,
        department=department,
        task_description=f'Review and resolve the reported issue: {current_issue.title}',
        status=WorkOrder.Status.PENDING_ASSIGNMENT,
        routed_at=timezone.now(),
    )
    current_issue.status = Issue.Status.OPEN
    current_issue.routing_method = Issue.RoutingMethod.AI_DIRECT
    current_issue.classifier_result = safe_result
    current_issue.save(update_fields=[
        'status', 'routing_method', 'classifier_result', 'updated_at',
    ])
    log_event(
        current_issue,
        None,
        'ai_direct',
        work_order=order,
        comment=decision['message'],
        previous_status=previous_status,
        new_status=current_issue.status,
    )
    if isinstance(issue, Issue):
        _copy_fields(issue, current_issue, ['status', 'routing_method', 'classifier_result', 'updated_at'])
    return decision


@transaction.atomic
def review_initial_severity(actor, issue, severity, reason=''):
    """Confirm or correct a Reporter severity during Super Admin routing."""
    _role_required(actor, 'Super Admin')
    current_issue = _locked_issue(issue)
    if current_issue.status != Issue.Status.PENDING_REVIEW:
        raise ValidationError('Only a pending report can have its initial severity reviewed.')
    if severity not in Issue.Severity.values:
        raise ValidationError('Choose a valid severity.')

    reason = reason.strip() if isinstance(reason, str) else ''
    previous_severity = current_issue.severity
    severity_changed = severity != previous_severity
    if severity_changed and not reason:
        raise ValidationError('Explain why you are changing the reported severity.')

    current_issue.severity = severity
    current_issue.severity_confirmed = True
    current_issue.save(update_fields=['severity', 'severity_confirmed', 'updated_at'])
    if severity_changed:
        log_event(
            current_issue,
            actor,
            'severity_changed',
            comment=(
                f'Severity changed from {Issue.Severity(previous_severity).label} '
                f'to {Issue.Severity(severity).label}. Reason: {reason}'
            ),
            previous_status=current_issue.status,
            new_status=current_issue.status,
        )
    return current_issue


@transaction.atomic
def create_work_orders(actor, issue, specs, routing_method='manual'):
    """Create one initial manual route with a bounded set of required orders."""
    _role_required(actor, 'Super Admin')
    if routing_method != Issue.RoutingMethod.MANUAL:
        raise ValidationError('Initial routing must be manually reviewed.')

    current_issue = _locked_issue(issue)
    if current_issue.status != Issue.Status.PENDING_REVIEW:
        raise ValidationError('Only a pending report can be routed.')
    if current_issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED).exists():
        raise ValidationError('This report already has an active work order.')

    try:
        validated_specs = list(specs)
    except TypeError as error:
        raise ValidationError('Provide department and task-description pairs.') from error
    if not 1 <= len(validated_specs) <= MAX_INITIAL_WORK_ORDERS:
        raise ValidationError(f'Provide between one and {MAX_INITIAL_WORK_ORDERS} work orders.')

    checked_specs = []
    seen_specs = set()
    for spec in validated_specs:
        if not isinstance(spec, (tuple, list)) or len(spec) != 2:
            raise ValidationError('Each work order needs one department and one task description.')
        department, task_description = spec
        if not isinstance(department, Department) or not department.pk:
            raise ValidationError('Choose an active department.')
        try:
            department = Department.objects.select_for_update().get(pk=department.pk)
        except Department.DoesNotExist as error:
            raise ValidationError('Choose an active department.') from error
        task_description = task_description.strip() if isinstance(task_description, str) else ''
        if not department.is_active:
            raise ValidationError('Choose an active department.')
        if not task_description:
            raise ValidationError('A work order needs a task description.')
        if not _active_manager_exists(department):
            raise ValidationError(f'{department.name} has no active Department Manager.')
        duplicate_key = (department.pk, task_description)
        if duplicate_key in seen_specs:
            raise ValidationError('Remove duplicate department and task rows.')
        seen_specs.add(duplicate_key)
        checked_specs.append((department, task_description))

    previous_status = current_issue.status
    orders = []
    for department, task_description in checked_specs:
        order = WorkOrder.objects.create(
            issue=current_issue,
            department=department,
            task_description=task_description,
            status=WorkOrder.Status.PENDING_ASSIGNMENT,
            routed_at=timezone.now(),
        )
        orders.append(order)
    current_issue.status = Issue.Status.OPEN
    current_issue.routing_method = Issue.RoutingMethod.MANUAL
    current_issue.save(update_fields=['status', 'routing_method', 'updated_at'])
    for order in orders:
        log_event(
            current_issue,
            actor,
            'issue_routed',
            work_order=order,
            comment=f'Routed to {order.department.name}.',
            previous_status=previous_status,
            new_status=current_issue.status,
        )
    if isinstance(issue, Issue):
        _copy_fields(issue, current_issue, ['status', 'routing_method', 'updated_at'])
    return orders


def _active_managed_department(department):
    department_id = department.pk if isinstance(department, Department) else department
    if not department_id:
        raise ValidationError('Choose an active department.')
    try:
        current = Department.objects.select_for_update().get(pk=department_id)
    except Department.DoesNotExist as error:
        raise ValidationError('Choose an active department.') from error
    if not current.is_active:
        raise ValidationError('Choose an active department.')
    if not _active_manager_exists(current):
        raise ValidationError(f'{current.name} has no active Department Manager.')
    return current


def _valid_request_type(request_type):
    if request_type not in IssueUpdate.RequestType.values:
        raise ValidationError('Choose a valid department request type.')


@transaction.atomic
def request_department_change(actor, order, request_type, reason, target_department=None):
    """Record a manager's transfer, collaboration, or capacity request."""
    current_order = _locked_order(order)
    _manager_owns_order(actor, current_order)
    current_issue = _locked_issue(current_order.issue_id)
    if current_issue.status == Issue.Status.CLOSED:
        raise ValidationError('Closed issues cannot be changed.')
    if current_order.status == WorkOrder.Status.CANCELLED:
        raise ValidationError('A cancelled work order cannot be changed.')
    _valid_request_type(request_type)
    reason = reason.strip() if isinstance(reason, str) else ''
    if not reason:
        raise ValidationError('Explain why this department request is needed.')

    target = None
    if request_type == IssueUpdate.RequestType.CAPACITY:
        if target_department is not None:
            raise ValidationError('Capacity requests do not have a target department.')
    else:
        if target_department is None:
            raise ValidationError('Choose a target department.')
        target = _active_managed_department(target_department)
        if request_type == IssueUpdate.RequestType.TRANSFER and target.pk == current_order.department_id:
            raise ValidationError('A transfer must target a different department.')

    if current_issue.updates.filter(
        work_order=current_order,
        request_type=request_type,
        request_state=IssueUpdate.RequestState.PENDING,
    ).exists():
        raise ValidationError('A request of this type is already pending for this work order.')

    previous_status = current_issue.status
    event = log_event(
        current_issue,
        actor,
        'department_request',
        work_order=current_order,
        comment=reason,
        previous_status=previous_status,
        new_status=previous_status,
    )
    event.request_type = request_type
    event.request_state = IssueUpdate.RequestState.PENDING
    event.requested_department = target
    event.save(update_fields=['request_type', 'request_state', 'requested_department'])
    sync_issue_status(current_issue)
    return event


@transaction.atomic
def review_department_request(
    actor,
    request,
    approved,
    reason,
    target_department=None,
    task_description='',
):
    """Review a pending department request and preserve its original audit event."""
    _role_required(actor, 'Super Admin')
    request_id = request.pk if isinstance(request, IssueUpdate) else request
    try:
        current_request = IssueUpdate.objects.select_for_update().get(pk=request_id)
    except IssueUpdate.DoesNotExist as error:
        raise ValidationError('This department request no longer exists.') from error
    current_issue = _locked_issue(current_request.issue_id)
    if current_request.action != 'department_request' or not current_request.work_order_id:
        raise ValidationError('This audit event is not a department request.')
    current_order = _locked_order(current_request.work_order_id)
    if current_order.issue_id != current_issue.pk:
        raise ValidationError('The request source work order is invalid.')
    if current_request.request_state != IssueUpdate.RequestState.PENDING:
        raise ValidationError('Only a pending department request can be reviewed.')
    if current_issue.status == Issue.Status.CLOSED:
        raise ValidationError('Closed issues cannot be changed.')
    if type(approved) is not bool:
        raise ValidationError('Choose whether to approve or reject the request.')
    if current_order.status == WorkOrder.Status.CANCELLED and approved:
        raise ValidationError('A request for a cancelled work order cannot be approved.')
    reason = reason.strip() if isinstance(reason, str) else ''
    if not reason:
        raise ValidationError('Enter the review decision reason.')
    _valid_request_type(current_request.request_type)

    target = None
    new_description = task_description.strip() if isinstance(task_description, str) else ''
    if approved and current_request.request_type in {
        IssueUpdate.RequestType.TRANSFER,
        IssueUpdate.RequestType.COLLABORATION,
    }:
        target_id = target_department or current_request.requested_department_id
        target = _active_managed_department(target_id)
        if current_request.requested_department_id and target.pk != current_request.requested_department_id:
            raise ValidationError('Review the target department requested by the manager.')
        if current_request.request_type == IssueUpdate.RequestType.TRANSFER:
            if target.pk == current_order.department_id:
                raise ValidationError('A transfer must target a different department.')
            new_description = new_description or current_order.task_description
        else:
            if not new_description:
                raise ValidationError('Describe the collaboration work order.')
            if target.pk == current_order.department_id and new_description == current_order.task_description:
                raise ValidationError('Same-department collaboration needs a distinct work description.')
    elif target_department is not None:
        raise ValidationError('This decision does not accept a target department.')

    previous_status = current_issue.status
    current_request.request_state = (
        IssueUpdate.RequestState.APPROVED if approved else IssueUpdate.RequestState.REJECTED
    )
    current_request.save(update_fields=['request_state'])
    if approved and current_request.request_type == IssueUpdate.RequestType.TRANSFER:
        current_order.status = WorkOrder.Status.CANCELLED
        current_order.save(update_fields=['status'])
        replacement = WorkOrder.objects.create(
            issue=current_issue,
            department=target,
            task_description=new_description,
            status=WorkOrder.Status.PENDING_ASSIGNMENT,
            routed_at=timezone.now(),
        )
        log_event(current_issue, actor, 'department_transfer_approved', work_order=replacement, comment=reason)
    elif approved and current_request.request_type == IssueUpdate.RequestType.COLLABORATION:
        WorkOrder.objects.create(
            issue=current_issue,
            department=target,
            task_description=new_description,
            status=WorkOrder.Status.PENDING_ASSIGNMENT,
            routed_at=timezone.now(),
        )
    log_event(
        current_issue,
        actor,
        'department_request_reviewed',
        work_order=current_order,
        comment=reason,
        previous_status=previous_status,
        new_status=previous_status,
    )
    sync_issue_status(current_issue)
    if isinstance(request, IssueUpdate):
        request.request_state = current_request.request_state
    return current_request


@transaction.atomic
def acknowledge_order(actor, order, severity=None, reason=''):
    """Acknowledge a pending work order for the manager's department."""
    current_order = _locked_order(order)
    _manager_owns_order(actor, current_order)
    current_issue = _locked_issue(current_order.issue_id)
    _ensure_issue_open(current_issue)
    if current_order.status != WorkOrder.Status.PENDING_ASSIGNMENT:
        raise ValidationError('Only a pending work order can be acknowledged.')
    if current_order.acknowledged_at is not None:
        raise ValidationError('This work order has already been acknowledged.')

    reason = reason.strip() if isinstance(reason, str) else ''
    severity_changed = False
    if severity is not None and severity != current_issue.severity:
        if severity not in Issue.Severity.values:
            raise ValidationError('Choose a valid severity.')
        if not reason:
            raise ValidationError('Explain why the severity is being changed.')
        if current_issue.severity == Issue.Severity.CRITICAL and severity != Issue.Severity.CRITICAL:
            raise PermissionDenied('A reported critical severity must be reviewed by a Super Admin.')
        current_issue.severity = severity
        severity_changed = True
    if severity is not None and not current_issue.severity_confirmed:
        current_issue.severity_confirmed = True
        severity_changed = True
    if severity_changed:
        current_issue.save(update_fields=['severity', 'severity_confirmed', 'updated_at'])

    current_order.acknowledged_at = timezone.now()
    current_order.save(update_fields=['acknowledged_at'])
    log_event(
        current_issue,
        actor,
        'order_acknowledged',
        work_order=current_order,
        comment=reason,
    )
    return current_order


def _validate_worker_for_order(worker, order):
    if role_of(worker) != WORKER:
        raise ValidationError('Choose an active Worker account with a valid department profile.')
    profile = getattr(worker, 'userprofile', None)
    if not profile or profile.department_id != order.department_id:
        raise ValidationError('The worker must belong to this work order department.')
    if not profile.is_available:
        raise ValidationError('This worker is currently unavailable.')
    if worker.pk == order.issue.created_by_id:
        raise ValidationError('The reporter cannot be assigned to their own issue.')


def _validate_deadline(deadline):
    if deadline is None or not timezone.is_aware(deadline):
        raise ValidationError('Choose a timezone-aware deadline.')
    if deadline <= timezone.now():
        raise ValidationError('The deadline must be in the future.')


@transaction.atomic
def assign_worker(actor, order, worker, deadline, reason=''):
    """Assign or explicitly reassign a worker within the manager's department."""
    current_order = _locked_order(order)
    _manager_owns_order(actor, current_order)
    current_issue = _locked_issue(current_order.issue_id)
    _ensure_issue_open(current_issue)
    if current_order.acknowledged_at is None:
        raise ValidationError('A manager must acknowledge the work order before assignment.')
    if current_order.status not in {WorkOrder.Status.PENDING_ASSIGNMENT, WorkOrder.Status.ASSIGNED, WorkOrder.Status.IN_PROGRESS}:
        raise ValidationError('This work order cannot be assigned in its current state.')

    _validate_worker_for_order(worker, current_order)
    _validate_deadline(deadline)
    reason = reason.strip() if isinstance(reason, str) else ''
    changed_worker = current_order.assigned_to_id != worker.pk
    changed_deadline = current_order.deadline != deadline
    is_reassignment = current_order.assigned_to_id is not None
    if is_reassignment and (changed_worker or changed_deadline) and not reason:
        raise ValidationError('Explain the worker reassignment or deadline change.')
    if not changed_worker and not changed_deadline:
        raise ValidationError('This worker and deadline are already assigned.')

    was_started = current_order.started_at is not None or current_order.status == WorkOrder.Status.IN_PROGRESS
    previous_status = current_issue.status
    previous_worker = current_order.assigned_to
    if is_reassignment and changed_worker and was_started:
        old_remarks = current_order.resolution_remarks.strip()
        comment = reason
        if previous_worker:
            comment = f'Previous worker: {previous_worker.get_username()}. {comment}'.strip()
        if old_remarks:
            comment = f'{comment}\nPrevious attempt remarks: {old_remarks}'.strip()
        log_event(
            current_issue,
            actor,
            'work_reassigned',
            work_order=current_order,
            comment=comment,
            evidence=current_order.resolution_photo if current_order.resolution_photo else None,
        )
    current_order.assigned_to = worker
    current_order.deadline = deadline
    update_fields = ['assigned_to', 'deadline']
    if changed_worker:
        current_order.assigned_at = timezone.now()
        current_order.status = WorkOrder.Status.ASSIGNED
        update_fields.extend(['assigned_at', 'status'])
    if was_started and changed_worker:
        current_order.started_at = None
        current_order.completed_at = None
        current_order.resolution_remarks = ''
        current_order.resolution_photo = ''
        update_fields.extend(['started_at', 'completed_at', 'resolution_remarks', 'resolution_photo'])
    current_order.save(update_fields=update_fields)
    assignment_comment = reason
    if changed_worker and previous_worker:
        assignment_comment = f'Previous worker: {previous_worker.get_username()}. {reason}'.strip()
    log_event(
        current_issue,
        actor,
        'worker_assigned' if not is_reassignment else ('worker_reassigned' if changed_worker else 'deadline_changed'),
        work_order=current_order,
        comment=assignment_comment,
        previous_status=previous_status,
        new_status=current_issue.status,
    )
    sync_issue_status(current_issue)
    return current_order


@transaction.atomic
def start_order(actor, order):
    """Start an assigned order once, by its currently assigned worker."""
    current_order = _locked_order(order)
    _worker_owns_order(actor, current_order)
    current_issue = _locked_issue(current_order.issue_id)
    _ensure_issue_open(current_issue)
    if current_order.status != WorkOrder.Status.ASSIGNED or current_order.started_at is not None:
        raise ValidationError('Only an assigned, not-yet-started work order can be started.')

    previous_status = current_issue.status
    current_order.status = WorkOrder.Status.IN_PROGRESS
    current_order.started_at = timezone.now()
    current_order.save(update_fields=['status', 'started_at'])
    log_event(
        current_issue,
        actor,
        'work_started',
        work_order=current_order,
        previous_status=previous_status,
        new_status=previous_status,
    )
    sync_issue_status(current_issue)
    return current_order


@transaction.atomic
def complete_order(actor, order, remarks, photo=None):
    """Complete a started order with required remarks and retained evidence."""
    current_order = _locked_order(order)
    _worker_owns_order(actor, current_order)
    current_issue = _locked_issue(current_order.issue_id)
    _ensure_issue_open(current_issue)
    if current_order.status != WorkOrder.Status.IN_PROGRESS or current_order.started_at is None:
        raise ValidationError('Only a started work order can be completed.')
    remarks = remarks.strip() if isinstance(remarks, str) else ''
    if not remarks:
        raise ValidationError('Enter resolution remarks before completing the work.')

    previous_status = current_issue.status
    current_order.status = WorkOrder.Status.COMPLETED
    current_order.completed_at = timezone.now()
    current_order.resolution_remarks = remarks
    if photo is not None:
        current_order.resolution_photo = photo
    current_order.save(update_fields=[
        'status', 'completed_at', 'resolution_remarks', 'resolution_photo',
    ])
    log_event(
        current_issue,
        actor,
        'work_completed',
        work_order=current_order,
        comment=remarks,
        evidence=current_order.resolution_photo if current_order.resolution_photo else None,
        previous_status=previous_status,
        new_status=previous_status,
    )
    sync_issue_status(current_issue)
    return current_order


@transaction.atomic
def sync_issue_status(issue, *, rework=False):
    """Derive the issue status from required work orders without implicit reopening."""
    current_issue = _locked_issue(issue)
    if current_issue.status == Issue.Status.CLOSED:
        return current_issue.status
    if current_issue.status == Issue.Status.REOPENED and not rework:
        return current_issue.status

    required_orders = current_issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED)
    if not required_orders.exists():
        next_status = Issue.Status.PENDING_REVIEW
    else:
        has_pending_request = current_issue.updates.filter(
            request_state=IssueUpdate.RequestState.PENDING,
        ).exists()
        all_completed = not required_orders.exclude(status=WorkOrder.Status.COMPLETED).exists()
        has_started_or_completed = required_orders.filter(
            status__in=[WorkOrder.Status.IN_PROGRESS, WorkOrder.Status.COMPLETED],
        ).exists()
        if all_completed and not has_pending_request:
            next_status = Issue.Status.AWAITING_VERIFICATION
        elif has_started_or_completed:
            next_status = Issue.Status.IN_PROGRESS
        else:
            next_status = Issue.Status.OPEN

    previous_status = current_issue.status
    previous_verification_at = current_issue.awaiting_verification_at
    if next_status == Issue.Status.AWAITING_VERIFICATION:
        next_verification_at = previous_verification_at or timezone.now()
    else:
        next_verification_at = None
    current_issue.status = next_status
    current_issue.awaiting_verification_at = next_verification_at
    changed_fields = []
    if previous_status != next_status:
        changed_fields.append('status')
    if previous_verification_at != next_verification_at:
        changed_fields.append('awaiting_verification_at')
    if changed_fields:
        current_issue.save(update_fields=[*changed_fields, 'updated_at'])
    if previous_status != next_status:
        log_event(
            current_issue,
            None,
            'issue_status_changed',
            comment='Issue status synchronized with its required work orders.',
            previous_status=previous_status,
            new_status=next_status,
        )
    if isinstance(issue, Issue):
        _copy_fields(issue, current_issue, ['status', 'awaiting_verification_at', 'updated_at'])
    return current_issue.status


def _completion_is_current(issue):
    required_orders = issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED)
    if not required_orders.exists():
        return False
    if required_orders.exclude(status=WorkOrder.Status.COMPLETED).exists():
        return False
    if issue.updates.filter(request_state=IssueUpdate.RequestState.PENDING).exists():
        return False
    return True


@transaction.atomic
def verify_issue(actor, issue, accepted, reason=''):
    """Close or reopen an issue only through the original reporter's decision."""
    current_issue = _locked_issue(issue)
    if actor.pk != current_issue.created_by_id:
        raise PermissionDenied('Only the original reporter may verify this issue.')
    if not actor.is_authenticated or not actor.is_active or role_of(actor) not in {
        REPORTER, MANAGER, WORKER, 'Super Admin',
    }:
        raise PermissionDenied('An active account with a valid role is required to verify an issue.')
    if current_issue.status != Issue.Status.AWAITING_VERIFICATION or not _completion_is_current(current_issue):
        raise ValidationError('This issue is not ready for reporter verification.')
    if type(accepted) is not bool:
        raise ValidationError('Choose whether to accept or reject the resolution.')
    reason = reason.strip() if isinstance(reason, str) else ''
    if not accepted and not reason:
        raise ValidationError('Explain why the resolution is being rejected.')
    if current_issue.updates.filter(action='work_completed', actor=actor).exists():
        raise PermissionDenied('A person who completed work cannot verify the issue.')

    previous_status = current_issue.status
    if accepted:
        current_issue.status = Issue.Status.CLOSED
        current_issue.closed_at = timezone.now()
        action = 'issue_verified'
        comment = reason or 'Reporter accepted the resolution.'
    else:
        current_issue.status = Issue.Status.REOPENED
        current_issue.awaiting_verification_at = None
        current_issue.closed_at = None
        action = 'issue_reopened'
        comment = reason
    current_issue.save(update_fields=[
        'status', 'closed_at', 'awaiting_verification_at', 'updated_at',
    ])
    log_event(
        current_issue,
        actor,
        action,
        comment=comment,
        previous_status=previous_status,
        new_status=current_issue.status,
    )
    if isinstance(issue, Issue):
        _copy_fields(issue, current_issue, ['status', 'closed_at', 'awaiting_verification_at', 'updated_at'])
    return current_issue


@transaction.atomic
def plan_rework(actor, issue, orders, reason):
    """Plan explicit rework for selected orders on a reopened issue."""
    current_issue = _locked_issue(issue)
    role = role_of(actor)
    if role not in {'Super Admin', MANAGER}:
        raise PermissionDenied('Only a Super Admin or relevant department manager may plan rework.')
    if current_issue.status != Issue.Status.REOPENED:
        raise ValidationError('Rework can only be planned for a reopened issue.')
    if role == MANAGER and current_issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED).count() > 1:
        raise PermissionDenied('A Super Admin must coordinate rework across multiple required work orders.')
    reason = reason.strip() if isinstance(reason, str) else ''
    if not reason:
        raise ValidationError('Explain why the issue needs rework.')

    try:
        selected_orders = list(orders)
    except TypeError as error:
        raise ValidationError('Select at least one work order for rework.') from error
    if not selected_orders:
        raise ValidationError('Select at least one work order for rework.')

    locked_orders = []
    seen_ids = set()
    for selected in selected_orders:
        current_order = _locked_order(selected)
        if current_order.issue_id != current_issue.pk:
            raise ValidationError('Every selected work order must belong to this issue.')
        if current_order.status == WorkOrder.Status.CANCELLED:
            raise ValidationError('A cancelled work order cannot be sent for rework.')
        if current_order.status != WorkOrder.Status.COMPLETED:
            raise ValidationError('Only completed work orders can be sent for rework.')
        if role == MANAGER and current_order.department_id != actor.userprofile.department_id:
            raise PermissionDenied('A manager may only plan rework for their department orders.')
        if current_order.pk in seen_ids:
            continue
        seen_ids.add(current_order.pk)
        locked_orders.append(current_order)

    previous_status = current_issue.status
    for current_order in locked_orders:
        previous_attempt = '; '.join(
            f'{field_name}={getattr(current_order, field_name).isoformat() if getattr(current_order, field_name) else "none"}'
            for field_name in ('assigned_at', 'started_at', 'completed_at', 'deadline')
        )
        if current_order.resolution_remarks or current_order.resolution_photo:
            log_event(
                current_issue,
                actor,
                'rework_evidence_preserved',
                work_order=current_order,
                comment=current_order.resolution_remarks,
                evidence=current_order.resolution_photo if current_order.resolution_photo else None,
            )
        current_order.assigned_to = None
        current_order.status = WorkOrder.Status.PENDING_ASSIGNMENT
        current_order.assigned_at = None
        current_order.started_at = None
        current_order.completed_at = None
        current_order.deadline = None
        current_order.resolution_remarks = ''
        current_order.resolution_photo = ''
        current_order.save(update_fields=[
            'assigned_to', 'status', 'assigned_at', 'started_at', 'completed_at',
            'deadline', 'resolution_remarks', 'resolution_photo',
        ])
        log_event(
            current_issue,
            actor,
            'rework_planned',
            work_order=current_order,
            comment=f'{reason}\nPrevious attempt timestamps: {previous_attempt}',
            previous_status=previous_status,
            new_status=Issue.Status.OPEN,
        )

    sync_issue_status(current_issue, rework=True)
    if isinstance(issue, Issue):
        _copy_fields(issue, current_issue, ['status', 'awaiting_verification_at', 'updated_at'])
    return locked_orders
