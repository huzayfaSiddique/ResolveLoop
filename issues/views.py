from pathlib import Path
import mimetypes

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Q, Subquery
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from accounts.permissions import MANAGER, WORKER, role_of
from .access import accessible_issues, accessible_orders, can_view_evidence, visible_issues
from .forms import (
    AssignmentForm,
    CompletionForm,
    DepartmentRequestForm,
    DepartmentTaskFormSet,
    IssueForm,
    PriorityFilterForm,
    ReporterVerificationForm,
    ReworkForm,
    RequestDecisionForm,
    RoutingForm,
    SearchForm,
    SeverityReviewForm,
    WorkOrderPriorityFilterForm,
)
from .ai_utils import MODEL_ID, classify_departments
from .intelligence import (
    EXCEPTION_GROUPS,
    calculate_priority,
    find_duplicates,
    get_dashboard_counts,
    get_exceptions,
    has_urgent_safety_flag,
)
from .models import Department, Issue, IssueUpdate, WorkOrder
from .presentation import board_lanes
from .workflow import (
    acknowledge_order,
    apply_ai_routing,
    assign_worker,
    complete_order,
    create_work_orders,
    log_event,
    plan_rework,
    request_department_change,
    review_initial_severity,
    review_department_request,
    start_order,
    verify_issue,
)

PRIORITY_PAGE_SIZE = 10
PRIORITY_ISSUE_STATUSES = (
    Issue.Status.PENDING_REVIEW,
    Issue.Status.OPEN,
    Issue.Status.IN_PROGRESS,
    Issue.Status.REOPENED,
)
PRIORITY_WORK_ORDER_PARENT_STATUSES = (
    Issue.Status.OPEN,
    Issue.Status.IN_PROGRESS,
    Issue.Status.AWAITING_VERIFICATION,
    Issue.Status.REOPENED,
)
TIMELINE_ACTION_LABELS = {
    'issue_created': 'Report submitted',
    'issue_edited': 'Report details updated',
    'severity_changed': 'Super Admin adjusted severity',
    'ai_manual_review': 'AI recommended human review',
    'ai_direct': 'AI recommendation routed for review',
    'issue_routed': 'Department work routed',
    'order_acknowledged': 'Department acknowledged work',
    'worker_assigned': 'Worker assigned',
    'worker_reassigned': 'Work reassigned',
    'deadline_changed': 'Work deadline updated',
    'work_started': 'Work started',
    'work_completed': 'Work submitted for reporter review',
    'department_request': 'Department coordination requested',
    'department_transfer_approved': 'Department transfer approved',
    'department_request_reviewed': 'Department request reviewed',
    'issue_status_changed': 'Issue status updated',
    'issue_verified': 'Reporter accepted the resolution',
    'issue_reopened': 'Reporter requested rework',
    'rework_evidence_preserved': 'Earlier resolution evidence preserved',
    'rework_planned': 'Rework planned',
    'vote_joined': 'Community member joined the report',
    'vote_removed': 'Community member left the report',
}
PUBLIC_TIMELINE_ACTIONS = {
    'issue_routed', 'issue_status_changed', 'issue_verified', 'issue_reopened',
}
REPORTER_TIMELINE_ACTIONS = PUBLIC_TIMELINE_ACTIONS | {
    'issue_created', 'work_started', 'work_completed',
}


def _priority_details(issue, now):
    details = calculate_priority(
        issue.severity,
        issue.impact_count,
        issue.created_at,
        now,
    )
    details['urgent'] = has_urgent_safety_flag(issue)
    issue.priority_details = details
    return details


def _rank_priority_items(items, now):
    for item in items:
        issue = item.issue if isinstance(item, WorkOrder) else item
        details = _priority_details(issue, now)
        if isinstance(item, WorkOrder):
            item.priority_details = details

    def sort_key(item):
        issue = item.issue if isinstance(item, WorkOrder) else item
        details = issue.priority_details
        return (
            not details['urgent'],
            -details['score'],
            issue.created_at,
            item.pk,
        )

    return sorted(items, key=sort_key)


def _priority_page(request, items):
    paginator = Paginator(items, PRIORITY_PAGE_SIZE)
    page_obj = paginator.get_page(request.GET.get('page'))
    query_params = request.GET.copy()
    query_params.pop('page', None)
    return page_obj, query_params.urlencode()


def _monitoring_context(user, now):
    exceptions = get_exceptions(user, now)
    role = role_of(user)
    return {
        'monitoring_groups': [
            {'key': key, 'label': label, 'items': exceptions[key], 'count': len(exceptions[key])}
            for key, label in EXCEPTION_GROUPS
            if role != MANAGER or key != 'admin_review_delayed'
        ],
        'dashboard_metrics': get_dashboard_counts(user, now, exceptions=exceptions),
        'monitoring_as_of': now,
    }


