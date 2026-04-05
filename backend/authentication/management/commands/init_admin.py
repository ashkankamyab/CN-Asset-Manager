import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from authentication.models import UserProfile

User = get_user_model()

DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "ChangeMe!"
DEFAULT_EMAIL = "admin@example.com"


class Command(BaseCommand):
    help = (
        "Create the initial superadmin user if no superadmin exists yet. "
        "Reads credentials from ADMIN_USERNAME, ADMIN_PASSWORD, and ADMIN_EMAIL "
        "environment variables. Skips if a superadmin already exists."
    )

    def handle(self, *args, **options):
        if UserProfile.objects.filter(role=UserProfile.Role.SUPERADMIN).exists():
            self.stdout.write("Superadmin already exists, skipping.")
            return

        username = os.environ.get("ADMIN_USERNAME", DEFAULT_USERNAME)
        password = os.environ.get("ADMIN_PASSWORD", DEFAULT_PASSWORD)
        email = os.environ.get("ADMIN_EMAIL", DEFAULT_EMAIL)

        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        UserProfile.objects.update_or_create(
            user=user,
            defaults={
                "role": UserProfile.Role.SUPERADMIN,
                "is_superadmin": True,
                "auth_source": UserProfile.AuthSource.LOCAL,
            },
        )
        self.stdout.write(self.style.SUCCESS(
            f'Created superadmin "{username}" (change password after first login)'
        ))
