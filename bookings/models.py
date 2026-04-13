"""
Booking app models: TicketType, Booking, Ticket.
"""

import io
import os
import uuid
import random
import string
from decimal import Decimal
from datetime import timedelta

import qrcode
from PIL import Image

from django.db import models
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from django.core.files.base import ContentFile


def generate_booking_code():
    chars = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(random.choices(chars, k=4)) + '-' + ''.join(random.choices(chars, k=4))
        if not Booking.objects.filter(booking_code=code).exists():
            return code


class TicketType(models.Model):
    """Loại vé: Người lớn, Học sinh, Người cao tuổi..."""

    class DiscountType(models.TextChoices):
        PERCENTAGE = 'PERCENTAGE', _('Phần trăm (%)')
        FIXED = 'FIXED', _('Số tiền cố định (VNĐ)')

    name = models.CharField(_('Tên loại vé'), max_length=50, unique=True)
    discount_type = models.CharField(
        _('Kiểu giảm giá'), max_length=10,
        choices=DiscountType.choices, default=DiscountType.FIXED
    )
    discount_value = models.DecimalField(
        _('Giá trị giảm giá'), max_digits=10, decimal_places=2,
        default=Decimal('0.00'), validators=[MinValueValidator(Decimal('0.00'))]
    )
    requires_verification = models.BooleanField(_('Yêu cầu xác minh'), default=False)
    description = models.TextField(_('Mô tả'), blank=True)
    display_order = models.PositiveIntegerField(_('Thứ tự'), default=0)
    is_active = models.BooleanField(_('Hoạt động'), default=True)

    class Meta:
        verbose_name = _('Loại vé')
        verbose_name_plural = _('Loại vé')
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name

    def calculate_discount(self, price: Decimal) -> Decimal:
        if self.discount_type == self.DiscountType.PERCENTAGE:
            return price * (self.discount_value / Decimal('100'))
        return min(self.discount_value, price)


class Booking(models.Model):
    """Đơn đặt vé — quản lý vòng đời booking."""

    class Status(models.TextChoices):
        CREATED = 'CREATED', _('Đã tạo')
        HELD = 'HELD', _('Đang giữ chỗ')
        CONFIRMED = 'CONFIRMED', _('Đã xác nhận')
        CANCELLED = 'CANCELLED', _('Đã hủy')
        EXPIRED = 'EXPIRED', _('Hết hạn')

    class PaymentMethod(models.TextChoices):
        PAYPAL = 'PAYPAL', _('PayPal')
        CASH = 'CASH', _('Tiền mặt tại quầy')
        CARD = 'CARD', _('Thẻ tín dụng/ghi nợ')
        VNPAY = 'VNPAY', _('VNPay')
        ZALOPAY = 'ZALOPAY', _('ZaloPay')

    class PaymentStatus(models.TextChoices):
        NONE = 'NONE', _('Chưa thanh toán')
        PENDING = 'PENDING', _('Đang chờ thanh toán')
        SUCCESS = 'SUCCESS', _('Thanh toán thành công')
        FAILED = 'FAILED', _('Thanh toán thất bại')

    booking_code = models.CharField(
        _('Mã đặt vé'), max_length=9, unique=True,
        default=generate_booking_code, editable=False
    )
    booking_uuid = models.UUIDField(
        _('UUID'), default=uuid.uuid4, editable=False, unique=True
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='bookings', verbose_name=_('Khách hàng')
    )
    showtime = models.ForeignKey(
        'cinema.Showtime', on_delete=models.PROTECT,
        related_name='bookings', verbose_name=_('Suất chiếu')
    )
    status = models.CharField(
        _('Trạng thái'), max_length=10,
        choices=Status.choices, default=Status.CREATED, db_index=True
    )
    total_price = models.DecimalField(
        _('Tổng tiền'), max_digits=12, decimal_places=0,
        default=Decimal('0'), validators=[MinValueValidator(Decimal('0'))]
    )
    held_until = models.DateTimeField(_('Giữ chỗ đến'), null=True, blank=True)
    payment_method = models.CharField(
        _('Phương thức thanh toán'), max_length=10,
        choices=PaymentMethod.choices, blank=True
    )
    payment_status = models.CharField(
        _('Trạng thái thanh toán'), max_length=10,
        choices=PaymentStatus.choices, default=PaymentStatus.NONE,
        db_index=True,
    )
    payment_reference = models.CharField(_('Mã giao dịch'), max_length=100, blank=True)
    payment_payload = models.JSONField(_('Dữ liệu thanh toán'), default=dict, blank=True)

    # Guest info (nếu chưa đăng nhập)
    guest_name = models.CharField(_('Tên khách'), max_length=100, blank=True)
    guest_email = models.EmailField(_('Email khách'), blank=True)
    guest_phone = models.CharField(_('SĐT khách'), max_length=15, blank=True)

    notes = models.TextField(_('Ghi chú'), blank=True)
    created_at = models.DateTimeField(_('Ngày tạo'), auto_now_add=True)
    confirmed_at = models.DateTimeField(_('Ngày xác nhận'), null=True, blank=True)
    cancelled_at = models.DateTimeField(_('Ngày hủy'), null=True, blank=True)

    class Meta:
        verbose_name = _('Đơn đặt vé')
        verbose_name_plural = _('Đơn đặt vé')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['user', 'status']),
        ]

    def __str__(self):
        return f"#{self.booking_code} — {self.showtime.movie.title}"

    @property
    def is_expired(self):
        return (
            self.status == self.Status.HELD
            and self.held_until
            and timezone.now() > self.held_until
        )

    @property
    def customer_name(self):
        if self.user:
            return self.user.display_name
        return self.guest_name or 'Khách'

    @property
    def customer_email(self):
        if self.user:
            return self.user.email
        return self.guest_email

    def hold_seats(self):
        """Lock seats for BOOKING_HOLD_MINUTES minutes."""
        hold_minutes = getattr(settings, 'BOOKING_HOLD_MINUTES', 10)
        self.status = self.Status.HELD
        self.held_until = timezone.now() + timedelta(minutes=hold_minutes)
        self.save(update_fields=['status', 'held_until'])

    def confirm(self, payment_method='', payment_reference=''):
        self.status = self.Status.CONFIRMED
        self.payment_method = payment_method
        self.payment_status = self.PaymentStatus.SUCCESS
        self.payment_reference = payment_reference
        self.confirmed_at = timezone.now()
        self.save(update_fields=[
            'status', 'payment_method', 'payment_status', 'payment_reference', 'confirmed_at'
        ])

    def cancel(self, reason=''):
        self.status = self.Status.CANCELLED
        if self.payment_status == self.PaymentStatus.PENDING:
            self.payment_status = self.PaymentStatus.FAILED
        self.cancelled_at = timezone.now()
        self.notes = f"{self.notes}\nCancelled: {reason}".strip()
        self.save(update_fields=['status', 'payment_status', 'cancelled_at', 'notes'])

    def expire(self):
        self.status = self.Status.EXPIRED
        if self.payment_status == self.PaymentStatus.PENDING:
            self.payment_status = self.PaymentStatus.FAILED
            self.save(update_fields=['status', 'payment_status'])
            return
        self.save(update_fields=['status'])

    def calculate_total(self):
        total = self.tickets.aggregate(s=models.Sum('unit_price'))['s'] or Decimal('0')
        self.total_price = total
        self.save(update_fields=['total_price'])


