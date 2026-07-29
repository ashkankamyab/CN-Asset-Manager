import re

from rest_framework import serializers

from .models import CloudAccount

UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)


class CloudAccountSerializer(serializers.ModelSerializer):
    asset_count = serializers.IntegerField(read_only=True, default=0)
    account_type_display = serializers.CharField(
        source='get_account_type_display', read_only=True
    )
    environment_display = serializers.CharField(
        source='get_environment_display', read_only=True
    )
    cloud_provider_display = serializers.CharField(
        source='get_cloud_provider_display', read_only=True
    )
    management_account_name = serializers.CharField(
        source='management_account.account_name', read_only=True, default=''
    )
    default_data_classification_display = serializers.CharField(
        source='get_default_data_classification_display', read_only=True
    )

    class Meta:
        model = CloudAccount
        fields = [
            'id', 'cloud_provider', 'cloud_provider_display',
            'account_identifier', 'account_name', 'account_type',
            'account_type_display', 'environment', 'environment_display',
            'credentials', 'is_active', 'last_discovery_at',
            'created_at', 'updated_at', 'asset_count',
            'management_account', 'management_account_name',
            'discovery_regions',
            'default_data_classification', 'default_data_classification_display',
            'estimated_monthly_cost', 'previous_month_cost', 'cost_updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate(self, attrs):
        provider = attrs.get('cloud_provider', getattr(self.instance, 'cloud_provider', None))
        identifier = attrs.get('account_identifier', getattr(self.instance, 'account_identifier', None))

        if provider == 'AWS':
            if not identifier or len(identifier) != 12 or not identifier.isdigit():
                raise serializers.ValidationError(
                    {'account_identifier': 'AWS Account ID must be exactly 12 digits.'}
                )
        elif provider == 'AZURE':
            if not identifier or not UUID_RE.match(identifier):
                raise serializers.ValidationError(
                    {'account_identifier': 'Azure subscription ID must be a valid UUID.'}
                )

        account_type = attrs.get('account_type', getattr(self.instance, 'account_type', None))
        management_account = attrs.get('management_account', getattr(self.instance, 'management_account', None))
        if account_type == CloudAccount.AccountType.MANAGEMENT and management_account is not None:
            raise serializers.ValidationError({
                'management_account': 'A management account cannot have a parent management account.',
            })

        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        creds = ret.get('credentials', {})
        secret_keys = {'aws_secret_access_key', 'client_secret'}
        masked = {}
        for k, v in creds.items():
            masked[k] = '***' if k in secret_keys and v else v
        ret['credentials'] = masked
        return ret
