"""
Signals for bookings app — send confirmation email on booking confirmed.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings

from .models import Booking


@receiver(post_save, sender=Booking)
def send_confirmation_email(sender, instance, **kwargs):
    """Send booking confirmation email when status changes to CONFIRMED."""
    if instance.status == Booking.Status.CONFIRMED and instance.customer_email:
        try:
            subject = f'[CinemaX] Xác nhận đặt vé #{instance.booking_code}'
            context = {
                'booking': instance,
                'tickets': instance.tickets.select_related('seat', 'ticket_type'),
            }
            html_message = render_to_string('bookings/email/confirmation_email.html', context)
            plain_message = (
                f"Đặt vé thành công!\n"
                f"Mã đặt vé: {instance.booking_code}\n"
                f"Phim: {instance.showtime.movie.title}\n"
                f"Ngày chiếu: {instance.showtime.start_time.strftime('%d/%m/%Y %H:%M')}\n"
                f"Phòng chiếu: {instance.showtime.hall}\n"
                f"Tổng tiền: {instance.total_price:,.0f} VNĐ\n"
            )
            send_mail(
                subject=subject,
                message=plain_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[instance.customer_email],
                html_message=html_message,
                fail_silently=True,
            )
        except Exception:
            pass  # Never crash on email failure
