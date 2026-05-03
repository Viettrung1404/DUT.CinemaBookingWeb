"""
Generate random movie reviews and comments for all users in the database

Usage:
  python manage.py generate_reviews
  python manage.py generate_reviews --dry-run
  python manage.py generate_reviews --delete-first
"""

import random
from django.utils import timezone
from django.core.management.base import BaseCommand, CommandError
from accounts.models import CustomUser
from cinema.models import Movie, MovieReview


REVIEW_COMMENTS = [
    'Phim hay lắm, rất đáng xem!',
    'Cốt truyện hấp dẫn, nhân vật tốt.',
    'Diễn xuất tuyệt vời, đặc biệt là vai chính.',
    'Âm thanh và hình ảnh rất sắc nét.',
    'Bộ phim không ngoài mong đợi của tôi.',
    'Kết thúc hơi vội vàng, nhưng tổng thể tốt.',
    'Xứng đáng được xem lại nhiều lần.',
    'Quá hay! Muốn xem tiếp phần tiếp theo.',
    'Không phải là kiệt tác nhưng cũng đủ để giải trí.',
    'Bộ phim khiến tôi cười nhiều lần.',
    'Nội dung sâu sắc, gây suy tư.',
    'Tác phẩm đáng nhớ với những cảnh quay ấn tượng.',
    'Các diễn viên có chemistry tốt.',
    'Nhạc phim rất hay, bắt tai.',
    'Một bộ phim hay không thể bỏ lỡ.',
    'Rất thích cách quay phim, rất có style.',
    'Phim này khá hay, tuy chưa hoàn hảo.',
    'Cảnh quay đẹp, kịch bản tốt.',
    'Thích phim lắm, nên xem ngay!',
    'Không hối tiếc khi xem bộ phim này.',
    'Một bộ phim hay và ý nghĩa.',
    'Rất thích, sẽ giới thiệu cho bạn bè.',
    'Khá tốt, đặc biệt phần cuối.',
    'Bộ phim hài hước và cảm động.',
    'Xem xong cảm thấy rất hạnh phúc.',
]


class Command(BaseCommand):
    help = 'Generate reviews for specific movies (all users review those movies)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--ids',
            type=str,
            help='Comma-separated movie IDs (e.g. 1,2,3)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview without creating reviews'
        )
        parser.add_argument(
            '--delete-first',
            action='store_true',
            help='Delete all existing reviews before generating new ones'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        delete_first = options['delete_first']
        ids = options.get('ids')

        if not ids:
            raise CommandError('Bạn phải truyền --ids (vd: --ids=1,2,3)')

        try:
            movie_ids = [int(i.strip()) for i in ids.split(',')]
        except ValueError:
            raise CommandError('IDs phải là số nguyên, ví dụ: --ids=1,2,3')

        users = list(CustomUser.objects.filter(role=CustomUser.Role.CUSTOMER))
        if not users:
            self.stdout.write(self.style.WARNING('Không có user'))
            return

        movies = list(Movie.objects.filter(id__in=movie_ids, is_active=True))
        if not movies:
            self.stdout.write(self.style.WARNING('Không tìm thấy phim hợp lệ'))
            return

        self.stdout.write(
            self.style.SUCCESS(
                f'Tạo review cho {len(users)} user trên {len(movies)} phim'
            )
        )

        if delete_first:
            if dry_run:
                count = MovieReview.objects.count()
                self.stdout.write(f'[preview] Sẽ xóa {count} review')
            else:
                count = MovieReview.objects.count()
                MovieReview.objects.all().delete()
                self.stdout.write(f'[ok] Đã xóa {count} review')

        created_count = 0
        skipped_count = 0

        # 🔥 CORE LOGIC: mỗi phim -> tất cả user
        for movie in movies:
            for user in users:
                if MovieReview.objects.filter(user=user, movie=movie).exists():
                    skipped_count += 1
                    continue

                rating = random.randint(1, 5)
                comment = random.choice(REVIEW_COMMENTS)

                if dry_run:
                    self.stdout.write(
                        f'[preview] {user.username} → {movie.title}: {rating}* "{comment}"'
                    )
                    created_count += 1
                else:
                    try:
                        MovieReview.objects.create(
                            user=user,
                            movie=movie,
                            rating=rating,
                            comment=comment,
                        )
                        created_count += 1
                    except Exception as e:
                        self.stdout.write(
                            self.style.ERROR(
                                f'Lỗi {user.username} → {movie.title}: {str(e)}'
                            )
                        )
                        skipped_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'\nDONE! Tạo: {created_count}, Bỏ qua: {skipped_count}'
            )
        )