def _issue_timeline(issue, user, role, *, is_owner):
    """Build a bounded, comment-free event list after applying role scope."""
    events = IssueUpdate.objects.filter(issue=issue).select_related(
        'work_order', 'work_order__department',
    )
    can_link_orders = role == 'Super Admin' or is_owner
    if role == 'Super Admin':
        pass
    elif role == MANAGER:
        department_id = getattr(getattr(user, 'userprofile', None), 'department_id', None)
        events = events.filter(
            Q(work_order__department_id=department_id)
            | Q(work_order__isnull=True, action='issue_status_changed')
        )
    elif role == WORKER:
        events = events.filter(work_order__assigned_to=user).exclude(
            work_order__status=WorkOrder.Status.CANCELLED,
        )
        can_link_orders = True
    elif is_owner:
        events = events.filter(action__in=REPORTER_TIMELINE_ACTIONS)
    elif issue.is_visible:
        events = events.filter(action__in=PUBLIC_TIMELINE_ACTIONS)
    else:
        events = events.none()

    event_count = events.count()
    selected_events = list(events.order_by('-created_at', '-pk')[:50])
    selected_events.reverse()
    timeline = []
    for event in selected_events:
        work_order_url = None
        if event.work_order_id and can_link_orders:
            if role == 'Super Admin' or event.work_order.status != WorkOrder.Status.CANCELLED:
                work_order_url = reverse('issues:workorder_detail', args=[event.work_order_id])
        timeline.append({
            'label': TIMELINE_ACTION_LABELS.get(event.action, 'Recorded workflow update'),
            'created_at': event.created_at,
            'previous_status': event.previous_status,
            'new_status': event.new_status,
            'request_type': event.get_request_type_display() if event.request_type else '',
            'request_state': event.get_request_state_display() if event.request_state else '',
            'work_order_url': work_order_url,
        })
    return {'events': timeline, 'older_count': max(event_count - len(timeline), 0)}


def _analytics_status_chart(user):
    role = role_of(user)
    if role == 'Super Admin':
        choices = Issue.Status.choices
        grouped = Issue.objects.values('status').annotate(count=Count('pk'))
        heading = 'Parent issue states'
        total_label = 'parent issues'
    elif role == MANAGER:
        choices = WorkOrder.Status.choices
        grouped = WorkOrder.objects.filter(
            department_id=user.userprofile.department_id,
        ).values('status').annotate(count=Count('pk'))
        heading = f"{user.userprofile.department.name} work-order states"
        total_label = 'department work orders'
    else:
        return {'heading': '', 'total': 0, 'total_label': '', 'items': []}

    counts = {row['status']: row['count'] for row in grouped}
    total = sum(counts.values())
    items = [
        {
            'key': key,
            'label': label,
            'count': counts.get(key, 0),
            'percent': round(counts.get(key, 0) / total * 100, 1) if total else 0,
            'url': (
                f"{reverse('issues:admin_dashboard')}?board-status={key}"
                if role == 'Super Admin' else f"{reverse('issues:manager_dashboard')}?status={key}"
            ),
        }
        for key, label in choices
    ]
    return {'heading': heading, 'total': total, 'total_label': total_label, 'items': items}


def _duplicate_review_fields(cleaned_data):
    """Build safe hidden text values for the second, revalidated create POST."""
    fields = []
    for name in ('title', 'description', 'location', 'asset_identifier', 'category', 'severity', 'is_visible'):
        value = cleaned_data.get(name)
        if name == 'category':
            value = value.pk if value else ''
        elif name == 'is_visible':
            value = 'on' if value else ''
        fields.append({'name': name, 'value': value if value is not None else ''})
    return fields


def home(request):
    return render(request, 'issues/home.html')


class AboutView(TemplateView):
    template_name = 'issues/about.html'


def health(request):
    return HttpResponse('OK')


class IssueSearchMixin:
    form_class = SearchForm
    paginate_by = 10
    context_object_name = 'issues'

    def get_search_form(self):
        if not hasattr(self, '_search_form'):
            self._search_form = self.form_class(self.request.GET or None)
        return self._search_form

    def filter_queryset(self, queryset):
        current_vote = Issue.objects.filter(pk=OuterRef('pk'), affected_users=self.request.user)
        queryset = queryset.annotate(
            non_owner_voter_count=Count(
                'affected_users',
                filter=~Q(affected_users__pk=F('created_by_id')),
                distinct=True,
            ),
            user_has_voted=Exists(current_vote),
        ).order_by('-created_at', '-pk')
        form = self.get_search_form()
        if not form.is_valid():
            return queryset
        values = form.cleaned_data
        query = values.get('q')
        if query:
            queryset = queryset.filter(
                Q(title__icontains=query) | Q(location__icontains=query) | Q(description__icontains=query)
            )
        if values.get('category'):
            queryset = queryset.filter(category=values['category'])
        if values.get('status'):
            queryset = queryset.filter(status=values['status'])
        if values.get('severity'):
            queryset = queryset.filter(severity=values['severity'])
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_form'] = self.get_search_form()
        now = timezone.now()
        for issue in context['issues']:
            _priority_details(issue, now)
        query_params = self.request.GET.copy()
        query_params.pop('page', None)
        context['filter_query'] = query_params.urlencode()
        return context


class IssueListView(LoginRequiredMixin, IssueSearchMixin, ListView):
    template_name = 'issues/issue_list.html'

    def get_queryset(self):
        community_issues = Issue.objects.filter(is_visible=True)
        return self.filter_queryset(community_issues.select_related('category', 'created_by'))


