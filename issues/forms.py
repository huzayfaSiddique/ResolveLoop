from pathlib import Path

from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.utils import timezone
from PIL import Image, UnidentifiedImageError

from accounts.permissions import MANAGER, REPORTER, WORKER
from .models import Category, Department, Issue, IssueUpdate, WorkOrder

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
PHOTO_EXTENSIONS = {'.jpg': 'JPEG', '.jpeg': 'JPEG', '.png': 'PNG'}


def _validate_upload_size(upload, field_label):
    if upload and upload.size > MAX_UPLOAD_BYTES:
        raise ValidationError(f'{field_label} must be 5 MiB or smaller.')


def _validate_photo(upload, field_label):
    if not upload:
        return
    _validate_upload_size(upload, field_label)
    expected_format = PHOTO_EXTENSIONS.get(Path(upload.name).suffix.lower())
    if expected_format is None:
        raise ValidationError('Use a JPG, JPEG, or PNG image.')
    try:
        image = Image.open(upload)
        image.verify()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as error:
        raise ValidationError('Upload a valid image file.') from error
    finally:
        upload.seek(0)
    if image.format != expected_format:
        raise ValidationError('The image contents do not match the filename extension.')


def _validate_pdf(upload):
    if not upload:
        return
    _validate_upload_size(upload, 'Attachment')
    if Path(upload.name).suffix.lower() != '.pdf':
        raise ValidationError('The attachment must be a PDF.')
    header = upload.read(5)
    upload.seek(0)
    if header != b'%PDF-':
        raise ValidationError('Upload a valid PDF document.')


