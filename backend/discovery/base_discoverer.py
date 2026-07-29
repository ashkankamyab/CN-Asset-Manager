import logging
from abc import ABC, abstractmethod

from django.utils import timezone

from accounts.models import CloudAccount
from assets.models import Asset

logger = logging.getLogger(__name__)

# Services whose outage causes direct business impact when running in production.
# In PROD these are bumped from HIGH to CRITICAL. In other environments they
# follow the environment's baseline.
PROD_CRITICAL_SERVICES = frozenset({
    # Databases
    'RDS', 'ELASTICACHE', 'OPENSEARCH',
    'SQL_DATABASE', 'COSMOS_DB', 'REDIS_CACHE',
    # Streaming / messaging
    'MSK', 'EVENT_HUB',
    # Auth
    'COGNITO',
})


def default_criticality(environment: str, service_type: str) -> str:
    """Default criticality for a newly discovered asset based on its account's
    environment and the service type. Only applied at first discovery; manual
    overrides in the UI are preserved on rediscovery.
    """
    env = (environment or '').upper()
    if env == CloudAccount.Environment.PRODUCTION:
        if service_type in PROD_CRITICAL_SERVICES:
            return Asset.Criticality.CRITICAL
        return Asset.Criticality.HIGH
    if env == CloudAccount.Environment.DEVELOPMENT:
        return Asset.Criticality.LOW
    # STAGING and SHARED both default to MEDIUM.
    return Asset.Criticality.MEDIUM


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

        service_type = resource_dict.get('service_type', '')
        defaults = {
            'name': resource_dict.get('name', ''),
            'asset_type': resource_dict.get('asset_type', 'AWS_SERVICE'),
            'cloud_provider': account.cloud_provider,
            'cloud_account': account,
            'cloud_region': region,
            'cloud_resource_id': resource_id,
            'cloud_resource_identifier': identifier,
            'service_type': service_type,
            'status': resource_dict.get('status', 'UNKNOWN'),
            'metadata': resource_dict.get('metadata', {}),
            'ip_addresses': resource_dict.get('ip_addresses', []),
            'dns_names': resource_dict.get('dns_names', []),
            'url': resource_dict.get('url', ''),
            'tags': resource_dict.get('tags', {}),
            'last_seen_at': now,
        }
        # Applied only on first discovery — preserves any manual criticality /
        # classification change the user has made through the UI on rediscovery.
        create_defaults = {
            **defaults,
            'criticality': default_criticality(account.environment, service_type),
            'data_classification': account.default_data_classification,
            'discovered_at': now,
        }

        try:
            asset, created = Asset.objects.update_or_create(
                defaults=defaults,
                create_defaults=create_defaults,
                **lookup,
            )
            return asset, created
        except Asset.MultipleObjectsReturned:
            asset = Asset.objects.filter(**lookup).first()
            for key, value in defaults.items():
                setattr(asset, key, value)
            asset.save()
            return asset, False