class MyReportsView(LoginRequiredMixin, IssueSearchMixin, ListView):
    template_name = 'issues/my_reports.html'

    def get_queryset(self):
        return self.filter_queryset(Issue.objects.filter(created_by=self.request.user).select_related('category'))


class AffectedIssuesView(LoginRequiredMixin, IssueSearchMixin, ListView):
    template_name = 'issues/affected_issues.html'

    def get_queryset(self):
        return self.filter_queryset(
            visible_issues(self.request.user).filter(affected_users=self.request.user).select_related('category').distinct()
        )


class IssueCreateView(LoginRequiredMixin, CreateView):
    model = Issue
    form_class = IssueForm
    template_name = 'issues/issue_form.html'

    def form_valid(self, form):
        if self.request.POST.get('continue_new') != '1':
            duplicates = find_duplicates(
                self.request.user,
                form.cleaned_data['title'],
                form.cleaned_data['description'],
                form.cleaned_data['location'],
                form.cleaned_data.get('asset_identifier', ''),
            )
            if duplicates:
                return render(self.request, 'issues/duplicate_review.html', {
                    'duplicates': duplicates,
                    'duplicate_fields': _duplicate_review_fields(form.cleaned_data),
                    'files_were_selected': bool(self.request.FILES),
                })
        with transaction.atomic():
            self.object = form.save(commit=False)
            self.object.created_by = self.request.user
            self.object.status = Issue.Status.PENDING_REVIEW
            self.object.routing_method = Issue.RoutingMethod.MANUAL_REVIEW
            self.object.severity_confirmed = False
            self.object.classifier_result = {}
            self.object.save()
            form.save_m2m()
            log_event(self.object, self.request.user, 'issue_created')
        if settings.RESOLVELOOP_AI_ENABLED:
            if self.object.severity == Issue.Severity.CRITICAL:
                classifier_result = {'model': MODEL_ID, 'scores': [], 'error': 'critical_report'}
            elif not self.object.is_visible:
                classifier_result = {'model': MODEL_ID, 'scores': [], 'error': 'private_report'}
            else:
                classification_text = f'{self.object.title}\n\n{self.object.description}'
                classifier_result = classify_departments(
                    classification_text,
                    Department.objects.filter(is_active=True).order_by('pk'),
                    account_id=settings.CLOUDFLARE_ACCOUNT_ID,
                    api_token=settings.CLOUDFLARE_API_TOKEN,
                    model=settings.CLOUDFLARE_AI_MODEL,
                )
            apply_ai_routing(
                self.object,
                classifier_result,
                automatic_enabled=settings.RESOLVELOOP_AUTO_ROUTE_ENABLED,
            )
        return redirect(self.object.get_absolute_url())


@method_decorator(xframe_options_sameorigin, name='dispatch')
class IssueDetailView(LoginRequiredMixin, DetailView):
    model = Issue
    template_name = 'issues/issue_detail.html'
    context_object_name = 'issue'

    def get_queryset(self):
        return accessible_issues(self.request.user).select_related('created_by', 'category')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['is_owner'] = self.object.created_by_id == self.request.user.pk
        role = role_of(self.request.user)
        context['can_view_full_report'] = context['is_owner'] or role == 'Super Admin'
        if role == MANAGER:
            context['can_view_full_report'] = context['can_view_full_report'] or self.object.work_orders.filter(
                department=self.request.user.userprofile.department,
            ).exclude(status='cancelled').exists()
        elif role == WORKER:
            context['can_view_full_report'] = context['can_view_full_report'] or self.object.work_orders.filter(
                assigned_to=self.request.user,
            ).exclude(status='cancelled').exists()
        context['can_vote'] = (
            self.object.is_visible
            and self.object.status in {
                Issue.Status.PENDING_REVIEW, Issue.Status.OPEN,
                Issue.Status.IN_PROGRESS, Issue.Status.REOPENED,
            }
            and not context['is_owner']
        )
        context['has_voted'] = self.object.affected_users.filter(pk=self.request.user.pk).exists()
        context['reporter_work_orders'] = (
            self.object.work_orders.exclude(status=WorkOrder.Status.CANCELLED)
            .select_related('department')
            if context['is_owner'] else WorkOrder.objects.none()
        )
        role_can_see_progress = context['is_owner'] or role in {'Super Admin', MANAGER, WORKER}
        required_orders = self.object.work_orders.exclude(status=WorkOrder.Status.CANCELLED)
        context['required_order_count'] = required_orders.count()
        context['completed_order_count'] = required_orders.filter(status=WorkOrder.Status.COMPLETED).count()
        context['can_view_order_progress'] = role_can_see_progress
        if role == 'Super Admin':
            context['visible_work_orders'] = self.object.work_orders.select_related('department', 'assigned_to')
        elif role == MANAGER:
            context['visible_work_orders'] = required_orders.filter(
                department_id=getattr(getattr(self.request.user, 'userprofile', None), 'department_id', None)
            ).select_related('department', 'assigned_to')
        elif role == WORKER:
            context['visible_work_orders'] = required_orders.filter(assigned_to=self.request.user).select_related('department')
        elif context['is_owner']:
            context['visible_work_orders'] = required_orders.select_related('department')
        else:
            context['visible_work_orders'] = WorkOrder.objects.none()
        context['explorer_work_orders'] = WorkOrder.objects.none()
        context['role'] = role
        context['priority_details'] = _priority_details(self.object, timezone.now())
        context['pending_request_count'] = 0
        context['has_pending_coordination_request'] = False
        if role == 'Super Admin':
            context['explorer_work_orders'] = context['visible_work_orders'].exclude(status=WorkOrder.Status.CANCELLED)
            context['pending_request_count'] = IssueUpdate.objects.filter(
                issue=self.object,
                request_state=IssueUpdate.RequestState.PENDING,
            ).count()
        elif role == MANAGER:
            context['explorer_work_orders'] = context['visible_work_orders']
            context['pending_request_count'] = IssueUpdate.objects.filter(
                issue=self.object,
                work_order__department_id=getattr(getattr(self.request.user, 'userprofile', None), 'department_id', None),
                request_state=IssueUpdate.RequestState.PENDING,
            ).count()
        else:
            context['explorer_work_orders'] = context['visible_work_orders']
            if context['is_owner']:
                context['has_pending_coordination_request'] = IssueUpdate.objects.filter(
                    issue=self.object,
                    request_state=IssueUpdate.RequestState.PENDING,
                ).exists()
        timeline_context = _issue_timeline(
            self.object,
            self.request.user,
            role,
            is_owner=context['is_owner'],
        )
        context['timeline_events'] = timeline_context['events']
        context['timeline_older_count'] = timeline_context['older_count']
        context['can_view_ai_routing'] = role == 'Super Admin'
        context['can_verify'] = (
            context['is_owner'] and self.object.status == Issue.Status.AWAITING_VERIFICATION
            and not context['has_pending_coordination_request']
        )
        parent_order_count = required_orders.count()
        context['can_plan_rework'] = (
            role in {'Super Admin', MANAGER}
            and self.object.status == Issue.Status.REOPENED
            and (parent_order_count <= 1 or role == 'Super Admin')
            and accessible_orders(self.request.user).filter(
                issue=self.object,
                status=WorkOrder.Status.COMPLETED,
            ).exists()
        )
        return context


