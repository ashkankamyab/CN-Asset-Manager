"""Fetch per-subscription costs from Azure Cost Management."""
import logging
from datetime import date, datetime, timedelta, timezone as tz
from decimal import Decimal

from django.utils import timezone

from .base import BaseCostProvider

logger = logging.getLogger(__name__)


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
        """Query Azure Cost Management for total cost in a time period."""
        from azure.mgmt.costmanagement.models import (
            QueryDefinition, QueryTimePeriod, QueryDataset,
            QueryAggregation, TimeframeType, ExportType, GranularityType,
        )

        try:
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
            result = client.query.usage(scope=scope, parameters=query)
            rows = result.rows or []
            if rows:
                # Daily granularity returns one row per day — sum them
                total = sum(Decimal(str(row[0])) for row in rows)
                return total
            return Decimal('0')
        except Exception as e:
            logger.error(f"Azure cost query failed for {scope}: {e}")
            return None
