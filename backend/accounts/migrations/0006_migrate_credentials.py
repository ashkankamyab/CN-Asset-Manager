"""Populate credentials JSON from old AWS-specific columns."""
from django.db import migrations


def migrate_credentials_forward(apps, schema_editor):
    CloudAccount = apps.get_model('accounts', 'CloudAccount')
    for account in CloudAccount.objects.all():
        account.cloud_provider = 'AWS'
        account.credentials = {
            'aws_access_key_id': account.aws_access_key_id or '',
            'aws_secret_access_key': account.aws_secret_access_key or '',
            'organization_role_name': account.organization_role_name or 'OrganizationAccountAccessRole',
        }
        account.save(update_fields=['cloud_provider', 'credentials'])


def migrate_credentials_reverse(apps, schema_editor):
    CloudAccount = apps.get_model('accounts', 'CloudAccount')
    for account in CloudAccount.objects.all():
        creds = account.credentials or {}
        account.aws_access_key_id = creds.get('aws_access_key_id', '')
        account.aws_secret_access_key = creds.get('aws_secret_access_key', '')
        account.organization_role_name = creds.get(
            'organization_role_name', 'OrganizationAccountAccessRole'
        )
        account.save(update_fields=[
            'aws_access_key_id', 'aws_secret_access_key', 'organization_role_name',
        ])


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_rename_to_cloudaccount'),
    ]

    operations = [
        migrations.RunPython(migrate_credentials_forward, migrate_credentials_reverse),
    ]