class IssueUpdateView(LoginRequiredMixin, UpdateView):
    model = Issue
    form_class = IssueForm
    template_name = 'issues/issue_form.html'
    context_object_name = 'issue'

    def get_queryset(self):
        return (
            Issue.objects.filter(
                created_by=self.request.user,
                status=Issue.Status.PENDING_REVIEW,
                work_orders__isnull=True,
            )
            .exclude(updates__request_state=IssueUpdate.RequestState.PENDING)
            .distinct()
        )

    def form_valid(self, form):
        with transaction.atomic():
            try:
                current = Issue.objects.select_for_update().get(pk=self.object.pk)
            except Issue.DoesNotExist as error:
                raise Http404 from error
            if (
                current.created_by_id != self.request.user.pk
                or current.status != Issue.Status.PENDING_REVIEW
                or current.work_orders.exists()
                or current.updates.filter(request_state=IssueUpdate.RequestState.PENDING).exists()
            ):
                raise Http404
            form = self.form_class(
                data=self.request.POST,
                files=self.request.FILES,
                instance=current,
            )
            if not form.is_valid():
                return self.form_invalid(form)
            if current.affected_users.exists() and form.cleaned_data['is_visible'] != current.is_visible:
                form.add_error('is_visible', 'Visibility cannot be changed after members have voted.')
                return self.form_invalid(form)
            old_files = [
                (field.storage, field.name)
                for field in (current.photo, current.attachment)
                if field and field.name
            ]
            self.object = form.save()
            log_event(self.object, self.request.user, 'issue_edited')
            new_names = {self.object.photo.name, self.object.attachment.name}
            for storage, old_name in old_files:
                if old_name not in new_names:
                    transaction.on_commit(lambda storage=storage, name=old_name: storage.delete(name))
        return redirect(self.object.get_absolute_url())


class IssueDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Issue
    template_name = 'issues/issue_confirm_delete.html'
    success_url = reverse_lazy('issues:my_reports')

    def test_func(self):
        return role_of(self.request.user) == 'Super Admin'

    def get_queryset(self):
        non_creation_activity = IssueUpdate.objects.filter(issue_id=OuterRef('pk')).exclude(
            action__in=['issue_created', 'issue_edited']
        )
        return (
            Issue.objects.filter(status=Issue.Status.PENDING_REVIEW)
            .annotate(work_order_count=Count('work_orders', distinct=True), vote_count=Count('affected_users', distinct=True))
            .filter(work_order_count=0, vote_count=0)
            .exclude(updates__request_state=IssueUpdate.RequestState.PENDING)
            .exclude(pk__in=Subquery(non_creation_activity.values('issue_id')))
            .distinct()
        )

    @transaction.atomic
    def form_valid(self, form):
        file_names = [
            value.name for value in (self.object.photo, self.object.attachment)
            if value and value.name
        ]
        storage = self.object.photo.storage
        response = super().form_valid(form)
        transaction.on_commit(lambda: [storage.delete(name) for name in file_names])
        return response


