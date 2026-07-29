"""Replace STRICTLY_CONFIDENTIAL with RESTRICTED_EXTERNAL in DataClassification."""
from django.db import migrations, models


def migrate_strictly_confidential(apps, schema_editor):
    Asset = apps.get_model('assets', 'Asset')
    Asset.objects.filter(data_classification='STRICTLY_CONFIDENTIAL').update(
        data_classification='RESTRICTED_EXTERNAL'
    )


def reverse_to_strictly_confidential(apps, schema_editor):
    Asset = apps.get_model('assets', 'Asset')
    Asset.objects.filter(data_classification='RESTRICTED_EXTERNAL').update(
        data_classification='STRICTLY_CONFIDENTIAL'
    )


class Migration(migrations.Migration):

    dependencies = [
        ('assets', '0007_add_entra_service_types'),
    ]

    operations = [
        migrations.RunPython(
            migrate_strictly_confidential,
            reverse_code=reverse_to_strictly_confidential,
        ),
        migrations.AlterField(
            model_name='asset',
            name='data_classification',
            field=models.CharField(
                choices=[
                    ('CONFIDENTIAL', 'Confidential'),
                    ('RESTRICTED_EXTERNAL', 'Restricted External'),
                    ('INTERNAL', 'Internal'),
                    ('PUBLIC', 'Public'),
                ],
                default='INTERNAL',
                max_length=25,
            ),
        ),
    ]
