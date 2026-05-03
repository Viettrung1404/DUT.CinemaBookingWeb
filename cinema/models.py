"""
Cinema app models: Cinema, Hall, Seat, Movie, Showtime.
"""

import uuid
import re
from decimal import Decimal
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.text import slugify


YOUTUBE_VIDEO_ID_RE = re.compile(r'^[A-Za-z0-9_-]{11}$')


# ---------------------------------------------------------------------------
# CINEMA INFRASTRUCTURE
# ---------------------------------------------------------------------------

class Cinema(models.Model):
    """Đại diện cho một cụm rạp chiếu phim (VD: CinemaX Quận 1)."""

    name = models.CharField(_('Tên rạp'), max_length=200)
    address = models.TextField(_('Địa chỉ'))
    city = models.CharField(_('Thành phố'), max_length=100, default='Hồ Chí Minh')
    phone = models.CharField(_('Điện thoại'), max_length=15, blank=True)
    email = models.EmailField(_('Email'), blank=True)
    image = models.ImageField(_('Hình ảnh'), upload_to='cinemas/', null=True, blank=True)
    is_active = models.BooleanField(_('Hoạt động'), default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Cụm rạp')
        verbose_name_plural = _('Cụm rạp')
        ordering = ['name']

    def __str__(self):
        return self.name


class SeatCategory(models.Model):
    """Loại ghế: Thường, VIP, Sweetbox..."""

    class ModifierType(models.TextChoices):
        PERCENTAGE = 'PERCENTAGE', _('Phần trăm (%)')
        FIXED = 'FIXED', _('Số tiền cố định (VNĐ)')

    name = models.CharField(_('Tên loại ghế'), max_length=50, unique=True)
    price_modifier_type = models.CharField(
        _('Kiểu phụ thu'), max_length=10,
        choices=ModifierType.choices, default=ModifierType.FIXED
    )
    price_modifier_value = models.DecimalField(
        _('Giá trị phụ thu'), max_digits=10, decimal_places=2,
        default=Decimal('0.00'), validators=[MinValueValidator(Decimal('0.00'))]
    )
    color_code = models.CharField(_('Màu hiển thị'), max_length=7, default='#3B82F6')
    description = models.TextField(_('Mô tả'), blank=True)
    display_order = models.PositiveIntegerField(_('Thứ tự hiển thị'), default=0)
    is_active = models.BooleanField(_('Hoạt động'), default=True)

    class Meta:
        verbose_name = _('Loại ghế')
        verbose_name_plural = _('Loại ghế')
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name

    def calculate_surcharge(self, base_price: Decimal) -> Decimal:
        if self.price_modifier_type == self.ModifierType.PERCENTAGE:
            return base_price * (self.price_modifier_value / Decimal('100'))
        return self.price_modifier_value


class CinemaHall(models.Model):
    """Phòng chiếu thuộc một cụm rạp."""

    cinema = models.ForeignKey(
        Cinema, on_delete=models.CASCADE,
        related_name='halls', verbose_name=_('Cụm rạp')
    )
    name = models.CharField(_('Tên phòng'), max_length=100)
    rows = models.PositiveIntegerField(
        _('Số hàng'), validators=[MinValueValidator(1), MaxValueValidator(30)]
    )
    columns = models.PositiveIntegerField(
        _('Số cột'), validators=[MinValueValidator(1), MaxValueValidator(30)]
    )
    total_capacity = models.PositiveIntegerField(_('Sức chứa'), default=0, editable=False)
    screen_type = models.CharField(_('Loại màn hình'), max_length=50, blank=True,
                                   help_text='2D, 3D, IMAX, 4DX...')
    is_active = models.BooleanField(_('Hoạt động'), default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Phòng chiếu')
        verbose_name_plural = _('Phòng chiếu')
        ordering = ['cinema', 'name']
        unique_together = [['cinema', 'name']]

    def __str__(self):
        return f"{self.cinema.name} — {self.name}"

    def update_capacity(self):
        self.total_capacity = self.seats.filter(is_active=True, is_aisle=False).count()
        self.save(update_fields=['total_capacity'])


class Seat(models.Model):
    """Ghế ngồi trong phòng chiếu."""

    hall = models.ForeignKey(
        CinemaHall, on_delete=models.CASCADE,
        related_name='seats', verbose_name=_('Phòng chiếu')
    )
    category = models.ForeignKey(
        SeatCategory, on_delete=models.PROTECT,
        related_name='seats', verbose_name=_('Loại ghế')
    )
    row_label = models.CharField(_('Hàng'), max_length=3, help_text='A, B, C ...')
    seat_number = models.PositiveIntegerField(_('Số ghế'), validators=[MinValueValidator(1)])
    grid_x = models.PositiveIntegerField(_('Vị trí cột (X)'))
    grid_y = models.PositiveIntegerField(_('Vị trí hàng (Y)'))
    is_active = models.BooleanField(_('Có thể đặt'), default=True)
    is_aisle = models.BooleanField(_('Là lối đi'), default=False)
    is_wheelchair = models.BooleanField(_('Dành cho xe lăn'), default=False)

    class Meta:
        verbose_name = _('Ghế')
        verbose_name_plural = _('Ghế')
        ordering = ['hall', 'grid_y', 'grid_x']
        constraints = [
            models.UniqueConstraint(
                fields=['hall', 'row_label', 'seat_number'],
                name='unique_seat_in_hall'
            ),
            models.UniqueConstraint(
                fields=['hall', 'grid_x', 'grid_y'],
                name='unique_grid_position_in_hall'
            ),
        ]

    def __str__(self):
        return f"{self.hall} — {self.row_label}{self.seat_number}"

    @property
    def row_name(self):
        return self.row_label

    @property
    def display_name(self):
        return f"{self.row_name}{self.seat_number}"


# ---------------------------------------------------------------------------
# MOVIES
# ---------------------------------------------------------------------------

class Movie(models.Model):
    class Status(models.TextChoices):
        COMING_SOON = 'COMING_SOON', _('Sắp chiếu')
        NOW_SHOWING = 'NOW_SHOWING', _('Đang chiếu')
        ENDED = 'ENDED', _('Đã kết thúc')

    class Rating(models.TextChoices):
        P = 'P', _('P - Mọi lứa tuổi')
        C13 = 'C13', _('C13 - Từ 13 tuổi')
        C16 = 'C16', _('C16 - Từ 16 tuổi')
        C18 = 'C18', _('C18 - Từ 18 tuổi')

    title = models.CharField(_('Tên phim'), max_length=255)
    slug = models.SlugField(_('Slug'), max_length=255, unique=True, blank=True)
    original_title = models.CharField(_('Tên gốc'), max_length=255, blank=True)
    description = models.TextField(_('Tóm tắt'))
    duration_minutes = models.PositiveIntegerField(
        _('Thời lượng (phút)'),
        validators=[MinValueValidator(1), MaxValueValidator(600)]
    )
    genre = models.CharField(_('Thể loại'), max_length=150,
                             help_text='VD: Hành động, Hài, Kinh dị...')
    director = models.CharField(_('Đạo diễn'), max_length=255, blank=True)
    cast = models.TextField(_('Diễn viên'), blank=True)
    release_date = models.DateField(_('Ngày khởi chiếu'))
    poster = models.ImageField(_('Poster'), upload_to='movies/posters/', null=True, blank=True)
    backdrop = models.ImageField(_('Backdrop'), upload_to='movies/backdrops/', null=True, blank=True)
    trailer_url = models.URLField(_('Trailer URL'), blank=True, help_text='Link YouTube')
    status = models.CharField(
        _('Trạng thái'), max_length=15,
        choices=Status.choices, default=Status.COMING_SOON
    )
    rating = models.CharField(
        _('Phân loại tuổi'), max_length=5,
        choices=Rating.choices, default=Rating.P
    )
    language = models.CharField(_('Ngôn ngữ'), max_length=50, default='Tiếng Việt')
    is_featured = models.BooleanField(_('Nổi bật'), default=False)
    is_active = models.BooleanField(_('Hiển thị'), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Phim')
        verbose_name_plural = _('Phim')
        ordering = ['-release_date', 'title']
        indexes = [
            models.Index(fields=['status', 'is_active']),
            models.Index(fields=['release_date']),
        ]

    def __str__(self):
        return f"{self.title} ({self.release_date.year})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)
            slug = base
            i = 1
            while Movie.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{i}"
                i += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def duration_formatted(self):
        h, m = divmod(self.duration_minutes, 60)
        return f"{h}h {m}m" if h else f"{m}m"

    @property
    def trailer_embed_id(self):
        """Extract and validate YouTube video ID from trailer_url."""
        if not self.trailer_url:
            return None

        raw_url = self.trailer_url.strip()
        if YOUTUBE_VIDEO_ID_RE.match(raw_url):
            return raw_url

        parsed = urlparse(raw_url)
        host = (parsed.hostname or '').lower()
        path = parsed.path.strip('/')
        candidate = None

        if host in {'youtu.be', 'www.youtu.be'}:
            candidate = path.split('/')[0]
        elif 'youtube.com' in host or 'youtube-nocookie.com' in host:
            if path == 'watch':
                candidate = parse_qs(parsed.query).get('v', [None])[0]
            elif path.startswith('embed/'):
                candidate = path.split('/', 1)[1]
            elif path.startswith('shorts/'):
                candidate = path.split('/', 1)[1]

        if not candidate:
            return None

        video_id = candidate.split('/')[0].split('?')[0].split('&')[0]
        if YOUTUBE_VIDEO_ID_RE.match(video_id):
            return video_id
        return None


class MovieFavorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='movie_favorites',
        verbose_name=_('Người dùng'),
    )
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='favorites',
        verbose_name=_('Phim'),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Phim yêu thích')
        verbose_name_plural = _('Phim yêu thích')
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'movie'],
                name='unique_movie_favorite_user_movie',
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['movie', 'created_at']),
        ]

    def __str__(self):
        return f"{self.user_id} ❤️ {self.movie_id}"


