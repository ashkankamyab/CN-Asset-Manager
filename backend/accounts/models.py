import uuid

from django.db import models


class CloudAccount(models.Model):
    class CloudProvider(models.TextChoices):
        AWS = 'AWS', 'Amazon Web Services'
        AZURE = 'AZURE', 'Microsoft Azure'

    class AccountType(models.TextChoices):
        MANAGEMENT = 'MANAGEMENT', 'Management Account'
        MEMBER = 'MEMBER', 'Member Account'

    class Environment(models.TextChoices):
        PRODUCTION = 'PRODUCTION', 'Production'
        STAGING = 'STAGING', 'Staging'
        DEVELOPMENT = 'DEVELOPMENT', 'Development'
        SHARED = 'SHARED', 'Shared Services'

    # Mirrors assets.Asset.DataClassification — duplicated here to avoid a
    # cross-app import at model-load time.
    class DataClassification(models.TextChoices):
        CONFIDENTIAL = 'CONFIDENTIAL', 'Confidential'
        RESTRICTED_EXTERNAL = 'RESTRICTED_EXTERNAL', 'Restricted External'
        INTERNAL = 'INTERNAL', 'Internal'
        PUBLIC = 'PUBLIC', 'Public'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cloud_provider = models.CharField(
        max_length=10, choices=CloudProvider.choices, default=CloudProvider.AWS
    )
    account_identifier = models.CharField(
        max_length=128, unique=True,
        help_text='AWS 12-digit account ID or Azure subscription UUID',
    )
    account_name = models.CharField(max_length=255)
    account_type = models.CharField(max_length=10, choices=AccountType.choices, default=AccountType.MEMBER)
    environment = models.CharField(max_length=20, choices=Environment.choices, default=Environment.DEVELOPMENT)
    default_data_classification = models.CharField(
        max_length=25,
        choices=DataClassification.choices,
        default=DataClassification.INTERNAL,
        help_text='Applied to newly-discovered assets on first sight. Later manual edits are preserved.',
    )

    credentials = models.JSONField(
        default=dict, blank=True,
        help_text='Provider-specific credentials (e.g. AWS keys, Azure service principal)',
    )

    management_account = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='member_accounts',
        limit_choices_to={'account_type': 'MANAGEMENT'},
        help_text='Management account used to assume role into this member account',
    )
    discovery_regions = models.JSONField(
        default=list, blank=True,
        help_text='Regions to scan during discovery. Empty = global default.',
    )
    is_active = models.BooleanField(default=True)
    last_discovery_at = models.DateTimeField(null=True, blank=True)

    # Cost tracking
    estimated_monthly_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text='Current month estimated cost (USD)',
    )
    previous_month_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        help_text='Previous month total cost (USD)',
    )
    cost_updated_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['account_name']
        verbose_name = 'Cloud Account'
        verbose_name_plural = 'Cloud Accounts'

    def __str__(self):
        return f'{self.account_name} ({self.account_identifier})'

    def get_credential(self, key, default=''):
        return self.credentials.get(key, default)
