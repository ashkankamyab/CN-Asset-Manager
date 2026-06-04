"""Add default_data_classification to CloudAccount."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0007_remove_old_credential_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='cloudaccount',
            name='default_data_classification',
            field=models.CharField(
                choices=[
                    ('CONFIDENTIAL', 'Confidential'),
                    ('RESTRICTED_EXTERNAL', 'Restricted External'),
                    ('INTERNAL', 'Internal'),
                    ('PUBLIC', 'Public'),
                ],
                default='INTERNAL',
                help_text='Applied to newly-discovered assets on first sight. Later manual edits are preserved.',
                max_length=25,
            ),
        ),
    ]
