"""Remove old AWS-specific credential columns now that data is in credentials JSON."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0006_migrate_credentials'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='cloudaccount',
            name='aws_access_key_id',
        ),
        migrations.RemoveField(
            model_name='cloudaccount',
            name='aws_secret_access_key',
        ),
        migrations.RemoveField(
            model_name='cloudaccount',
            name='organization_role_name',
        ),
    ]
