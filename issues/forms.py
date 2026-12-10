from pathlib import Path

from django import forms
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

from .models import Category, Issue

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
