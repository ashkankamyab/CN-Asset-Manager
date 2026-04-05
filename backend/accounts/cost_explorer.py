"""Refresh costs across all cloud providers."""
import logging

from accounts.models import CloudAccount

logger = logging.getLogger(__name__)


def refresh_account_costs():
    """Fetch current-month and previous-month costs for all active accounts."""
    from accounts.cost_providers.aws import AWSCostProvider
    from accounts.cost_providers.azure import AzureCostProvider

    providers = {
        'AWS': AWSCostProvider(),
        'AZURE': AzureCostProvider(),
    }
    results = {}
    for provider_key, provider in providers.items():
        accounts = CloudAccount.objects.filter(
            cloud_provider=provider_key, is_active=True
        )
        if accounts.exists():
            try:
                results[provider_key] = provider.refresh_costs(accounts)
            except Exception as e:
                logger.error(f"Cost refresh failed for {provider_key}: {e}")
                results[provider_key] = {'error': str(e)}

    return results
