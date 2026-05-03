"""
Admin configuration for cinema app.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from .models import Cinema, CinemaHall, Seat, SeatCategory, Movie, Showtime, MovieFavorite, MovieReview


class CinemaHallInline(admin.TabularInline):
    model = CinemaHall
    extra = 1
    fields = ['name', 'rows', 'columns', 'screen_type', 'total_capacity', 'is_active']
    readonly_fields = ['total_capacity']
    show_change_link = True


@admin.register(Cinema)
class CinemaAdmin(admin.ModelAdmin):
    list_display = ['name', 'city', 'phone', 'is_active', 'hall_count']
    list_filter = ['city', 'is_active']
    search_fields = ['name', 'address', 'city']
    inlines = [CinemaHallInline]

    def hall_count(self, obj):
        return obj.halls.count()
    hall_count.short_description = 'Số phòng'


class SeatInline(admin.TabularInline):
    model = Seat
    extra = 0
    fields = ['row_label', 'seat_number', 'grid_x', 'grid_y', 'category', 'is_active', 'is_aisle']
    show_change_link = True
    max_num = 200


@admin.register(CinemaHall)
class CinemaHallAdmin(admin.ModelAdmin):
    list_display = ['name', 'cinema', 'rows', 'columns', 'total_capacity', 'screen_type', 'is_active']
    list_filter = ['cinema', 'is_active', 'screen_type']
    search_fields = ['name', 'cinema__name']
    readonly_fields = ['total_capacity']
    inlines = [SeatInline]
    actions = ['generate_standard_seats']

    def generate_standard_seats(self, request, queryset):
        """Auto-generate standard seats for selected halls."""
        import string
        from .models import SeatCategory
        try:
            std_category = SeatCategory.objects.filter(is_active=True).first()
        except SeatCategory.DoesNotExist:
            self.message_user(request, 'Chưa có loại ghế nào!', level='error')
            return

        created_count = 0
        for hall in queryset:
            Seat.objects.filter(hall=hall).delete()
            letters = list(string.ascii_uppercase)
            for y in range(hall.rows):
                row_letter = letters[y] if y < 26 else f"A{letters[y-26]}"
                for x in range(hall.columns):
                    Seat.objects.create(
                        hall=hall,
                        category=std_category,
                        row_label=row_letter,
                        seat_number=x + 1,
                        grid_x=x,
                        grid_y=y,
                    )
                    created_count += 1
            hall.update_capacity()
        self.message_user(request, f'Đã tạo {created_count} ghế.')
    generate_standard_seats.short_description = 'Tự động tạo ghế tiêu chuẩn'


@admin.register(SeatCategory)
class SeatCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'price_modifier_type', 'price_modifier_value', 'color_preview', 'is_active']
    list_editable = ['is_active']

    def color_preview(self, obj):
        return format_html(
            '<span style="display:inline-block;width:20px;height:20px;'
            'background:{};border-radius:3px;vertical-align:middle;"></span> {}',
            obj.color_code, obj.color_code
        )
    color_preview.short_description = 'Màu'


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ['title', 'status', 'rating', 'release_date', 'duration_formatted', 'is_featured', 'is_active']
    list_filter = ['status', 'rating', 'genre', 'is_featured', 'is_active']
    search_fields = ['title', 'original_title', 'director', 'cast']
    list_editable = ['status', 'is_featured', 'is_active']
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ['duration_formatted']
    date_hierarchy = 'release_date'

    fieldsets = (
        ('Thông tin cơ bản', {
            'fields': ('title', 'slug', 'original_title', 'status', 'rating', 'is_featured', 'is_active')
        }),
        ('Chi tiết', {
            'fields': ('description', 'duration_minutes', 'genre', 'director', 'cast', 'language', 'release_date')
        }),
        ('Media', {
            'fields': ('poster', 'backdrop', 'trailer_url')
        }),
    )

    def duration_formatted(self, obj):
        return obj.duration_formatted
    duration_formatted.short_description = 'Thời lượng'


@admin.register(Showtime)
class ShowtimeAdmin(admin.ModelAdmin):
    list_display = ['movie', 'hall', 'start_time', 'end_time', 'base_price', 'is_active', 'booking_count']
    list_filter = ['is_active', 'hall__cinema', 'hall', 'movie']
    search_fields = ['movie__title', 'hall__name']
    date_hierarchy = 'start_time'
    readonly_fields = ['end_time']

    def booking_count(self, obj):
        from bookings.models import Booking
        return obj.bookings.filter(status=Booking.Status.CONFIRMED).count()
    booking_count.short_description = 'Vé đã bán'


@admin.register(MovieFavorite)
class MovieFavoriteAdmin(admin.ModelAdmin):
    list_display = ['user', 'movie', 'created_at']
    list_filter = ['created_at']
    search_fields = ['user__email', 'user__username', 'movie__title']
    autocomplete_fields = ['user', 'movie']


@admin.register(MovieReview)
class MovieReviewAdmin(admin.ModelAdmin):
    list_display = ['movie', 'user', 'rating', 'created_at', 'updated_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['movie__title', 'user__email', 'user__username', 'comment']
    autocomplete_fields = ['movie', 'user']
