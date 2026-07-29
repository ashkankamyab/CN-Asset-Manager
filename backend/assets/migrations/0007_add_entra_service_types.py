"""Add Entra ID service types (ENTRA_APP, ENTRA_SP, ENTRA_MANAGED_ID)."""
from django.db import migrations, models


ALL_SERVICE_TYPE_CHOICES = [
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
    ('ENTRA_APP', 'App Registration'), ('ENTRA_SP', 'Service Principal'),
    ('ENTRA_MANAGED_ID', 'Managed Identity'),
    ('OTHER', 'Other'),
]


class Migration(migrations.Migration):

    dependencies = [
        ('assets', '0006_generalize_cloud_fields'),
    ]

    operations = [
        migrations.AlterField(
            model_name='asset',
            name='service_type',
            field=models.CharField(
                blank=True, default='', max_length=20,
                choices=ALL_SERVICE_TYPE_CHOICES,
            ),
        ),
    ]
