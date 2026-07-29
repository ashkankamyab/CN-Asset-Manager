from django import forms

from .models import CloudAccount


class CloudAccountForm(forms.ModelForm):
    class Meta:
        model = CloudAccount
        fields = [
            'cloud_provider', 'account_identifier', 'account_name',
            'account_type', 'environment', 'is_active', 'management_account',
        ]
        widgets = {
            'account_identifier': forms.TextInput(attrs={'placeholder': 'AWS: 123456789012 / Azure: subscription UUID'}),
            'account_name': forms.TextInput(attrs={'placeholder': 'my-cloud-account'}),
        }
