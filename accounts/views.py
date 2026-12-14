from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group
from django.db.models import Count, Q
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.shortcuts import redirect, render

from .forms import ReporterCreationForm
from .models import UserProfile
from .permissions import REPORTER, ensure_role_groups, role_of
from issues.models import Issue, WorkOrder
from issues.access import visible_issues


def signup(request):
    form = ReporterCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            ensure_role_groups()
            user = form.save()
            user.groups.add(Group.objects.get(name=REPORTER))
            UserProfile.objects.create(user=user)
        login(request, user)
        messages.success(request, 'Your Reporter account is ready.')
        return redirect('issues:dashboard')
    return render(request, 'accounts/signup.html', {'form': form})


class ResolveLoopLoginView(LoginView):
    template_name = 'registration/login.html'


class ResolveLoopLogoutView(LogoutView):
    pass


@login_required
def dashboard(request):
    role = role_of(request.user)
    if role is None:
        return render(request, 'issues/dashboard.html', {'role': None}, status=403)
    target = {'Super Admin': 'issues:admin_dashboard', 'Department Manager': 'issues:manager_dashboard', 'Worker': 'issues:worker_dashboard'}.get(role)
    if target:
        return redirect(target)
    context = {'role': role}
    if role == REPORTER:
        context.update({
            'reporter_total_reports': Issue.objects.filter(created_by=request.user).count(),
            'reporter_verification_count': Issue.objects.filter(
                created_by=request.user,
                status=Issue.Status.AWAITING_VERIFICATION,
            ).count(),
            'reporter_community_count': visible_issues(request.user).count(),
            'reporter_joined_count': Issue.objects.filter(
                is_visible=True,
                affected_users=request.user,
            ).distinct().count(),
            'reporter_recent_reports': Issue.objects.filter(created_by=request.user).annotate(
                required_order_count=Count(
                    'work_orders',
                    filter=~Q(work_orders__status=WorkOrder.Status.CANCELLED),
                    distinct=True,
                ),
                completed_order_count=Count(
                    'work_orders',
                    filter=Q(work_orders__status=WorkOrder.Status.COMPLETED),
                    distinct=True,
                ),
            ).order_by('-created_at', '-pk')[:5],
        })
    return render(request, 'issues/dashboard.html', context)


@login_required
def role_dashboard(request, expected_role):
    if role_of(request.user) != expected_role:
        return render(request, '403.html', status=403)
    return render(request, 'issues/dashboard.html', {'role': expected_role})
