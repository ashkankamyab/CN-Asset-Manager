from django.contrib import admin

from .models import Asset, AssetCategory, AssetRelationship, DiscoveryJob


@admin.register(AssetCategory)
class AssetCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'icon', 'color']


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ['asset_id', 'name', 'asset_type', 'cloud_provider', 'service_type', 'status', 'criticality', 'department', 'cloud_account']
    list_filter = ['asset_type', 'cloud_provider', 'status', 'criticality', 'service_type', 'department', 'cloud_account']
    search_fields = ['name', 'asset_id', 'cloud_resource_id', 'cloud_resource_identifier']
    readonly_fields = ['asset_id', 'created_at', 'updated_at']


@admin.register(AssetRelationship)
class AssetRelationshipAdmin(admin.ModelAdmin):
    list_display = ['source_asset', 'relationship_type', 'target_asset']


@admin.register(DiscoveryJob)
class DiscoveryJobAdmin(admin.ModelAdmin):
    list_display = ['id', 'cloud_account', 'status', 'started_at', 'completed_at', 'resources_discovered']
    list_filter = ['status']
