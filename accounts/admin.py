from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm
from django.forms.models import BaseInlineFormSet

from .models import UserProfile
from .permissions import MANAGER, REPORTER, ROLE_GROUPS, WORKER
from issues.models import WorkOrder


ACTIVE_ASSIGNMENTS = [
    WorkOrder.Status.PENDING_ASSIGNMENT,
    WorkOrder.Status.ASSIGNED,
    WorkOrder.Status.IN_PROGRESS,
]


class OperationalUserChangeForm(UserChangeForm):
    def clean(self):
        cleaned_data = super().clean()
        groups = cleaned_data.get('groups')
        if not cleaned_data.get('is_superuser'):
            selected_roles = set(groups.values_list('name', flat=True)) & set(ROLE_GROUPS)
            if len(selected_roles) != 1:
                raise forms.ValidationError('Select exactly one operational role group.')
        if self.instance.pk:
            old_roles = set(self.instance.groups.values_list('name', flat=True)) & set(ROLE_GROUPS)
            new_roles = set(groups.values_list('name', flat=True)) & set(ROLE_GROUPS) if groups else set()
            profile = getattr(self.instance, 'userprofile', None)
            department_id = profile.department_id if profile else None
            active_worker_orders = WorkOrder.objects.filter(assigned_to=self.instance, status__in=ACTIVE_ASSIGNMENTS)
            if old_roles == {WORKER} and (not cleaned_data.get('is_active') or new_roles != {WORKER}):
                if active_worker_orders.exists():
                    raise forms.ValidationError('Complete or reassign active work before deactivating or changing this Worker role.')
            if old_roles == {MANAGER} and department_id and (not cleaned_data.get('is_active') or new_roles != {MANAGER}):
                has_active_work = WorkOrder.objects.filter(
                    department_id=department_id, status__in=ACTIVE_ASSIGNMENTS,
                ).exists()
                has_replacement = get_user_model().objects.filter(
                    is_active=True, is_superuser=False, groups__name=MANAGER,
                    userprofile__department_id=department_id,
                ).exclude(pk=self.instance.pk).exclude(groups__name__in=[REPORTER, WORKER]).exists()
                if has_active_work and not has_replacement:
                    raise forms.ValidationError('Keep an active Department Manager while the department has active work.')
        return cleaned_data


class UserProfileInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        # During UserAdmin's add flow, this inline is validated before the new
        # User is saved and receives a primary key. Its many-to-many groups
        # cannot be read until the subsequent change form.
        if not self.instance.pk:
            return
        if self.instance.is_superuser:
            return
        role_names = set(self.instance.groups.values_list('name', flat=True)) & set(ROLE_GROUPS)
        if len(role_names) != 1:
            return
        role = role_names.pop()
        profiles = [form for form in self.forms if form.cleaned_data and not form.cleaned_data.get('DELETE')]
        existing_profile = getattr(self.instance, 'userprofile', None)
        if existing_profile:
            active_orders = WorkOrder.objects.filter(
                assigned_to=self.instance, status__in=ACTIVE_ASSIGNMENTS,
            )
            if role == WORKER and active_orders.exists():
                profile_data = profiles[0].cleaned_data if profiles else {}
                new_department = profile_data.get('department')
                if new_department is None or new_department.pk != existing_profile.department_id:
                    raise forms.ValidationError('Reassign or complete active work before changing this Worker department.')
                if not profile_data.get('is_available'):
                    raise forms.ValidationError('Reassign or complete active work before making this Worker unavailable.')
            if role == MANAGER and existing_profile.department_id:
                current_department = existing_profile.department_id
                department_has_active_work = WorkOrder.objects.filter(
                    department_id=current_department, status__in=ACTIVE_ASSIGNMENTS,
                ).exists()
                remaining_manager = any(
                    form.cleaned_data.get('department')
                    and form.cleaned_data['department'].pk == current_department
                    for form in profiles
                )
                other_manager = get_user_model().objects.filter(
                    is_active=True, is_superuser=False, groups__name=MANAGER,
                    userprofile__department_id=current_department,
                ).exclude(pk=self.instance.pk).exclude(groups__name__in=[REPORTER, WORKER]).exists()
                if department_has_active_work and not remaining_manager and not other_manager:
                    raise forms.ValidationError('Keep an active Department Manager while the department has active work.')
        if role in (MANAGER, WORKER):
            if len(profiles) != 1 or not profiles[0].cleaned_data.get('department'):
                raise forms.ValidationError('Managers and workers must have a department.')
            if not profiles[0].cleaned_data['department'].is_active:
                raise forms.ValidationError('Choose an active department.')


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    formset = UserProfileInlineFormSet
    fields = ('department', 'is_available')
    extra = 1
    max_num = 1


admin.site.unregister(get_user_model())


@admin.register(get_user_model())
class ResolveLoopUserAdmin(UserAdmin):
    form = OperationalUserChangeForm
    inlines = (UserProfileInline,)
    list_display = ('username', 'email', 'is_active', 'is_staff', 'is_superuser')
    list_filter = ('is_active', 'is_staff', 'is_superuser', 'groups')
    search_fields = ('username', 'email', 'first_name', 'last_name')

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'department', 'is_available')
    list_filter = ('department', 'is_available')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    list_per_page = 25

    def get_readonly_fields(self, request, obj=None):
        return ('user', 'department', 'is_available')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
