"""
Admin configuration for bookings app.
"""

from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from .models import TicketType, Booking, Ticket


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    readonly_fields = ['seat', 'ticket_type', 'unit_price', 'qr_code', 'is_checked_in', 'checked_in_at']
    fields = ['seat', 'ticket_type', 'unit_price', 'is_checked_in', 'checked_in_at', 'qr_code']
    can_delete = False
    max_num = 0


@admin.register(TicketType)
class TicketTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'discount_type', 'discount_value', 'requires_verification', 'is_active']
    list_editable = ['is_active']


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = [
        'booking_code', 'customer_name', 'showtime', 'status_badge',
        'total_price', 'payment_method', 'created_at'
    ]
    list_filter = ['status', 'payment_method', 'created_at']
    search_fields = ['booking_code', 'user__email', 'user__username', 'guest_email', 'guest_name']
    readonly_fields = ['booking_code', 'booking_uuid', 'created_at', 'confirmed_at', 'held_until']
    date_hierarchy = 'created_at'
    inlines = [TicketInline]
    actions = ['confirm_bookings', 'cancel_bookings']

    fieldsets = (
        ('Thông tin đặt vé', {
            'fields': ('booking_code', 'booking_uuid', 'user', 'showtime', 'status', 'total_price')
        }),
        ('Thanh toán', {
            'fields': ('payment_method', 'payment_reference', 'held_until')
        }),
        ('Khách vãng lai', {
            'fields': ('guest_name', 'guest_email', 'guest_phone'),
            'classes': ('collapse',)
        }),
        ('Thời gian', {
            'fields': ('created_at', 'confirmed_at'),
            'classes': ('collapse',)
        }),
    )

    def status_badge(self, obj):
        colors = {
            'CREATED': '#94a3b8', 'HELD': '#f59e0b',
            'CONFIRMED': '#22c55e', 'CANCELLED': '#ef4444', 'EXPIRED': '#6b7280'
        }
        color = colors.get(obj.status, '#94a3b8')
        return format_html(
            '<span style="background:{};color:white;padding:2px 8px;border-radius:4px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Trạng thái'

    def confirm_bookings(self, request, queryset):
        for booking in queryset.filter(status__in=['CREATED', 'HELD']):
            booking.confirm(payment_method='CASH')
        self.message_user(request, f'Đã xác nhận {queryset.count()} đơn đặt vé.')
    confirm_bookings.short_description = 'Xác nhận đơn đặt vé (Thanh toán tiền mặt)'

    def cancel_bookings(self, request, queryset):
        for booking in queryset.filter(status__in=['CREATED', 'HELD', 'CONFIRMED']):
            booking.cancel(reason='Cancelled by admin')
        self.message_user(request, f'Đã hủy {queryset.count()} đơn.')
    cancel_bookings.short_description = 'Hủy đơn đặt vé đã chọn'


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['booking', 'seat', 'ticket_type', 'unit_price', 'is_checked_in', 'checked_in_at']
    list_filter = ['is_checked_in', 'ticket_type']
    search_fields = ['booking__booking_code', 'qr_code', 'seat__row_label']
    readonly_fields = ['qr_code', 'qr_code_image', 'unit_price', 'created_at', 'checked_in_at']
    actions = ['mark_checked_in']

    def mark_checked_in(self, request, queryset):
        for ticket in queryset:
            ticket.check_in()
        self.message_user(request, f'Đã check-in {queryset.count()} vé.')
    mark_checked_in.short_description = 'Đánh dấu đã check-in'
