from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    """Department and availability details for an operational account."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='userprofile')
    department = models.ForeignKey('issues.Department', on_delete=models.PROTECT, null=True, blank=True, related_name='profiles')
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ['user__username', 'pk']

    def __str__(self):
        return f'{self.user.get_username()} profile'