@require_POST
def issue_vote(request, pk):
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login
        return redirect_to_login(request.get_full_path())
    action = request.POST.get('action')
    if action not in {'join', 'unjoin'}:
        return HttpResponseBadRequest('Choose join or unjoin.')
    with transaction.atomic():
        issue = get_object_or_404(visible_issues(request.user).select_for_update(), pk=pk)
        if not issue.is_visible or issue.status not in {
            Issue.Status.PENDING_REVIEW, Issue.Status.OPEN, Issue.Status.IN_PROGRESS, Issue.Status.REOPENED,
        }:
            return HttpResponseForbidden('This issue is not open for community voting.')
        if issue.created_by_id == request.user.pk:
            return HttpResponseForbidden('You cannot vote on your own report.')
        already_voted = issue.affected_users.filter(pk=request.user.pk).exists()
        changed = (action == 'join' and not already_voted) or (action == 'unjoin' and already_voted)
        if action == 'join' and changed:
            issue.affected_users.add(request.user)
        elif action == 'unjoin' and changed:
            issue.affected_users.remove(request.user)
        if changed:
            log_event(issue, request.user, 'vote_joined' if action == 'join' else 'vote_removed')
    return redirect('issues:issue_detail', pk=issue.pk)


@xframe_options_sameorigin
def evidence(request, kind, pk):
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login
        return redirect_to_login(request.get_full_path())
    if kind in {'issue_photo', 'issue_attachment'}:
        obj = get_object_or_404(accessible_issues(request.user), pk=pk)
        uploaded_file = obj.photo if kind == 'issue_photo' else obj.attachment
    elif kind == 'resolution_photo':
        obj = get_object_or_404(
            accessible_orders(request.user).select_related('issue'),
            pk=pk,
        )
        uploaded_file = obj.resolution_photo
    elif kind == 'history_evidence':
        obj = get_object_or_404(
            IssueUpdate.objects.select_related('issue', 'work_order'),
            pk=pk,
        )
        uploaded_file = obj.evidence
    else:
        raise Http404
    if not can_view_evidence(request.user, kind, obj):
        raise Http404
    if not uploaded_file:
        raise Http404
    filename = Path(uploaded_file.name).name
    try:
        file_handle = uploaded_file.open('rb')
    except (FileNotFoundError, OSError, ValueError) as error:
        raise Http404 from error
    content_type = 'application/pdf' if kind == 'issue_attachment' else mimetypes.guess_type(filename)[0]
    if kind == 'issue_attachment':
        return FileResponse(file_handle, as_attachment=True, filename=filename, content_type=content_type)
    return FileResponse(file_handle, as_attachment=False, filename=filename, content_type=content_type or 'application/octet-stream')


@login_required
def admin_dashboard(request):
    if role_of(request.user) != 'Super Admin':
        return render(request, '403.html', status=403)
    priority_filter = PriorityFilterForm(request.GET or None)
    filter_values = {}
    if priority_filter.is_bound and priority_filter.is_valid():
        filter_values = priority_filter.cleaned_data
    priority_issues = Issue.objects.filter(
        status__in=PRIORITY_ISSUE_STATUSES,
    ).select_related('created_by', 'category').annotate(
        non_owner_voter_count=Count(
            'affected_users',
            filter=~Q(affected_users__pk=F('created_by_id')),
            distinct=True,
        )
    )
    if filter_values.get('status'):
        priority_issues = priority_issues.filter(status=filter_values['status'])
    if filter_values.get('category'):
        priority_issues = priority_issues.filter(category=filter_values['category'])
    if filter_values.get('department'):
        priority_issues = priority_issues.filter(
            work_orders__department=filter_values['department'],
        ).distinct()
    priority_issues = list(priority_issues)
    page_obj, filter_query = _priority_page(
        request,
        _rank_priority_items(priority_issues, timezone.now()),
    )
    awaiting_issues = Issue.objects.filter(
        status=Issue.Status.AWAITING_VERIFICATION,
    ).select_related('created_by', 'category').order_by('awaiting_verification_at', 'pk')
    pending_requests = IssueUpdate.objects.filter(
        request_state=IssueUpdate.RequestState.PENDING,
    ).select_related('issue', 'work_order', 'work_order__department', 'actor').order_by('created_at', 'pk')
    orders = WorkOrder.objects.all().select_related(
        'issue', 'department', 'assigned_to',
    ).order_by('-routed_at', 'pk')
    now = timezone.now()
    context = {
        'priority_filter': priority_filter,
        'priority_issues': page_obj.object_list,
        'page_obj': page_obj,
        'filter_query': filter_query,
        'awaiting_issues': awaiting_issues,
        'pending_requests': pending_requests,
        'work_orders': orders,
    }
    # Separate bounded board page includes verification and closed states without
    # changing the existing unresolved priority queue or its filter contract.
    board_form = SearchForm(request.GET or None, prefix='board')
    board_records = Issue.objects.select_related('category').prefetch_related(
        'work_orders__department',
    ).annotate(
        non_owner_voter_count=Count('affected_users', filter=~Q(affected_users__pk=F('created_by_id')), distinct=True),
        required_order_count=Count('work_orders', filter=~Q(work_orders__status=WorkOrder.Status.CANCELLED), distinct=True),
        completed_order_count=Count('work_orders', filter=Q(work_orders__status=WorkOrder.Status.COMPLETED), distinct=True),
    )
    if board_form.is_bound and board_form.is_valid():
        values = board_form.cleaned_data
        if values.get('q'):
            board_records = board_records.filter(
                Q(title__icontains=values['q'])
                | Q(location__icontains=values['q'])
                | Q(description__icontains=values['q'])
            )
        for field in ('status', 'category', 'severity'):
            if values.get(field):
                board_records = board_records.filter(**{field: values[field]})
    board_page = Paginator(_rank_priority_items(list(board_records), now), 24).get_page(request.GET.get('board_page'))
    board_query = request.GET.copy()
    board_query.pop('board_page', None)
    context.update({'board_form': board_form, 'board_page': board_page, 'board_query': board_query.urlencode(),
                    'board_lanes': board_lanes(board_page.object_list),
                    'board_scope': f'{board_page.paginator.count} matching parent issues; page {board_page.number} of {board_page.paginator.num_pages}.'})
    context.update(_monitoring_context(request.user, now))
    return render(request, 'issues/admin_dashboard.html', context)


