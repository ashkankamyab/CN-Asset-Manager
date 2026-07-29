import logging
from abc import ABC, abstractmethod

from django.utils import timezone

from assets.models import Asset

logger = logging.getLogger(__name__)


class BaseResourceDiscoverer(ABC):
    def __init__(self, account):
        self.account = account
        self.results = []
        self.errors = []

    @abstractmethod
    def discover_all_resources(self) -> list[dict]:
        """Return list of standardized resource dicts."""
        ...

    @abstractmethod
    def test_connection(self) -> bool:
        """Test connectivity to the cloud provider. Raises on failure."""
        ...

    def upsert_asset(self, resource_dict, account):
        now = timezone.now()
        identifier = resource_dict.get('cloud_resource_identifier', '')
        resource_id = resource_dict.get('cloud_resource_id', '')
        region = resource_dict.get('cloud_region', '')

        lookup = {}
        if identifier:
            lookup = {'cloud_resource_identifier': identifier}
        elif resource_id and region:
            lookup = {
                'cloud_resource_id': resource_id,
                'cloud_account': account,
                'cloud_region': region,
            }
        else:
            lookup = {
                'name': resource_dict.get('name', ''),
                'cloud_account': account,
                'service_type': resource_dict.get('service_type', ''),
            }

        defaults = {
            'name': resource_dict.get('name', ''),
            'asset_type': resource_dict.get('asset_type', 'AWS_SERVICE'),
            'cloud_provider': account.cloud_provider,
            'cloud_account': account,
            'cloud_region': region,
            'cloud_resource_id': resource_id,
            'cloud_resource_identifier': identifier,
            'service_type': resource_dict.get('service_type', ''),
            'status': resource_dict.get('status', 'UNKNOWN'),
            'metadata': resource_dict.get('metadata', {}),
            'ip_addresses': resource_dict.get('ip_addresses', []),
            'dns_names': resource_dict.get('dns_names', []),
            'url': resource_dict.get('url', ''),
            'tags': resource_dict.get('tags', {}),
            'last_seen_at': now,
        }

        try:
            asset, created = Asset.objects.update_or_create(defaults=defaults, **lookup)
            if created:
                # First-discovery only — preserves later manual edits in the UI.
                asset.discovered_at = now
                asset.data_classification = account.default_data_classification
                asset.save(update_fields=['discovered_at', 'data_classification'])
            return asset, created
        except Asset.MultipleObjectsReturned:
            asset = Asset.objects.filter(**lookup).first()
            for key, value in defaults.items():
                setattr(asset, key, value)
            asset.save()
            return asset, False