class Ticket(models.Model):
    """Vé cụ thể — mỗi ghế trong mỗi đơn đặt."""

    booking = models.ForeignKey(
        Booking, on_delete=models.CASCADE,
        related_name='tickets', verbose_name=_('Đơn đặt vé')
    )
    seat = models.ForeignKey(
        'cinema.Seat', on_delete=models.PROTECT,
        related_name='tickets', verbose_name=_('Ghế')
    )
    ticket_type = models.ForeignKey(
        TicketType, on_delete=models.PROTECT,
        related_name='tickets', verbose_name=_('Loại vé')
    )
    unit_price = models.DecimalField(
        _('Giá vé'), max_digits=12, decimal_places=0,
        default=Decimal('0')
    )
    qr_code = models.CharField(_('Mã QR'), max_length=50, unique=True, blank=True, editable=False)
    qr_code_image = models.ImageField(
        _('Ảnh QR'), upload_to='tickets/qr/', null=True, blank=True
    )
    is_checked_in = models.BooleanField(_('Đã check-in'), default=False)
    checked_in_at = models.DateTimeField(_('Thời điểm check-in'), null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _('Vé')
        verbose_name_plural = _('Vé')
        ordering = ['booking', 'seat__row_label', 'seat__seat_number']

    def __str__(self):
        return f"Vé {self.seat.display_name} — {self.booking.booking_code}"

    def calculate_price(self):
        """Calculate final price: base + surcharge - discount."""
        showtime = self.booking.showtime
        base = showtime.base_price
        surcharge = self.seat.category.calculate_surcharge(base)
        subtotal = base + surcharge
        discount = self.ticket_type.calculate_discount(subtotal)
        self.unit_price = max(subtotal - discount, Decimal('0'))

    def generate_qr_code(self):
        """Generate unique QR code string and image."""
        if not self.qr_code:
            self.qr_code = str(uuid.uuid4()).replace('-', '')[:20].upper()

        # Build QR data
        qr_data = (
            f"CINEMA-TICKET\n"
            f"Booking: {self.booking.booking_code}\n"
            f"Seat: {self.seat.display_name}\n"
            f"Movie: {self.booking.showtime.movie.title}\n"
            f"Time: {self.booking.showtime.start_time.strftime('%d/%m/%Y %H:%M')}\n"
            f"Hall: {self.booking.showtime.hall.name}\n"
            f"Code: {self.qr_code}"
        )
        qr = qrcode.QRCode(version=1, box_size=8, border=2)
        qr.add_data(qr_data)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')

        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)

        filename = f"ticket_{self.qr_code}.png"
        self.qr_code_image.save(filename, ContentFile(buf.read()), save=False)

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        if is_new:
            self.generate_qr_code()
        super().save(*args, **kwargs)

    def check_in(self):
        self.is_checked_in = True
        self.checked_in_at = timezone.now()
        self.save(update_fields=['is_checked_in', 'checked_in_at'])