class MovieReview(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='movie_reviews',
        verbose_name=_('Người dùng'),
    )
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name='reviews',
        verbose_name=_('Phim'),
    )
    rating = models.PositiveSmallIntegerField(
        _('Số sao'),
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField(_('Bình luận'), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _('Đánh giá phim')
        verbose_name_plural = _('Đánh giá phim')
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'movie'],
                name='unique_movie_review_user_movie',
            ),
        ]
        indexes = [
            models.Index(fields=['movie', 'created_at']),
            models.Index(fields=['movie', 'rating']),
        ]

    def __str__(self):
        return f"{self.movie_id} — {self.user_id}: {self.rating}★"


# ---------------------------------------------------------------------------
# SHOWTIMES
# ---------------------------------------------------------------------------

class Showtime(models.Model):
    movie = models.ForeignKey(
        Movie, on_delete=models.CASCADE,
        related_name='showtimes', verbose_name=_('Phim')
    )
    hall = models.ForeignKey(
        CinemaHall, on_delete=models.CASCADE,
        related_name='showtimes', verbose_name=_('Phòng chiếu')
    )
    start_time = models.DateTimeField(_('Giờ bắt đầu'))
    end_time = models.DateTimeField(_('Giờ kết thúc'), editable=False, null=True)
    base_price = models.DecimalField(
        _('Giá vé cơ bản (VNĐ)'), max_digits=12, decimal_places=0,
        validators=[MinValueValidator(Decimal('1000'))]
    )
    cleanup_minutes = models.PositiveIntegerField(_('Thời gian dọn dẹp (phút)'), default=15)
    is_active = models.BooleanField(_('Đang mở bán'), default=True)
    notes = models.CharField(_('Ghi chú'), max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Suất chiếu')
        verbose_name_plural = _('Suất chiếu')
        ordering = ['start_time']
        indexes = [
            models.Index(fields=['start_time', 'is_active']),
            models.Index(fields=['hall', 'start_time']),
        ]

    def __str__(self):
        t = self.start_time.strftime('%d/%m/%Y %H:%M')
        return f"{self.movie.title} — {self.hall} ({t})"

    def save(self, *args, **kwargs):
        if self.start_time and self.movie:
            self.end_time = self.start_time + timedelta(
                minutes=self.movie.duration_minutes + self.cleanup_minutes
            )
        super().save(*args, **kwargs)

    def clean(self):
        """Prevent overlapping showtimes in the same hall."""
        if self.start_time and self.movie:
            end = self.start_time + timedelta(
                minutes=self.movie.duration_minutes + self.cleanup_minutes
            )
            overlap = Showtime.objects.filter(
                hall=self.hall,
                is_active=True,
                start_time__lt=end,
                end_time__gt=self.start_time,
            ).exclude(pk=self.pk)
            if overlap.exists():
                raise ValidationError(
                    _('Suất chiếu bị trùng lịch với một suất chiếu khác trong cùng phòng.')
                )
        super().clean()

    @property
    def is_past(self):
        return self.start_time < timezone.now()

    @property
    def is_bookable(self):
        return self.is_active and not self.is_past

    def get_booked_seat_ids(self):
        from bookings.models import Ticket, Booking
        return Ticket.objects.filter(
            booking__showtime=self,
            booking__status__in=[Booking.Status.HELD, Booking.Status.CONFIRMED]
        ).values_list('seat_id', flat=True)

    def get_available_seats(self):
        return self.hall.seats.filter(
            is_active=True, is_aisle=False
        ).exclude(id__in=self.get_booked_seat_ids())
