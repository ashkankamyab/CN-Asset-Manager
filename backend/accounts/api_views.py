import boto3
from botocore.config import Config
from django.db.models import Count, Q
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import CloudAccount
from .serializers import CloudAccountSerializer


class CloudAccountViewSet(viewsets.ModelViewSet):
    serializer_class = CloudAccountSerializer
    search_fields = ['account_name', 'account_identifier']
    ordering_fields = ['account_name', 'account_identifier', 'environment', 'created_at']
    ordering = ['account_name']

    def get_queryset(self):
        return CloudAccount.objects.annotate(
            asset_count=Count(
                'assets',
                filter=Q(assets__status__in=['ACTIVE', 'UNKNOWN']),
            )
        )

    @action(detail=False, methods=['post'])
    def refresh_costs(self, request):
        from discovery.celery_tasks import refresh_costs_task

        refresh_costs_task.delay()
        return Response(
            {'status': 'Cost refresh queued.'},
            status=status.HTTP_202_ACCEPTED,
        )

    @action(detail=True, methods=['post'])
    def test_connection(self, request, pk=None):
        account = self.get_object()
        try:
            if account.cloud_provider == CloudAccount.CloudProvider.AWS:
                self._test_aws_connection(account)
            elif account.cloud_provider == CloudAccount.CloudProvider.AZURE:
                self._test_azure_connection(account)
            else:
                return Response(
                    {'success': False, 'message': f'Unknown provider: {account.cloud_provider}'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return Response({'success': True, 'message': 'Connection successful!'})
        except Exception as e:
            return Response(
                {'success': False, 'message': str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def _test_aws_connection(self, account):
        key = account.get_credential('aws_access_key_id')
        secret = account.get_credential('aws_secret_access_key')

        def _build_session(acct):
            k = acct.get_credential('aws_access_key_id')
            s = acct.get_credential('aws_secret_access_key')
            if k and s:
                return boto3.Session(aws_access_key_id=k, aws_secret_access_key=s)
            return boto3.Session()

        if account.account_type == CloudAccount.AccountType.MEMBER:
            mgmt = account.management_account
            session = _build_session(mgmt) if mgmt else boto3.Session()
            sts = session.client('sts', config=Config(connect_timeout=5, read_timeout=10))
            role_name = account.get_credential(
                'organization_role_name', 'OrganizationAccountAccessRole'
            )
            role_arn = f"arn:aws:iam::{account.account_identifier}:role/{role_name}"
            sts.assume_role(
                RoleArn=role_arn,
                RoleSessionName='ConnectionTest',
                DurationSeconds=900,
            )
        else:
            session = _build_session(account)
            sts = session.client('sts', config=Config(connect_timeout=5, read_timeout=10))
            sts.get_caller_identity()

    def _test_azure_connection(self, account):
        from azure.identity import ClientSecretCredential
        from azure.mgmt.resource import ResourceManagementClient

        creds = account.credentials
        credential = ClientSecretCredential(
            tenant_id=creds.get('tenant_id', ''),
            client_id=creds.get('client_id', ''),
            client_secret=creds.get('client_secret', ''),
        )
        client = ResourceManagementClient(
            credential, creds.get('subscription_id', account.account_identifier)
        )
        # List resource groups to test connectivity
        list(client.resource_groups.list())