@login_required
def manager_dashboard(request):
    if role_of(request.user) != MANAGER:
        return render(request, '403.html', status=403)
    department = request.user.userprofile.department
    filter_kwargs = {'department_queryset': Department.objects.filter(pk=department.pk)}
    filter_kwargs['initial'] = {'department': department.pk}
    priority_filter = WorkOrderPriorityFilterForm(request.GET or None, **filter_kwargs)
    filter_values = {}
    if priority_filter.is_bound and priority_filter.is_valid():
        filter_values = priority_filter.cleaned_data
    orders = accessible_orders(request.user).filter(
        issue__status__in=PRIORITY_WORK_ORDER_PARENT_STATUSES,
    ).select_related(
        'issue', 'issue__created_by', 'issue__category', 'department', 'assigned_to',
    ).annotate(
        non_owner_voter_count=Count(
            'issue__affected_users',
            filter=~Q(issue__affected_users__pk=F('issue__created_by_id')),
            distinct=True,
        )
    )
    if filter_values.get('status'):
        orders = orders.filter(status=filter_values['status'])
    if filter_values.get('category'):
        orders = orders.filter(issue__category=filter_values['category'])
    if filter_values.get('department'):
        orders = orders.filter(department=filter_values['department'])
    if filter_values.get('status') == WorkOrder.Status.CANCELLED:
        ranked_orders = list(orders.filter(status=WorkOrder.Status.CANCELLED))
    else:
        ranked_orders = list(orders.exclude(status=WorkOrder.Status.CANCELLED))
    for order in ranked_orders:
        order.issue.non_owner_voter_count = order.non_owner_voter_count
    page_obj, filter_query = _priority_page(
        request,
        _rank_priority_items(ranked_orders, timezone.now()),
    )
    pending_requests = IssueUpdate.objects.filter(
        request_state=IssueUpdate.RequestState.PENDING,
        work_order__department=request.user.userprofile.department,
        work_order__status__in=[WorkOrder.Status.PENDING_ASSIGNMENT, WorkOrder.Status.ASSIGNED, WorkOrder.Status.IN_PROGRESS, WorkOrder.Status.COMPLETED],
    ).select_related('issue', 'work_order').order_by('created_at', 'pk')
    now = timezone.now()
    context = {
        'priority_filter': priority_filter,
        'priority_orders': page_obj.object_list,
        'page_obj': page_obj,
        'filter_query': filter_query,
        'pending_requests': pending_requests,
        'board_lanes': board_lanes(page_obj.object_list, orders=True),
        'board_scope': f'{page_obj.paginator.count} work orders in your department; page {page_obj.number} of {page_obj.paginator.num_pages}.',
        'board_title': 'Department work board',
    }
    context.update(_monitoring_context(request.user, now))
    return render(request, 'issues/manager_dashboard.html', context)


@login_required
def analytics(request):
    if role_of(request.user) not in {'Super Admin', MANAGER}:
        return render(request, '403.html', status=403)
    now = timezone.now()
    context = _monitoring_context(request.user, now)
    context['status_chart'] = _analytics_status_chart(request.user)
    return render(
        request,
        'issues/analytics.html',
        context,
    )


@login_required
def worker_dashboard(request):
    if role_of(request.user) != WORKER:
        return render(request, '403.html', status=403)
    orders = list(accessible_orders(request.user).filter(assigned_to=request.user).select_related(
        'issue', 'issue__created_by', 'department',
    ).annotate(
        non_owner_voter_count=Count(
            'issue__affected_users',
            filter=~Q(issue__affected_users__pk=F('issue__created_by_id')),
            distinct=True,
        ),
        required_order_count=Count(
            'issue__work_orders',
            filter=~Q(issue__work_orders__status=WorkOrder.Status.CANCELLED),
            distinct=True,
        ),
        completed_order_count=Count(
            'issue__work_orders',
            filter=Q(issue__work_orders__status=WorkOrder.Status.COMPLETED),
            distinct=True,
        ),
    ))
    for order in orders:
        order.issue.non_owner_voter_count = order.non_owner_voter_count
    ranked_orders = _rank_priority_items(orders, timezone.now())
    worker_orders = [
        order for order in ranked_orders
        if order.status in {WorkOrder.Status.ASSIGNED, WorkOrder.Status.IN_PROGRESS, WorkOrder.Status.COMPLETED}
    ]
    return render(request, 'issues/worker_dashboard.html', {
        'assigned_orders': [order for order in ranked_orders if order.status == WorkOrder.Status.ASSIGNED],
        'in_progress_orders': [order for order in ranked_orders if order.status == WorkOrder.Status.IN_PROGRESS],
        'completed_orders': [order for order in ranked_orders if order.status == WorkOrder.Status.COMPLETED],
        'board_lanes': board_lanes(worker_orders, orders=True),
        'board_scope': f'{len(worker_orders)} assigned work orders; grouped by current work-order state.',
        'board_title': 'My assigned work',
    })


