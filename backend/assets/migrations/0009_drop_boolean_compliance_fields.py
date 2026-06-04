"""Drop the four boolean compliance fields; Data Classification is the sole compliance signal."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('assets', '0008_update_data_classification'),
    ]

    operations = [
        migrations.RemoveField(model_name='asset', name='gdpr_relevant'),
        migrations.RemoveField(model_name='asset', name='contains_personal_data'),
        migrations.RemoveField(model_name='asset', name='backup_enabled'),
        migrations.RemoveField(model_name='asset', name='monitoring_enabled'),
    ]
