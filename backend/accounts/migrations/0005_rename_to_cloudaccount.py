"""Rename AWSAccount to CloudAccount, add cloud_provider and credentials fields."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0004_awsaccount_discovery_regions'),
        ('assets', '0005_alter_assetrelationship_unique_together_and_more'),
    ]

    operations = [
        migrations.RenameModel(
            old_name='AWSAccount',
            new_name='CloudAccount',
        ),
        migrations.AddField(
            model_name='cloudaccount',
            name='cloud_provider',
            field=models.CharField(
                choices=[('AWS', 'Amazon Web Services'), ('AZURE', 'Microsoft Azure')],
                default='AWS',
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name='cloudaccount',
            name='credentials',
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text='Provider-specific credentials (e.g. AWS keys, Azure service principal)',
            ),
        ),
        migrations.RenameField(
            model_name='cloudaccount',
            old_name='account_id',
            new_name='account_identifier',
        ),
        migrations.AlterField(
            model_name='cloudaccount',
            name='account_identifier',
            field=models.CharField(
                help_text='AWS 12-digit account ID or Azure subscription UUID',
                max_length=128,
                unique=True,
            ),
        ),
        migrations.AlterModelOptions(
            name='cloudaccount',
            options={
                'ordering': ['account_name'],
                'verbose_name': 'Cloud Account',
                'verbose_name_plural': 'Cloud Accounts',
            },
        ),
    ]