@xframe_options_sameorigin
@login_required
def issue_route(request, pk):
    if role_of(request.user) != 'Super Admin':
        return render(request, '403.html', status=403)
    issue = get_object_or_404(
        Issue.objects.filter(status=Issue.Status.PENDING_REVIEW).select_related('created_by', 'category'),
        pk=pk,
    )
    form = RoutingForm(request.POST or None, issue=issue)
    formset = DepartmentTaskFormSet(request.POST or None, prefix='departments')
    if request.method == 'POST' and form.is_valid() and formset.is_valid():
        specs = [
            (item['department'], item['task_description'])
            for item in formset.cleaned_data
            if item and not item.get('DELETE')
        ]
        try:
            with transaction.atomic():
                review_initial_severity(
                    request.user,
                    issue,
                    form.cleaned_data['severity'],
                    form.cleaned_data['severity_reason'],
                )
                create_work_orders(
                    request.user,
                    issue,
                    specs,
                    routing_method=Issue.RoutingMethod.MANUAL,
                )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f'{issue.reference} was routed for manual resolution.')
            return redirect('issues:issue_detail', pk=issue.pk)
    return render(request, 'issues/routing_form.html', {
        'form': form,
        'formset': formset,
        'issue': issue,
        'classifier_result': issue.classifier_result,
    })


def _work_order_context(request, order, **overrides):
    role = role_of(request.user)
    is_reporter = (
        order.issue.created_by_id == request.user.pk
        and role not in {MANAGER, WORKER, 'Super Admin'}
    )
    context = {
        'order': order,
        'role': role,
        'is_reporter': is_reporter,
        'can_acknowledge': (
            role == MANAGER
            and order.status == WorkOrder.Status.PENDING_ASSIGNMENT
            and order.acknowledged_at is None
        ),
        'can_assign': (
            role == MANAGER
            and order.acknowledged_at is not None
            and order.status in {WorkOrder.Status.PENDING_ASSIGNMENT, WorkOrder.Status.ASSIGNED, WorkOrder.Status.IN_PROGRESS}
        ),
        'can_start': role == WORKER and order.assigned_to_id == request.user.pk and order.status == WorkOrder.Status.ASSIGNED,
        'can_complete': role == WORKER and order.assigned_to_id == request.user.pk and order.status == WorkOrder.Status.IN_PROGRESS,
    }
    if role == MANAGER:
        context['severity_form'] = SeverityReviewForm(issue=order.issue)
        if context['can_assign']:
            context['assignment_form'] = AssignmentForm(order=order)
        if order.status != WorkOrder.Status.CANCELLED:
            context['request_form'] = DepartmentRequestForm(order=order)
            context['pending_department_requests'] = IssueUpdate.objects.filter(
                work_order=order,
                request_state=IssueUpdate.RequestState.PENDING,
            ).select_related('requested_department', 'actor')
    if context['can_complete']:
        context['completion_form'] = CompletionForm(instance=order)
    context.update(overrides)
    return context


@xframe_options_sameorigin
@login_required
def workorder_detail(request, pk):
    order = get_object_or_404(
        accessible_orders(request.user).select_related(
            'issue', 'issue__created_by', 'issue__category', 'department', 'assigned_to',
        ),
        pk=pk,
    )
    return render(request, 'issues/workorder_detail.html', _work_order_context(request, order))


@login_required
@require_POST
def workorder_request(request, pk):
    if role_of(request.user) != MANAGER:
        return render(request, '403.html', status=403)
    order = _get_scoped_work_order(request, pk)
    form = DepartmentRequestForm(request.POST, order=order)
    if form.is_valid():
        try:
            request_department_change(
                request.user, order, form.cleaned_data['request_type'],
                form.cleaned_data['reason'], form.cleaned_data.get('target_department'),
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'Your department request was submitted for review.')
            return redirect('issues:workorder_detail', pk=order.pk)
    return _render_work_order_error(request, order, request_form=form)


@login_required
def request_review(request, pk):
    if role_of(request.user) != 'Super Admin':
        return render(request, '403.html', status=403)
    update = get_object_or_404(
        IssueUpdate.objects.select_related('issue', 'work_order', 'work_order__department', 'requested_department', 'actor'),
        pk=pk,
        request_state=IssueUpdate.RequestState.PENDING,
    )
    form = RequestDecisionForm(request.POST or None, request_update=update)
    if request.method == 'POST' and form.is_valid():
        try:
            review_department_request(
                request.user, update, form.cleaned_data['approved'], form.cleaned_data['reason'],
                task_description=form.cleaned_data.get('task_description', ''),
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'The department request was reviewed.')
            return redirect('issues:admin_dashboard')
    return render(request, 'issues/request_review.html', {'form': form, 'request_update': update})


