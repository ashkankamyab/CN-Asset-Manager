from django.contrib import admin

from .models import CloudAccount


@admin.register(CloudAccount)
class CloudAccountAdmin(admin.ModelAdmin):
    list_display = ['account_name', 'cloud_provider', 'account_identifier', 'account_type', 'environment', 'is_active', 'last_discovery_at']
    list_filter = ['cloud_provider', 'account_type', 'environment', 'is_active']
    search_fields = ['account_name', 'account_identifier']
    raw_id_fields = ['management_account']
