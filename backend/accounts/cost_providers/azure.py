"""Fetch per-subscription costs from Azure Cost Management."""
import logging
import time
from datetime import date, datetime, timedelta, timezone as tz
from decimal import Decimal

from django.utils import timezone

from .base import BaseCostProvider

logger = logging.getLogger(__name__)

# Azure Cost Management allows roughly 1 QPS per client; we space queries to stay under.
INTER_QUERY_DELAY_SECONDS = 2
MAX_RETRIES = 4


class AzureCostProvider(BaseCostProvider):

    def refresh_costs(self, accounts) -> dict:
        from azure.identity import ClientSecretCredential
        from azure.mgmt.costmanagement import CostManagementClient
        from azure.mgmt.costmanagement.models import (
            QueryDefinition, QueryTimePeriod, QueryDataset,
            QueryAggregation, TimeframeType, ExportType, GranularityType,
        )

        now = timezone.now()
        today = date.today()
        current_month_start = today.replace(day=1)
        prev_month_end = current_month_start - timedelta(days=1)
        prev_month_start = prev_month_end.replace(day=1)

        updated = 0
        for account in accounts:
            creds = account.credentials
            try:
                credential = ClientSecretCredential(
                    tenant_id=creds.get('tenant_id', ''),
                    client_id=creds.get('client_id', ''),
                    client_secret=creds.get('client_secret', ''),
                )
                subscription_id = creds.get('subscription_id', account.account_identifier)
                client = CostManagementClient(credential)
                scope = f'/subscriptions/{subscription_id}'

                current_cost = self._query_cost(
                    client, scope,
                    datetime(current_month_start.year, current_month_start.month, current_month_start.day, tzinfo=tz.utc),
                    datetime(today.year, today.month, today.day, 23, 59, 59, tzinfo=tz.utc),
                )
                time.sleep(INTER_QUERY_DELAY_SECONDS)
                previous_cost = self._query_cost(
                    client, scope,
                    datetime(prev_month_start.year, prev_month_start.month, prev_month_start.day, tzinfo=tz.utc),
                    datetime(prev_month_end.year, prev_month_end.month, prev_month_end.day, 23, 59, 59, tzinfo=tz.utc),
                )

                account.estimated_monthly_cost = current_cost
                account.previous_month_cost = previous_cost
                account.cost_updated_at = now
                account.save(update_fields=[
                    'estimated_monthly_cost', 'previous_month_cost', 'cost_updated_at',
                ])
                updated += 1

            except Exception as e:
                logger.error(f"Azure cost refresh failed for {account.account_identifier}: {e}")

        logger.info('Azure: Updated costs for %d accounts', updated)
        return {'updated': updated}

    def _query_cost(self, client, scope, start, end):
        """Query Azure Cost Management for total cost in a time period.

        Cost Management throttles aggressively (~1 QPS per client). On 429 we
        honor the Retry-After hint and back off; the SDK does not retry 429
        for this resource by default.
        """
        from azure.core.exceptions import HttpResponseError
        from azure.mgmt.costmanagement.models import (
            QueryDefinition, QueryTimePeriod, QueryDataset,
            QueryAggregation, TimeframeType, ExportType, GranularityType,
        )

        query = QueryDefinition(
            type=ExportType.ACTUAL_COST,
            timeframe=TimeframeType.CUSTOM,
            time_period=QueryTimePeriod(from_property=start, to=end),
            dataset=QueryDataset(
                granularity=GranularityType.DAILY,
                aggregation={
                    'totalCost': QueryAggregation(
                        name='Cost',
                        function='Sum',
                    ),
                },
            ),
        )

        for attempt in range(MAX_RETRIES):
            try:
                result = client.query.usage(scope=scope, parameters=query)
                rows = result.rows or []
                if rows:
                    return sum(Decimal(str(row[0])) for row in rows)
                return Decimal('0')
            except HttpResponseError as e:
                if e.status_code == 429 and attempt < MAX_RETRIES - 1:
                    delay = self._retry_after_seconds(e, attempt)
                    logger.warning(
                        "Azure cost 429 for %s (attempt %d/%d) — retrying in %ds",
                        scope, attempt + 1, MAX_RETRIES, delay,
                    )
                    time.sleep(delay)
                    continue
                logger.error(f"Azure cost query failed for {scope}: {e}")
                return None
            except Exception as e:
                logger.error(f"Azure cost query failed for {scope}: {e}")
                return None
        return None

    @staticmethod
    def _retry_after_seconds(error, attempt):
        headers = getattr(getattr(error, 'response', None), 'headers', {}) or {}
        for key in (
            'x-ms-ratelimit-microsoft.costmanagement-clienttype-retry-after',
            'Retry-After',
            'retry-after',
        ):
            val = headers.get(key)
            if val:
                try:
                    return max(int(float(val)), 1)
                except (TypeError, ValueError):
                    pass
        return min(2 ** (attempt + 2), 30)
