from django import forms

from .models import Asset


class AssetForm(forms.ModelForm):
    class Meta:
        model = Asset
        fields = [
            'name', 'category', 'asset_type', 'status', 'criticality',
            'cloud_account', 'cloud_region', 'cloud_resource_id', 'cloud_resource_identifier',
            'service_type', 'owner', 'department', 'description', 'vendor', 'url', 'version',
            'data_classification', 'gdpr_relevant', 'contains_personal_data',
            'backup_enabled', 'monitoring_enabled', 'notes',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }


class AssetFilterForm(forms.Form):
    search = forms.CharField(required=False, widget=forms.TextInput(attrs={
        'placeholder': 'Search by name, ID, or tags...', 'class': 'form-control',
    }))
    asset_type = forms.ChoiceField(
        required=False, choices=[('', 'All Types')] + list(Asset.AssetType.choices),
    )
    service_type = forms.ChoiceField(
        required=False, choices=[('', 'All Services')] + list(Asset.ServiceType.choices),
    )
    criticality = forms.ChoiceField(
        required=False, choices=[('', 'All Criticalities')] + list(Asset.Criticality.choices),
    )
    status = forms.ChoiceField(
        required=False, choices=[('', 'All Statuses')] + list(Asset.Status.choices),
    )
    cloud_account = forms.UUIDField(required=False)
    cloud_region = forms.CharField(required=False)


class BulkUpdateForm(forms.Form):
    asset_ids = forms.CharField(widget=forms.HiddenInput)
    owner = forms.CharField(required=False)
    criticality = forms.ChoiceField(
        required=False, choices=[('', '-- No Change --')] + list(Asset.Criticality.choices),
    )
    data_classification = forms.ChoiceField(
        required=False,
        choices=[('', '-- No Change --')] + list(Asset.DataClassification.choices),
    )
