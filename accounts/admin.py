from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm
from django.forms.models import BaseInlineFormSet

from .models import UserProfile
from .permissions import MANAGER, REPORTER, ROLE_GROUPS, WORKER


class OperationalUserChangeForm(UserChangeForm):
    def clean(self):
        cleaned_data = super().clean()
        groups = cleaned_data.get('groups')
        if not cleaned_data.get('is_superuser'):
            selected_roles = set(groups.values_list('name', flat=True)) & set(ROLE_GROUPS)
            if len(selected_roles) != 1:
                raise forms.ValidationError('Select exactly one operational role group.')
        return cleaned_data


class UserProfileInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        if self.instance.is_superuser:
            return
        role_names = set(self.instance.groups.values_list('name', flat=True)) & set(ROLE_GROUPS)
        if len(role_names) != 1:
            return
        role = role_names.pop()
        profiles = [form for form in self.forms if form.cleaned_data and not form.cleaned_data.get('DELETE')]
        if role in (MANAGER, WORKER):
            if len(profiles) != 1 or not profiles[0].cleaned_data.get('department'):
                raise forms.ValidationError('Managers and workers must have a department.')
            if not profiles[0].cleaned_data['department'].is_active:
                raise forms.ValidationError('Choose an active department.')


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    formset = UserProfileInlineFormSet
    fields = ('department', 'is_available')
    extra = 0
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