class IssueForm(forms.ModelForm):
    class Meta:
        model = Issue
        fields = ('title', 'description', 'location', 'asset_identifier', 'category', 'severity', 'is_visible', 'photo', 'attachment')
        labels = {
            'asset_identifier': 'Asset or equipment identifier (optional)',
            'is_visible': 'Share this report with organization members',
        }
        help_texts = {
            'category': 'An optional descriptive tag; it does not route the report.',
            'is_visible': 'Only share reports that contain no confidential information. Reports are private by default.',
            'severity': 'Critical reports require immediate human attention. Follow your organization’s emergency procedure; this site is not an emergency service.',
            'photo': 'Optional JPG, JPEG, or PNG image, up to 5 MiB.',
            'attachment': 'Optional PDF document, up to 5 MiB.',
        }
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
            'location': forms.TextInput(attrs={'placeholder': 'For example, Lab 3'}),
            'asset_identifier': forms.TextInput(attrs={'placeholder': 'For example, Computer 12'}),
            'photo': forms.FileInput(attrs={'accept': '.jpg,.jpeg,.png'}),
            'attachment': forms.FileInput(attrs={'accept': '.pdf'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = Category.objects.filter(is_active=True)
        self.fields['category'].required = False
        self.fields['title'].error_messages['required'] = 'Enter a short summary of the issue.'
        self.fields['description'].error_messages['required'] = 'Describe the issue.'
        self.fields['location'].error_messages['required'] = 'Enter where the issue is located.'

    def clean_title(self):
        value = self.cleaned_data['title'].strip()
        if not value:
            raise ValidationError('Enter a short summary of the issue.')
        return value

    def clean_description(self):
        value = self.cleaned_data['description'].strip()
        if not value:
            raise ValidationError('Describe the issue.')
        return value

    def clean_location(self):
        value = self.cleaned_data['location'].strip()
        if not value:
            raise ValidationError('Enter where the issue is located.')
        return value

    def clean_asset_identifier(self):
        return self.cleaned_data.get('asset_identifier', '').strip()

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        _validate_photo(photo, 'Photo')
        return photo

    def clean_attachment(self):
        attachment = self.cleaned_data.get('attachment')
        _validate_pdf(attachment)
        return attachment

    def clean(self):
        cleaned_data = super().clean()
        if self.instance.pk and self.instance.affected_users.exists():
            if cleaned_data.get('is_visible') != self.instance.is_visible:
                self.add_error('is_visible', 'Visibility cannot be changed after members have voted.')
        return cleaned_data


class SearchForm(forms.Form):
    q = forms.CharField(required=False, label='Search', max_length=100)
    category = forms.ModelChoiceField(required=False, queryset=Category.objects.none())
    status = forms.ChoiceField(required=False, choices=[('', 'Any status'), *Issue.Status.choices])
    severity = forms.ChoiceField(required=False, choices=[('', 'Any severity'), *Issue.Severity.choices])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = Category.objects.filter(is_active=True)
        self.fields['category'].empty_label = 'Any category'


class PriorityFilterForm(forms.Form):
    status = forms.ChoiceField(required=False, choices=[
        ('', 'Any status'),
        (Issue.Status.PENDING_REVIEW, Issue.Status.PENDING_REVIEW.label),
        (Issue.Status.OPEN, Issue.Status.OPEN.label),
        (Issue.Status.IN_PROGRESS, Issue.Status.IN_PROGRESS.label),
        (Issue.Status.REOPENED, Issue.Status.REOPENED.label),
    ])
    department = forms.ModelChoiceField(
        required=False,
        queryset=Department.objects.none(),
        empty_label='Any department',
    )
    category = forms.ModelChoiceField(
        required=False,
        queryset=Category.objects.none(),
        empty_label='Any category',
    )

    def __init__(self, *args, department_queryset=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['department'].queryset = (
            department_queryset if department_queryset is not None
            else Department.objects.filter(is_active=True)
        )
        self.fields['category'].queryset = Category.objects.filter(is_active=True)


class WorkOrderPriorityFilterForm(PriorityFilterForm):
    status = forms.ChoiceField(required=False, choices=[
        ('', 'Any status'),
        (WorkOrder.Status.PENDING_ASSIGNMENT, WorkOrder.Status.PENDING_ASSIGNMENT.label),
        (WorkOrder.Status.ASSIGNED, WorkOrder.Status.ASSIGNED.label),
        (WorkOrder.Status.IN_PROGRESS, WorkOrder.Status.IN_PROGRESS.label),
        (WorkOrder.Status.COMPLETED, WorkOrder.Status.COMPLETED.label),
    ])


class DepartmentTaskForm(forms.Form):
    department = forms.ModelChoiceField(
        queryset=Department.objects.filter(is_active=True),
        help_text='Choose the department responsible for this work.',
    )
    task_description = forms.CharField(
        label='Work to be done',
        widget=forms.Textarea(attrs={'rows': 4}),
    )

    def clean_department(self):
        department = self.cleaned_data['department']
        has_active_manager = get_user_model().objects.filter(
            is_active=True,
            is_superuser=False,
            groups__name=MANAGER,
            userprofile__department=department,
        ).exclude(groups__name__in=[REPORTER, WORKER]).exists()
        if not has_active_manager:
            raise ValidationError('Choose a department with an active Department Manager.')
        return department

    def clean_task_description(self):
        description = self.cleaned_data['task_description'].strip()
        if not description:
            raise ValidationError('Describe the work for the department.')
        return description


class BaseDepartmentTaskFormSet(forms.BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        seen = set()
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get('DELETE'):
                continue
            pair = (form.cleaned_data['department'].pk, form.cleaned_data['task_description'])
            if pair in seen:
                raise ValidationError('Remove duplicate department and work-description rows.')
            seen.add(pair)


DepartmentTaskFormSet = forms.formset_factory(
    DepartmentTaskForm,
    formset=BaseDepartmentTaskFormSet,
    extra=10,
    min_num=1,
    max_num=10,
    validate_min=True,
    validate_max=True,
    can_delete=True,
)


class RoutingForm(forms.Form):
    severity = forms.ChoiceField(
        choices=Issue.Severity.choices,
        label='Reviewed severity',
        help_text=(
            'Adjust the reporter’s provisional severity if the report supports a different level.'
        ),
    )
    severity_reason = forms.CharField(
        required=False,
        label='Reason for changing severity',
        widget=forms.Textarea(attrs={'rows': 2}),
        help_text='Required when changing the reporter’s severity.',
    )
    confirm_severity = forms.BooleanField(
        label='I reviewed and confirmed the severity for this report',
        required=True,
    )

    def __init__(self, *args, issue, **kwargs):
        self.issue = issue
        initial = kwargs.setdefault('initial', {})
        initial.setdefault('severity', issue.severity)
        super().__init__(*args, **kwargs)

    def clean_severity_reason(self):
        return self.cleaned_data.get('severity_reason', '').strip()

    def clean(self):
        cleaned_data = super().clean()
        if (
            cleaned_data.get('severity')
            and cleaned_data.get('severity') != self.issue.severity
            and not cleaned_data.get('severity_reason')
        ):
            self.add_error('severity_reason', 'Explain why you are changing the reported severity.')
        return cleaned_data


class DepartmentRequestForm(forms.Form):
    request_type = forms.ChoiceField(choices=[])
    target_department = forms.ModelChoiceField(
        queryset=Department.objects.none(), required=False,
    )
    reason = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, order, **kwargs):
        self.order = order
        super().__init__(*args, **kwargs)
        self.fields['request_type'].choices = IssueUpdate.RequestType.choices
        self.fields['target_department'].queryset = Department.objects.filter(is_active=True)

    def clean_reason(self):
        reason = self.cleaned_data['reason'].strip()
        if not reason:
            raise ValidationError('Explain why this department request is needed.')
        return reason

    def clean(self):
        cleaned = super().clean()
        kind = cleaned.get('request_type')
        target = cleaned.get('target_department')
        if kind == IssueUpdate.RequestType.CAPACITY and target:
            self.add_error('target_department', 'Capacity requests do not use a target department.')
        elif kind in {IssueUpdate.RequestType.TRANSFER, IssueUpdate.RequestType.COLLABORATION} and not target:
            self.add_error('target_department', 'Choose a target department.')
        elif target and not Department.objects.filter(
            pk=target.pk, is_active=True,
            profiles__user__is_active=True,
            profiles__user__groups__name=MANAGER,
        ).distinct().exists():
            self.add_error('target_department', 'Choose a department with an active Department Manager.')
        return cleaned


class RequestDecisionForm(forms.Form):
    approved = forms.TypedChoiceField(
        choices=((True, 'Approve'), (False, 'Reject')),
        coerce=lambda value: value == 'True',
        widget=forms.RadioSelect,
    )
    reason = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}))
    task_description = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, request_update, **kwargs):
        self.request_update = request_update
        super().__init__(*args, **kwargs)
        if request_update.request_type in {IssueUpdate.RequestType.TRANSFER, IssueUpdate.RequestType.COLLABORATION}:
            self.fields['task_description'].required = request_update.request_type == IssueUpdate.RequestType.COLLABORATION
            self.fields['task_description'].label = 'New collaboration work' if self.fields['task_description'].required else 'Replacement work description (optional)'
        else:
            self.fields.pop('task_description')

    def clean_reason(self):
        reason = self.cleaned_data['reason'].strip()
        if not reason:
            raise ValidationError('Enter the review decision reason.')
        return reason

    def clean_task_description(self):
        return self.cleaned_data.get('task_description', '').strip()


