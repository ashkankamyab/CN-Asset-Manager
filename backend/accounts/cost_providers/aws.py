"""Fetch per-account costs from AWS Cost Explorer."""
import logging
from datetime import date, timedelta
from decimal import Decimal

import boto3
from botocore.config import Config
from django.utils import timezone

from .base import BaseCostProvider

logger = logging.getLogger(__name__)

BOTO_CONFIG = Config(
    retries={'max_attempts': 3, 'mode': 'adaptive'},
    connect_timeout=10,
    read_timeout=30,
)


class AWSCostProvider(BaseCostProvider):

    def _get_management_session(self, accounts):
        """Get a boto3 session from the first active management account."""
        mgmt = accounts.filter(account_type='MANAGEMENT').first()
        if not mgmt:
            raise RuntimeError('No active AWS management account configured.')
        key = mgmt.get_credential('aws_access_key_id')
        secret = mgmt.get_credential('aws_secret_access_key')
        if key and secret:
            return boto3.Session(aws_access_key_id=key, aws_secret_access_key=secret)
        return boto3.Session()

    def _fetch_costs(self, ce_client, start: str, end: str):
        costs = {}
        kwargs = {
            'TimePeriod': {'Start': start, 'End': end},
            'Granularity': 'MONTHLY',
            'Metrics': ['UnblendedCost'],
            'GroupBy': [{'Type': 'DIMENSION', 'Key': 'LINKED_ACCOUNT'}],
        }
        while True:
            resp = ce_client.get_cost_and_usage(**kwargs)
            for group_set in resp.get('ResultsByTime', []):
                for group in group_set.get('Groups', []):
                    acct_id = group['Keys'][0]
                    amount = Decimal(group['Metrics']['UnblendedCost']['Amount'])
                    costs[acct_id] = costs.get(acct_id, Decimal('0')) + amount
            token = resp.get('NextPageToken')
            if token:
                kwargs['NextPageToken'] = token
            else:
                break
        return costs

    def refresh_costs(self, accounts) -> dict:
        session = self._get_management_session(accounts)
        ce = session.client('ce', region_name='us-east-1', config=BOTO_CONFIG)

        today = date.today()
        current_month_start = today.replace(day=1)
        current_month_end = max(today, current_month_start + timedelta(days=1))
        prev_month_end = current_month_start
        prev_month_start = (prev_month_end - timedelta(days=1)).replace(day=1)

        logger.info('AWS: Fetching current month costs (%s to %s)',
                     current_month_start.isoformat(), current_month_end.isoformat())
        current_costs = self._fetch_costs(ce, current_month_start.isoformat(), current_month_end.isoformat())

        logger.info('AWS: Fetching previous month costs (%s to %s)',
                     prev_month_start.isoformat(), prev_month_end.isoformat())
        previous_costs = self._fetch_costs(ce, prev_month_start.isoformat(), prev_month_end.isoformat())

        now = timezone.now()
        updated = 0
        for account in accounts:
            cost = current_costs.get(account.account_identifier)
            prev = previous_costs.get(account.account_identifier)
            if cost is not None or current_costs:
                account.estimated_monthly_cost = cost
            if prev is not None or previous_costs:
                account.previous_month_cost = prev
            account.cost_updated_at = now
            account.save(update_fields=['estimated_monthly_cost', 'previous_month_cost', 'cost_updated_at'])
            updated += 1

        logger.info('AWS: Updated costs for %d accounts', updated)
        return {
            'updated': updated,
            'current_month': {k: str(v) for k, v in current_costs.items()},
            'previous_month': {k: str(v) for k, v in previous_costs.items()},
        }
