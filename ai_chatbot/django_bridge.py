import os

import django


def setup_django() -> None:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cinema_project.settings')
    django.setup()
