import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


def private_upload_path(instance, filename, *, folder):
    """Store user uploads under a purpose folder with an opaque name."""
    suffix = filename.rsplit('.', 1)[-1].lower() if '.' in filename else 'bin'
    return f'{folder}/{uuid.uuid4().hex}.{suffix}'


def issue_photo_path(instance, filename):
    return private_upload_path(instance, filename, folder='issues/photos')


def issue_attachment_path(instance, filename):
    return private_upload_path(instance, filename, folder='issues/attachments')


def work_order_photo_path(instance, filename):
    return private_upload_path(instance, filename, folder='work-orders/photos')


def update_evidence_path(instance, filename):
    return private_upload_path(instance, filename, folder='updates/evidence')


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name', 'pk']

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, null=True, blank=True, related_name='categories')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name', 'pk']
        constraints = [models.UniqueConstraint(fields=['name', 'department'], name='unique_category_per_department')]

    def __str__(self):
        return self.name if self.department_id is None else f'{self.name} ({self.department})'


class Issue(models.Model):
    class Severity(models.TextChoices):
        LOW = 'low', 'Low'
        MEDIUM = 'medium', 'Medium'
        HIGH = 'high', 'High'
        CRITICAL = 'critical', 'Critical'

    class Status(models.TextChoices):
        PENDING_REVIEW = 'pending_review', 'Pending review'
        OPEN = 'open', 'Open'
        IN_PROGRESS = 'in_progress', 'In progress'
        AWAITING_VERIFICATION = 'awaiting_verification', 'Awaiting verification'
        REOPENED = 'reopened', 'Reopened'
        CLOSED = 'closed', 'Closed'

    class RoutingMethod(models.TextChoices):
        MANUAL_REVIEW = 'manual_review', 'Manual review'
        MANUAL = 'manual', 'Manual'
        AI_DIRECT = 'ai_direct', 'AI direct'

    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=200)
    asset_identifier = models.CharField(max_length=100, blank=True)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='issues')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='reported_issues')
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MEDIUM)
    severity_confirmed = models.BooleanField(default=False)
    is_visible = models.BooleanField(default=False)
    photo = models.ImageField(upload_to=issue_photo_path, blank=True)
    attachment = models.FileField(upload_to=issue_attachment_path, blank=True)
    affected_users = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='affected_issues')
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING_REVIEW, db_index=True)
    routing_method = models.CharField(max_length=20, choices=RoutingMethod.choices, default=RoutingMethod.MANUAL_REVIEW)
    classifier_result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    awaiting_verification_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return f'{self.reference}: {self.title}'

    @property
    def reference(self):
        return f'RL-{self.pk:04d}' if self.pk else 'RL-new'

    @property
    def impact_count(self):
        """Count the reporter once plus distinct non-owner community members."""
        count = getattr(self, 'non_owner_voter_count', None)
        if count is None:
            count = self.affected_users.exclude(pk=self.created_by_id).count()
        return 1 + count

    def get_absolute_url(self):
        return reverse('issues:issue_detail', kwargs={'pk': self.pk})


class WorkOrder(models.Model):
    class Status(models.TextChoices):
        PENDING_ASSIGNMENT = 'pending_assignment', 'Pending assignment'
        ASSIGNED = 'assigned', 'Assigned'
        IN_PROGRESS = 'in_progress', 'In progress'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name='work_orders')
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name='work_orders')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_work_orders')
    task_description = models.TextField()
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.PENDING_ASSIGNMENT, db_index=True)
    routed_at = models.DateTimeField(default=timezone.now, db_index=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    deadline = models.DateTimeField(null=True, blank=True, db_index=True)
    resolution_remarks = models.TextField(blank=True)
    resolution_photo = models.ImageField(upload_to=work_order_photo_path, blank=True)

    class Meta:
        ordering = ['routed_at', 'pk']

    def __str__(self):
        return f'{self.reference} for {self.issue.reference}'

    @property
    def reference(self):
        return f'WO-{self.pk:04d}' if self.pk else 'WO-new'


class IssueUpdate(models.Model):
    class RequestType(models.TextChoices):
        TRANSFER = 'transfer', 'Transfer'
        COLLABORATION = 'collaboration', 'Collaboration'
        CAPACITY = 'capacity', 'Capacity'

    class RequestState(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name='updates')
    work_order = models.ForeignKey(WorkOrder, on_delete=models.CASCADE, null=True, blank=True, related_name='updates')
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='issue_updates')
    action = models.CharField(max_length=40)
    comment = models.TextField(blank=True)
    previous_status = models.CharField(max_length=30, blank=True)
    new_status = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    evidence = models.ImageField(upload_to=update_evidence_path, blank=True)
    request_type = models.CharField(max_length=20, choices=RequestType.choices, blank=True)
    request_state = models.CharField(max_length=20, choices=RequestState.choices, blank=True)
    requested_department = models.ForeignKey(Department, on_delete=models.PROTECT, null=True, blank=True, related_name='requested_updates')

    class Meta:
        ordering = ['created_at', 'pk']

    def __str__(self):
        return f'{self.issue.reference}: {self.action}'
