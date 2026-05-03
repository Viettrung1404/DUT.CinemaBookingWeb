"""
Create 10 sample Vietnamese users with password 123456

Usage:
  python manage.py create_sample_users
  python manage.py create_sample_users --dry-run
"""

from django.core.management.base import BaseCommand
from accounts.models import CustomUser


VIETNAMESE_NAMES = [
    {
        'username': 'nguyenvana',
        'first_name': 'Văn',
        'last_name': 'Nguyễn',
        'email': 'nguyenvana@example.com',
    },
    {
        'username': 'tranvanb',
        'first_name': 'Văn',
        'last_name': 'Trần',
        'email': 'tranvanb@example.com',
    },
    {
        'username': 'phamthic',
        'first_name': 'Thị',
        'last_name': 'Phạm',
        'email': 'phamthic@example.com',
    },
    {
        'username': 'hothanhd',
        'first_name': 'Thành',
        'last_name': 'Hồ',
        'email': 'hothanhd@example.com',
    },
    {
        'username': 'lequoce',
        'first_name': 'Quốc',
        'last_name': 'Lê',
        'email': 'lequoce@example.com',
    },
    {
        'username': 'buimyf',
        'first_name': 'Mỹ',
        'last_name': 'Bùi',
        'email': 'buimyf@example.com',
    },
    {
        'username': 'voducanh',
        'first_name': 'Đức',
        'last_name': 'Võ',
        'email': 'voducanh@example.com',
    },
    {
        'username': 'dinh_linh_i',
        'first_name': 'Linh',
        'last_name': 'Đinh',
        'email': 'dinhlinhi@example.com',
    },
    {
        'username': 'ngothuoj',
        'first_name': 'Thu',
        'last_name': 'Ngô',
        'email': 'ngothuoj@example.com',
    },
    {
        'username': 'trungthaik',
        'first_name': 'Thái',
        'last_name': 'Trương',
        'email': 'trungthaik@example.com',
    },
]

PASSWORD = '123456'


class Command(BaseCommand):
    help = 'Create 10 sample Vietnamese users with password 123456'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview without creating users'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        created_count = 0
        skipped_count = 0

        self.stdout.write(self.style.SUCCESS('[USERS] Tạo 10 user mẫu tiếng Việt...\n'))

        for user_data in VIETNAMESE_NAMES:
            username = user_data['username']
            email = user_data['email']
            first_name = user_data['first_name']
            last_name = user_data['last_name']

            # Check if user already exists
            if CustomUser.objects.filter(username=username).exists():
                self.stdout.write(f'   [skip] {username} đã tồn tại, bỏ qua')
                skipped_count += 1
                continue

            if dry_run:
                self.stdout.write(
                    f'   [preview] Sẽ tạo: {first_name} {last_name} ({email})'
                )
                created_count += 1
            else:
                user = CustomUser.objects.create_user(
                    username=username,
                    email=email,
                    password=PASSWORD,
                    first_name=first_name,
                    last_name=last_name,
                    role=CustomUser.Role.CUSTOMER,
                )
                self.stdout.write(f'   [ok] Tạo: {user.get_full_name()} ({email})')
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'\n[DONE] Hoàn tất! Tạo: {created_count}, Bỏ qua: {skipped_count}\n'
            )
        )