def _get_scoped_work_order(request, pk):
    return get_object_or_404(
        accessible_orders(request.user).select_related('issue', 'department', 'assigned_to'),
        pk=pk,
    )


def _render_work_order_error(request, order, **overrides):
    return render(
        request,
        'issues/workorder_detail.html',
        _work_order_context(request, order, **overrides),
    )


@login_required
@require_POST
def workorder_acknowledge(request, pk):
    if role_of(request.user) != MANAGER:
        return render(request, '403.html', status=403)
    order = _get_scoped_work_order(request, pk)
    form = SeverityReviewForm(request.POST, issue=order.issue)
    if form.is_valid():
        try:
            acknowledge_order(
                request.user,
                order,
                severity=form.cleaned_data['severity'],
                reason=form.cleaned_data['reason'],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f'{order.reference} was acknowledged.')
            return redirect('issues:workorder_detail', pk=order.pk)
    return _render_work_order_error(request, order, severity_form=form)


@login_required
@require_POST
def workorder_assign(request, pk):
    if role_of(request.user) != MANAGER:
        return render(request, '403.html', status=403)
    order = _get_scoped_work_order(request, pk)
    form = AssignmentForm(request.POST, order=order)
    if form.is_valid():
        try:
            assign_worker(
                request.user,
                order,
                form.cleaned_data['worker'],
                form.cleaned_data['deadline'],
                reason=form.cleaned_data['reason'],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f'{order.reference} was assigned.')
            return redirect('issues:workorder_detail', pk=order.pk)
    return _render_work_order_error(request, order, assignment_form=form)


@login_required
@require_POST
def workorder_start(request, pk):
    if role_of(request.user) != WORKER:
        return render(request, '403.html', status=403)
    order = _get_scoped_work_order(request, pk)
    try:
        start_order(request.user, order)
    except ValidationError as error:
        return _render_work_order_error(request, order, action_error=error)
    messages.success(request, f'{order.reference} is now in progress.')
    return redirect('issues:workorder_detail', pk=order.pk)


@login_required
@require_POST
def workorder_complete(request, pk):
    if role_of(request.user) != WORKER:
        return render(request, '403.html', status=403)
    order = _get_scoped_work_order(request, pk)
    form = CompletionForm(request.POST, request.FILES, instance=order)
    if form.is_valid():
        try:
            complete_order(
                request.user,
                order,
                remarks=form.cleaned_data['resolution_remarks'],
                photo=form.cleaned_data.get('resolution_photo'),
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f'{order.reference} was marked complete. The reporter must verify the resolution.')
            return redirect('issues:workorder_detail', pk=order.pk)
    return _render_work_order_error(request, order, completion_form=form)


@xframe_options_sameorigin
@login_required
def issue_verify(request, pk):
    issue = get_object_or_404(
        Issue.objects.filter(
            created_by=request.user,
            status=Issue.Status.AWAITING_VERIFICATION,
        ).prefetch_related('work_orders'),
        pk=pk,
    )
    required_orders = issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED)
    if not required_orders.exists() or required_orders.exclude(status=WorkOrder.Status.COMPLETED).exists():
        raise Http404
    if issue.updates.filter(request_state=IssueUpdate.RequestState.PENDING).exists():
        raise Http404
    form = ReporterVerificationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            verify_issue(
                request.user,
                issue,
                accepted=form.cleaned_data['accepted'],
                reason=form.cleaned_data['reason'],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, 'The issue was closed after your verification.' if form.cleaned_data['accepted'] else 'Your report was reopened for more work.')
            return redirect('issues:issue_detail', pk=issue.pk)
    return render(request, 'issues/verification_form.html', {'form': form, 'issue': issue})


@xframe_options_sameorigin
@login_required
def issue_rework(request, pk):
    role = role_of(request.user)
    if role not in {'Super Admin', MANAGER}:
        return render(request, '403.html', status=403)
    issue = get_object_or_404(
        accessible_issues(request.user).filter(status=Issue.Status.REOPENED),
        pk=pk,
    )
    eligible_orders = accessible_orders(request.user).filter(
        issue=issue,
        status=WorkOrder.Status.COMPLETED,
    )
    total_required_orders = issue.work_orders.exclude(status=WorkOrder.Status.CANCELLED).count()
    if total_required_orders > 1 and role != 'Super Admin':
        return render(request, '403.html', status=403)
    if not eligible_orders.exists():
        raise Http404
    form = ReworkForm(
        request.POST or None,
        issue=issue,
        order_queryset=eligible_orders,
    )
    if request.method == 'POST' and form.is_valid():
        try:
            plan_rework(
                request.user,
                issue,
                form.cleaned_data['orders'],
                form.cleaned_data['reason'],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, f'Rework was planned for {issue.reference}.')
            return redirect('issues:issue_detail', pk=issue.pk)
    return render(request, 'issues/rework_form.html', {'form': form, 'issue': issue})