class SeverityReviewForm(forms.Form):
    severity = forms.ChoiceField(choices=Issue.Severity.choices)
    reason = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 2}),
        help_text='Required when changing the reported severity.',
    )

    def __init__(self, *args, issue, **kwargs):
        self.issue = issue
        initial = kwargs.setdefault('initial', {})
        initial.setdefault('severity', issue.severity)
        super().__init__(*args, **kwargs)

    def clean_reason(self):
        return self.cleaned_data.get('reason', '').strip()

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('severity') != self.issue.severity and not cleaned_data.get('reason'):
            self.add_error('reason', 'Explain why you are changing the reported severity.')
        return cleaned_data


class WorkerChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, worker):
        active_count = getattr(worker, 'active_work_order_count', 0)
        display_name = worker.get_full_name().strip() or worker.get_username()
        return f'{display_name} — {active_count} active orders'


class AssignmentForm(forms.Form):
    worker = WorkerChoiceField(
        queryset=get_user_model().objects.none(),
        help_text='Choices are active, available workers in this department other than the reporter. Counts include assigned and in-progress work.',
    )
    deadline = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
    )
    reason = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 2}),
        help_text='Required when reassigning or changing an existing deadline.',
    )

    def __init__(self, *args, order, **kwargs):
        self.order = order
        super().__init__(*args, **kwargs)
        self.fields['worker'].queryset = get_user_model().objects.filter(
            is_active=True,
            is_superuser=False,
            groups__name=WORKER,
            userprofile__department=order.department,
            userprofile__department__is_active=True,
            userprofile__is_available=True,
        ).exclude(
            pk=order.issue.created_by_id,
        ).exclude(
            groups__name__in=[REPORTER, MANAGER],
        ).annotate(
            active_work_order_count=Count(
                'assigned_work_orders',
                filter=Q(
                    assigned_work_orders__status__in=[
                        WorkOrder.Status.ASSIGNED,
                        WorkOrder.Status.IN_PROGRESS,
                    ]
                ),
                distinct=True,
            )
        ).distinct().order_by('username', 'pk')

    def clean_reason(self):
        return self.cleaned_data.get('reason', '').strip()

    def clean_deadline(self):
        deadline = self.cleaned_data['deadline']
        if timezone.is_naive(deadline):
            raise ValidationError('Enter a deadline with a valid local time zone.')
        if deadline <= timezone.now():
            raise ValidationError('Choose a deadline in the future.')
        return deadline

    def clean(self):
        cleaned_data = super().clean()
        if not cleaned_data.get('worker') or not cleaned_data.get('deadline'):
            return cleaned_data
        worker_changed = cleaned_data['worker'].pk != self.order.assigned_to_id
        deadline_changed = cleaned_data['deadline'] != self.order.deadline
        if self.order.status != WorkOrder.Status.PENDING_ASSIGNMENT and (worker_changed or deadline_changed):
            if not cleaned_data.get('reason'):
                self.add_error('reason', 'Explain the reassignment or deadline change.')
        if not worker_changed and not deadline_changed:
            self.add_error('worker', 'This worker and deadline are already assigned.')
        return cleaned_data


