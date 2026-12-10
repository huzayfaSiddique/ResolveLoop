from django.contrib import admin

from .models import Category, Department, Issue, IssueUpdate, WorkOrder


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    ordering = ('name',)
    list_per_page = 25


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'is_active')
    list_filter = ('department', 'is_active')
    search_fields = ('name', 'description', 'department__name')
    ordering = ('name',)
    list_per_page = 25


class WorkflowRecordAdmin(admin.ModelAdmin):
    """Allow safe inspection while reserving state changes for workflow code."""
    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Issue)
class IssueAdmin(WorkflowRecordAdmin):
    list_display = ('reference', 'title', 'created_by', 'severity', 'status', 'created_at')
    list_filter = ('status', 'severity', 'is_visible')
    search_fields = ('title', 'location', 'created_by__username')
    ordering = ('-created_at', '-pk')
    list_per_page = 25


@admin.register(WorkOrder)
class WorkOrderAdmin(WorkflowRecordAdmin):
    list_display = ('reference', 'issue', 'department', 'assigned_to', 'status', 'deadline')
    list_filter = ('department', 'status')
    search_fields = ('issue__title', 'department__name', 'assigned_to__username')
    ordering = ('routed_at', 'pk')
    list_per_page = 25


@admin.register(IssueUpdate)
class IssueUpdateAdmin(WorkflowRecordAdmin):
    list_display = ('issue', 'action', 'actor', 'request_state', 'created_at')
    list_filter = ('action', 'request_state', 'created_at')
    search_fields = ('issue__title', 'actor__username', 'comment')
    ordering = ('created_at', 'pk')
    list_per_page = 25
