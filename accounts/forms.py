from django.contrib.auth.forms import UserCreationForm


class ReporterCreationForm(UserCreationForm):
    """Public registration accepts only built-in username and password fields."""
    class Meta(UserCreationForm.Meta):
        fields = ('username',)