class CompletionForm(forms.ModelForm):
    class Meta:
        model = WorkOrder
        fields = ('resolution_remarks', 'resolution_photo')
        labels = {
            'resolution_remarks': 'What work was completed?',
            'resolution_photo': 'Optional completion photo',
        }
        help_texts = {
            'resolution_photo': 'Optional JPG, JPEG, or PNG image, up to 5 MiB.',
        }
        widgets = {
            'resolution_remarks': forms.Textarea(attrs={'rows': 4}),
            'resolution_photo': forms.FileInput(attrs={'accept': '.jpg,.jpeg,.png'}),
        }

    def clean_resolution_remarks(self):
        remarks = self.cleaned_data['resolution_remarks'].strip()
        if not remarks:
            raise ValidationError('Completion remarks are required.')
        return remarks

    def clean_resolution_photo(self):
        photo = self.cleaned_data.get('resolution_photo')
        _validate_photo(photo, 'Completion photo')
        return photo


class ReporterVerificationForm(forms.Form):
    accepted = forms.TypedChoiceField(
        choices=(('yes', 'Accept the resolution'), ('no', 'It needs more work')),
        coerce=lambda value: value == 'yes',
        widget=forms.RadioSelect,
    )
    reason = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Required if the resolution needs more work.',
    )

    def clean_reason(self):
        return self.cleaned_data.get('reason', '').strip()

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('accepted') is False and not cleaned_data.get('reason'):
            self.add_error('reason', 'Explain what still needs attention.')
        return cleaned_data


class ReworkForm(forms.Form):
    orders = forms.ModelMultipleChoiceField(
        queryset=WorkOrder.objects.none(),
        label='Work orders to repeat',
        widget=forms.CheckboxSelectMultiple,
    )
    reason = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, issue, order_queryset=None, **kwargs):
        self.issue = issue
        super().__init__(*args, **kwargs)
        if order_queryset is None:
            order_queryset = issue.work_orders.filter(status=WorkOrder.Status.COMPLETED)
        self.fields['orders'].queryset = order_queryset.select_related('department')

    def clean_reason(self):
        reason = self.cleaned_data['reason'].strip()
        if not reason:
            raise ValidationError('Explain why the selected work must be repeated.')
        return reason

    def clean_orders(self):
        orders = self.cleaned_data['orders']
        if not orders:
            raise ValidationError('Select at least one completed work order.')
        if any(order.issue_id != self.issue.pk for order in orders):
            raise ValidationError('Select work orders from this issue only.')
        return orders
