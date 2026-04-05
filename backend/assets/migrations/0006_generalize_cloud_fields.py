"""Rename AWS-specific fields to cloud-generic names and add cloud_provider."""
from django.db import migrations, models
import django.db.models.deletion


def set_cloud_provider_forward(apps, schema_editor):
    Asset = apps.get_model('assets', 'Asset')
    Asset.objects.filter(asset_type='AWS_SERVICE').update(cloud_provider='AWS')


def set_cloud_provider_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('assets', '0005_alter_assetrelationship_unique_together_and_more'),
        ('accounts', '0007_remove_old_credential_fields'),
    ]

    operations = [
        # Rename Asset fields
        migrations.RenameField(
            model_name='asset',
            old_name='aws_account',
            new_name='cloud_account',
        ),
        migrations.RenameField(
            model_name='asset',
            old_name='aws_region',
            new_name='cloud_region',
        ),
        migrations.RenameField(
            model_name='asset',
            old_name='aws_resource_id',
            new_name='cloud_resource_id',
        ),
        migrations.RenameField(
            model_name='asset',
            old_name='aws_resource_arn',
            new_name='cloud_resource_identifier',
        ),
        migrations.AlterField(
            model_name='asset',
            name='cloud_resource_identifier',
            field=models.CharField(
                blank=True, default='', max_length=1024,
                help_text='AWS ARN or Azure resource ID',
            ),
        ),
        migrations.RenameField(
            model_name='asset',
            old_name='aws_service_type',
            new_name='service_type',
        ),
        migrations.AlterField(
            model_name='asset',
            name='service_type',
            field=models.CharField(
                blank=True, default='', max_length=20,
                choices=[
                    ('EC2', 'EC2'), ('EKS', 'EKS'), ('RDS', 'RDS'),
                    ('ELASTICACHE', 'ElastiCache'), ('ALB', 'ALB'), ('NLB', 'NLB'),
                    ('VPC', 'VPC'), ('LAMBDA', 'Lambda'), ('ECR', 'ECR'),
                    ('COGNITO', 'Cognito'), ('OPENSEARCH', 'OpenSearch'), ('S3', 'S3'),
                    ('IAM', 'IAM'), ('SNS', 'SNS'), ('SQS', 'SQS'), ('MSK', 'MSK'),
                    ('CLOUDFRONT', 'CloudFront'), ('ROUTE53', 'Route53'), ('ACM', 'ACM'),
                    ('SECRETSMANAGER', 'Secrets Manager'),
                    ('VM', 'Virtual Machine'), ('AKS', 'AKS'),
                    ('SQL_DATABASE', 'SQL Database'), ('COSMOS_DB', 'Cosmos DB'),
                    ('APP_SERVICE', 'App Service'), ('FUNCTIONS', 'Azure Functions'),
                    ('STORAGE_ACCOUNT', 'Storage Account'), ('VNET', 'Virtual Network'),
                    ('LOAD_BALANCER', 'Load Balancer'), ('APP_GATEWAY', 'Application Gateway'),
                    ('CONTAINER_REGISTRY', 'Container Registry'), ('KEY_VAULT', 'Key Vault'),
                    ('REDIS_CACHE', 'Redis Cache'), ('SERVICE_BUS', 'Service Bus'),
                    ('EVENT_HUB', 'Event Hub'),
                    ('OTHER', 'Other'),
                ],
            ),
        ),
        # Add cloud_provider to Asset
        migrations.AddField(
            model_name='asset',
            name='cloud_provider',
            field=models.CharField(
                blank=True, default='', max_length=10,
                help_text='AWS, AZURE, etc.',
            ),
        ),
        # Add AZURE_SERVICE to asset_type choices
        migrations.AlterField(
            model_name='asset',
            name='asset_type',
            field=models.CharField(
                choices=[
                    ('AWS_SERVICE', 'AWS Service'), ('AZURE_SERVICE', 'Azure Service'),
                    ('SELF_HOSTED', 'Self Hosted'), ('SAAS', 'SaaS'),
                    ('ON_PREMISE', 'On Premise'),
                ],
                default='AWS_SERVICE', max_length=20,
            ),
        ),
        # Rename DiscoveryJob FK
        migrations.RenameField(
            model_name='discoveryjob',
            old_name='aws_account',
            new_name='cloud_account',
        ),
        # Data migration: set cloud_provider on existing assets
        migrations.RunPython(set_cloud_provider_forward, set_cloud_provider_reverse),
        # Remove old indexes and add new ones
        migrations.AddIndex(
            model_name='asset',
            index=models.Index(fields=['cloud_resource_identifier'], name='assets_asse_cloud_r_idx'),
        ),
        migrations.AddIndex(
            model_name='asset',
            index=models.Index(fields=['cloud_account', 'cloud_region', 'cloud_resource_id'], name='assets_asse_cloud_a_idx'),
        ),
        migrations.AddIndex(
            model_name='asset',
            index=models.Index(fields=['service_type'], name='assets_asse_service_idx'),
        ),
        migrations.AddIndex(
            model_name='asset',
            index=models.Index(fields=['cloud_provider'], name='assets_asse_cloud_p_idx'),
        ),
    ]
