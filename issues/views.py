from pathlib import Path
import mimetypes

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db import transaction
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from accounts.permissions import MANAGER, WORKER, role_of
from .access import accessible_issues, can_view_evidence, visible_issues
from .forms import IssueForm, SearchForm
from .models import Issue, IssueUpdate
from .workflow import log_event


def home(request):
    highlights = [
        'Route organizational issues to the right department',
        'Let community impact inform issue priority',
        'Coordinate work across departments',
        'Make stalled work visible for human follow-up',
    ]
    return render(request, 'issues/home.html', {'highlights': highlights})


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
        queryset = queryset.annotate(
            non_owner_voter_count=Count(
                'affected_users',
                filter=~Q(affected_users__pk=F('created_by_id')),
                distinct=True,
            )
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
        return redirect(self.object.get_absolute_url())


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


def evidence(request, kind, pk):
    if not request.user.is_authenticated:
        from django.contrib.auth.views import redirect_to_login
        return redirect_to_login(request.get_full_path())
    if kind not in {'issue_photo', 'issue_attachment'}:
        raise Http404
    issue = get_object_or_404(accessible_issues(request.user), pk=pk)
    if not can_view_evidence(request.user, kind, issue):
        raise Http404
    uploaded_file = issue.photo if kind == 'issue_photo' else issue.attachment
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
