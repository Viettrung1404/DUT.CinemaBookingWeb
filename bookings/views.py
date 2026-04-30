"""
Bookings views: full 5-step booking flow + history + staff.
"""

import base64
import io
from decimal import Decimal

import qrcode

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.db import transaction
from django.db.models import Q

from cinema.models import Showtime, Seat, SeatCategory
from .models import TicketType, Booking, Ticket
from .payment_gateways import (
    PaymentGatewayError,
    capture_paypal_order,
    create_paypal_order,
    create_vnpay_payment,
    verify_vnpay_return_signature,
)
from .utils import generate_seat_layout, calculate_ticket_price


def _expire_stale_holds(showtime=None):
    """Mark expired HELD bookings so stale holds stop blocking seats."""
    query = Booking.objects.filter(
        status=Booking.Status.HELD,
        held_until__isnull=False,
        held_until__lte=timezone.now(),
    )
    if showtime is not None:
        query = query.filter(showtime=showtime)
    return query.update(status=Booking.Status.EXPIRED)


def _get_reserved_seat_ids(showtime):
    """Return seat ids that are currently reserved for a showtime."""
    now = timezone.now()
    return set(
        Ticket.objects.filter(booking__showtime=showtime)
        .filter(
            Q(booking__status=Booking.Status.CONFIRMED)
            | Q(booking__status=Booking.Status.HELD, booking__held_until__isnull=True)
            | Q(booking__status=Booking.Status.HELD, booking__held_until__gt=now)
        )
        .values_list('seat_id', flat=True)
    )


def _normalize_seat_ids(raw_ids):
    normalized = []
    seen = set()
    for value in raw_ids:
        try:
            seat_id = int(value)
        except (TypeError, ValueError):
            continue
        if seat_id in seen:
            continue
        seen.add(seat_id)
        normalized.append(seat_id)
    return normalized


ONLINE_PAYMENT_METHODS = (
    (Booking.PaymentMethod.PAYPAL, 'PayPal'),
    (Booking.PaymentMethod.VNPAY, 'VNPay (QR)'),
)
ONLINE_PAYMENT_METHOD_VALUES = {value for value, _ in ONLINE_PAYMENT_METHODS}
QR_PAYMENT_METHOD_VALUES = {
    Booking.PaymentMethod.VNPAY,
}


# ──────────────────────────────────────────────────────────────────────────────
# STEP 1 — SELECT SEATS
# ──────────────────────────────────────────────────────────────────────────────

def select_seats(request, showtime_id):
    showtime = get_object_or_404(Showtime, pk=showtime_id, is_active=True)
    if showtime.is_past:
        messages.error(request, 'Suất chiếu này đã qua, không thể đặt vé.')
        return redirect('cinema:movie_detail', slug=showtime.movie.slug)

    _expire_stale_holds(showtime=showtime)

    seat_layout = generate_seat_layout(showtime.hall)
    booked_ids = _get_reserved_seat_ids(showtime)
    seat_categories = SeatCategory.objects.filter(is_active=True)
    session_key = f'sel_seats_{showtime_id}'
    selected_ids = _normalize_seat_ids(request.session.get(session_key, []))

    hall_seats = list(
        Seat.objects.filter(hall=showtime.hall, is_active=True)
        .select_related('category')
        .order_by('grid_y', 'grid_x', 'id')
    )
    seat_view_data = [
        {
            'id': seat.id,
            'name': seat.display_name,
            'row_label': seat.row_label,
            'seat_number': seat.seat_number,
            'grid_x': seat.grid_x,
            'grid_y': seat.grid_y,
            'is_aisle': seat.is_aisle,
            'is_wheelchair': seat.is_wheelchair,
            'category': seat.category.name,
            'color': seat.category.color_code,
            'is_booked': seat.id in booked_ids,
        }
        for seat in hall_seats
    ]
    hall_view_meta = {
        'rows': showtime.hall.rows,
        'columns': showtime.hall.columns,
        'screen_type': showtime.hall.screen_type,
    }

    if request.method == 'POST':
        raw = request.POST.get('selected_seats', '')
        ids = list(dict.fromkeys(int(i) for i in raw.split(',') if i.strip().isdigit()))
        if not ids:
            messages.warning(request, 'Vui lòng chọn ít nhất 1 ghế.')
            return redirect('bookings:select_seats', showtime_id=showtime_id)

        valid_ids = set(
            Seat.objects.filter(
                id__in=ids,
                hall=showtime.hall,
                is_active=True,
                is_aisle=False,
            ).values_list('id', flat=True)
        )
        if len(valid_ids) != len(ids):
            messages.error(request, 'Một số ghế bạn chọn không hợp lệ. Vui lòng chọn lại.')
            return redirect('bookings:select_seats', showtime_id=showtime_id)

        conflict_ids = [seat_id for seat_id in ids if seat_id in booked_ids]
        if conflict_ids:
            messages.error(request, 'Một số ghế vừa được người khác đặt. Vui lòng chọn lại.')
            return redirect('bookings:select_seats', showtime_id=showtime_id)

        request.session[session_key] = ids
        return redirect('bookings:select_ticket_types', showtime_id=showtime_id)

    return render(request, 'bookings/select_seats.html', {
        'showtime': showtime,
        'seat_layout': seat_layout,
        'booked_ids': booked_ids,
        'selected_ids': selected_ids,
        'seat_categories': seat_categories,
        'seat_view_data': seat_view_data,
        'hall_view_meta': hall_view_meta,
    })


# ──────────────────────────────────────────────────────────────────────────────
# STEP 2 — SELECT TICKET TYPES
# ──────────────────────────────────────────────────────────────────────────────

def select_ticket_types(request, showtime_id):
    showtime = get_object_or_404(Showtime, pk=showtime_id, is_active=True)
    _expire_stale_holds(showtime=showtime)

    session_key = f'sel_seats_{showtime_id}'
    selected_ids = _normalize_seat_ids(request.session.get(session_key, []))

    if not selected_ids:
        messages.warning(request, 'Vui lòng chọn ghế trước.')
        return redirect('bookings:select_seats', showtime_id=showtime_id)

    seats = list(
        Seat.objects.filter(
            id__in=selected_ids,
            hall=showtime.hall,
            is_active=True,
            is_aisle=False,
        )
        .select_related('category')
        .order_by('grid_y', 'grid_x', 'id')
    )
    if len(seats) != len(selected_ids):
        request.session.pop(session_key, None)
        messages.error(request, 'Danh sách ghế không còn hợp lệ. Vui lòng chọn lại.')
        return redirect('bookings:select_seats', showtime_id=showtime_id)

    reserved_ids = _get_reserved_seat_ids(showtime)
    if any(seat.id in reserved_ids for seat in seats):
        request.session.pop(session_key, None)
        request.session.pop(f'tt_sel_{showtime_id}', None)
        messages.error(request, 'Một số ghế vừa được người khác giữ chỗ. Vui lòng chọn lại.')
        return redirect('bookings:select_seats', showtime_id=showtime_id)

    ticket_types = TicketType.objects.filter(is_active=True)
    default_ticket_type = ticket_types.first()
    if default_ticket_type is None:
        messages.error(request, 'Chưa có loại vé khả dụng. Vui lòng liên hệ quản trị viên.')
        return redirect('cinema:movie_detail', slug=showtime.movie.slug)

    if request.method == 'POST':
        tt_selection = {}
        for seat in seats:
            tt_id = request.POST.get(f'ttype_{seat.id}')
            tt_selection[str(seat.id)] = tt_id or str(default_ticket_type.id)
        request.session[f'tt_sel_{showtime_id}'] = tt_selection
        return redirect('bookings:booking_review', showtime_id=showtime_id)

    return render(request, 'bookings/select_ticket_types.html', {
        'showtime': showtime,
        'seats': seats,
        'ticket_types': ticket_types,
    })


# ──────────────────────────────────────────────────────────────────────────────
# STEP 3 — REVIEW & HOLD
# ──────────────────────────────────────────────────────────────────────────────

@transaction.atomic
def booking_review(request, showtime_id):
    showtime = get_object_or_404(Showtime, pk=showtime_id, is_active=True)
    _expire_stale_holds(showtime=showtime)

    session_key = f'sel_seats_{showtime_id}'
    tt_key = f'tt_sel_{showtime_id}'
    selected_ids = _normalize_seat_ids(request.session.get(session_key, []))
    tt_selection = request.session.get(f'tt_sel_{showtime_id}', {})

    if not selected_ids:
        return redirect('bookings:select_seats', showtime_id=showtime_id)

    seats = list(
        Seat.objects.filter(
            id__in=selected_ids,
            hall=showtime.hall,
            is_active=True,
            is_aisle=False,
        ).select_related('category')
    )
    if len(seats) != len(selected_ids):
        request.session.pop(session_key, None)
        request.session.pop(tt_key, None)
        messages.error(request, 'Một số ghế đã không còn khả dụng. Vui lòng chọn lại.')
        return redirect('bookings:select_seats', showtime_id=showtime_id)

    seat_map = {seat.id: seat for seat in seats}
    seats = [seat_map[seat_id] for seat_id in selected_ids]

    reserved_ids = _get_reserved_seat_ids(showtime)
    conflict_seats = [seat for seat in seats if seat.id in reserved_ids]
    if conflict_seats:
        request.session.pop(session_key, None)
        request.session.pop(tt_key, None)
        names = ', '.join(f'{seat.row_label}{seat.seat_number}' for seat in conflict_seats)
        messages.error(request, f'Ghế {names} vừa được người khác giữ chỗ. Vui lòng chọn lại.')
        return redirect('bookings:select_seats', showtime_id=showtime_id)

    tt_map = {tt.id: tt for tt in TicketType.objects.filter(is_active=True)}
    default_tt = list(tt_map.values())[0] if tt_map else None
    if default_tt is None:
        messages.error(request, 'Chưa có loại vé khả dụng. Vui lòng liên hệ quản trị viên.')
        return redirect('cinema:movie_detail', slug=showtime.movie.slug)

    if request.method == 'POST':
        # Lock selected seats so concurrent requests cannot confirm the same seats.
        locked_seats = list(
            Seat.objects.select_for_update()
            .filter(
                id__in=selected_ids,
                hall=showtime.hall,
                is_active=True,
                is_aisle=False,
            )
            .select_related('category')
        )
        if len(locked_seats) != len(selected_ids):
            request.session.pop(session_key, None)
            request.session.pop(tt_key, None)
            messages.error(request, 'Một số ghế đã không còn khả dụng. Vui lòng chọn lại.')
            return redirect('bookings:select_seats', showtime_id=showtime_id)

        locked_map = {seat.id: seat for seat in locked_seats}
        locked_seats = [locked_map[seat_id] for seat_id in selected_ids]

        locked_reserved_ids = set(
            Ticket.objects.filter(
                booking__showtime=showtime,
                seat_id__in=[seat.id for seat in locked_seats],
            )
            .filter(
                Q(booking__status=Booking.Status.CONFIRMED)
                | Q(booking__status=Booking.Status.HELD, booking__held_until__isnull=True)
                | Q(booking__status=Booking.Status.HELD, booking__held_until__gt=timezone.now())
            )
            .values_list('seat_id', flat=True)
        )
        if locked_reserved_ids:
            request.session.pop(session_key, None)
            request.session.pop(tt_key, None)
            names = ', '.join(
                f'{seat.row_label}{seat.seat_number}'
                for seat in locked_seats
                if seat.id in locked_reserved_ids
            )
            messages.error(
                request,
                f'Ghế {names} vừa được người khác chốt. Vui lòng chọn lại ghế khác.',
            )
            return redirect('bookings:select_seats', showtime_id=showtime_id)

        booking = Booking.objects.create(
            user=request.user if request.user.is_authenticated else None,
            showtime=showtime,
            status=Booking.Status.CREATED,
            guest_name=request.POST.get('guest_name', ''),
            guest_email=request.POST.get('guest_email', ''),
            guest_phone=request.POST.get('guest_phone', ''),
        )
        for seat in locked_seats:
            tt_id = int(tt_selection.get(str(seat.id), 0) or 0)
            tt = tt_map.get(tt_id, default_tt)
            ticket = Ticket(booking=booking, seat=seat, ticket_type=tt)
            ticket.calculate_price()
            ticket.save()

        booking.calculate_total()
        booking.hold_seats()

        # Clear session
        request.session.pop(session_key, None)
        request.session.pop(tt_key, None)

        return redirect('bookings:payment', booking_code=booking.booking_code)

    # Preview
    preview = []
    total = Decimal('0')
    for seat in seats:
        tt_id = int(tt_selection.get(str(seat.id), 0) or 0)
        tt = tt_map.get(tt_id, default_tt)
        info = calculate_ticket_price(showtime.base_price, seat.category, tt)
        preview.append({'seat': seat, 'ticket_type': tt, 'price_info': info})
        total += info['final_price']

    from django.conf import settings
    hold_minutes = getattr(settings, 'BOOKING_HOLD_MINUTES', 10)

    return render(request, 'bookings/review.html', {
        'showtime': showtime,
        'preview': preview,
        'total': total,
        'hold_minutes': hold_minutes,
        'is_authenticated': request.user.is_authenticated,
    })


# ──────────────────────────────────────────────────────────────────────────────
# STEP 4 — PAYMENT
# ──────────────────────────────────────────────────────────────────────────────


def _redirect_if_payment_expired(request, booking):
    if booking.is_expired:
        booking.expire()
        messages.error(request, 'Phiên đặt vé đã hết hạn. Vui lòng thử lại.')
        return redirect('cinema:movie_detail', slug=booking.showtime.movie.slug)
    return None


def _confirm_if_needed(booking, method, reference):
    if booking.status != Booking.Status.CONFIRMED:
        booking.confirm(payment_method=method, payment_reference=reference)


def _mark_payment_failed(booking, reason=''):
    if booking.status == Booking.Status.CONFIRMED:
        return
    booking.payment_status = Booking.PaymentStatus.FAILED
    if reason:
        booking.notes = f"{booking.notes}\nPayment failed: {reason}".strip()
        booking.save(update_fields=['payment_status', 'notes'])
        return
    booking.save(update_fields=['payment_status'])


def _payment_time_left_seconds(booking):
    if booking.held_until:
        return max(0, int((booking.held_until - timezone.now()).total_seconds()))
    return None


def _qr_data_uri(content):
    if not content:
        return ''
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(content)
    qr.make(fit=True)
    image = qr.make_image(fill_color='black', back_color='white')
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    encoded = base64.b64encode(buffer.getvalue()).decode('ascii')
    return f'data:image/png;base64,{encoded}'


def _payment_gateway_data(booking):
    if not isinstance(booking.payment_payload, dict):
        return {}
    return booking.payment_payload


def payment(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code)

    if booking.status == Booking.Status.CONFIRMED:
        messages.info(request, 'Đơn này đã được thanh toán.')
        return redirect('bookings:confirmation', booking_code=booking.booking_code)

    if booking.status not in [Booking.Status.CREATED, Booking.Status.HELD]:
        messages.error(request, 'Đơn đặt vé này không còn hợp lệ.')
        return redirect('cinema:home')

    expired_response = _redirect_if_payment_expired(request, booking)
    if expired_response:
        return expired_response

    if (
        request.method == 'GET'
        and booking.payment_status == Booking.PaymentStatus.PENDING
        and booking.payment_method in QR_PAYMENT_METHOD_VALUES
    ):
        gateway_data = _payment_gateway_data(booking)
        if gateway_data.get('redirect_url'):
            return redirect('bookings:payment_status', booking_code=booking.booking_code)

    if request.method == 'POST':
        method = (request.POST.get('payment_method', '') or '').strip().upper()
        if method not in ONLINE_PAYMENT_METHOD_VALUES:
            messages.error(request, 'Phương thức thanh toán không hợp lệ.')
            return redirect('bookings:payment', booking_code=booking.booking_code)

        try:
            if method == Booking.PaymentMethod.PAYPAL:
                gateway_data = create_paypal_order(request, booking)
            elif method == Booking.PaymentMethod.VNPAY:
                gateway_data = create_vnpay_payment(request, booking)
            else:
                raise PaymentGatewayError('Phương thức thanh toán chưa được hỗ trợ.')
        except PaymentGatewayError as exc:
            messages.error(request, str(exc))
            return redirect('bookings:payment', booking_code=booking.booking_code)

        redirect_url = gateway_data.get('redirect_url', '')
        qr_url = gateway_data.get('qr_url', '')
        if method == Booking.PaymentMethod.VNPAY and not qr_url:
            qr_url = redirect_url

        booking.payment_method = method
        booking.payment_reference = gateway_data.get('reference', '')
        booking.payment_status = Booking.PaymentStatus.PENDING
        booking.payment_payload = {
            'redirect_url': redirect_url,
            'qr_url': qr_url,
            'deeplink': gateway_data.get('deeplink', ''),
        }
        booking.save(update_fields=[
            'payment_method',
            'payment_reference',
            'payment_status',
            'payment_payload',
        ])

        if method in QR_PAYMENT_METHOD_VALUES:
            return redirect('bookings:payment_status', booking_code=booking.booking_code)

        return redirect(redirect_url)

    tickets = booking.tickets.select_related('seat', 'seat__category', 'ticket_type')
    time_left = _payment_time_left_seconds(booking)

    return render(request, 'bookings/payment.html', {
        'booking': booking,
        'tickets': tickets,
        'payment_methods': ONLINE_PAYMENT_METHODS,
        'time_left': time_left,
    })


def payment_status(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code)

    if booking.is_expired:
        booking.expire()

    if booking.status not in [
        Booking.Status.CREATED,
        Booking.Status.HELD,
        Booking.Status.CONFIRMED,
        Booking.Status.CANCELLED,
        Booking.Status.EXPIRED,
    ]:
        messages.error(request, 'Đơn đặt vé không còn hợp lệ.')
        return redirect('cinema:home')

    gateway_data = _payment_gateway_data(booking)
    redirect_url = gateway_data.get('redirect_url', '')
    qr_source = gateway_data.get('qr_url', '') or redirect_url

    if not redirect_url and booking.status != Booking.Status.CONFIRMED:
        messages.warning(request, 'Chưa có phiên thanh toán để theo dõi.')
        return redirect('bookings:payment', booking_code=booking.booking_code)

    tickets = booking.tickets.select_related('seat', 'seat__category', 'ticket_type')
    time_left = _payment_time_left_seconds(booking)

    app_status = 'pending'
    if booking.status == Booking.Status.CONFIRMED:
        app_status = 'success'
    elif booking.status in [Booking.Status.CANCELLED, Booking.Status.EXPIRED]:
        app_status = 'fail'
    elif booking.payment_status == Booking.PaymentStatus.FAILED:
        app_status = 'fail'

    return render(request, 'bookings/payment_status.html', {
        'booking': booking,
        'tickets': tickets,
        'app_status': app_status,
        'gateway_redirect_url': redirect_url,
        'qr_data_uri': _qr_data_uri(qr_source),
        'time_left': time_left,
    })


def payment_status_data(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code)

    if booking.is_expired:
        booking.expire()

    gateway_data = _payment_gateway_data(booking)
    app_status = 'pending'
    if booking.status == Booking.Status.CONFIRMED:
        app_status = 'success'
    elif booking.status in [Booking.Status.CANCELLED, Booking.Status.EXPIRED]:
        app_status = 'fail'
    elif booking.payment_status == Booking.PaymentStatus.FAILED:
        app_status = 'fail'

    return JsonResponse({
        'status': app_status,
        'booking_status': booking.status,
        'payment_status': booking.payment_status,
        'confirmation_url': (
            reverse('bookings:confirmation', kwargs={'booking_code': booking.booking_code})
            if app_status == 'success'
            else ''
        ),
        'payment_url': reverse('bookings:payment', kwargs={'booking_code': booking.booking_code}),
        'gateway_redirect_url': gateway_data.get('redirect_url', ''),
        'time_left': _payment_time_left_seconds(booking) or 0,
    })


def paypal_return(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code)

    if booking.status == Booking.Status.CONFIRMED:
        return redirect('bookings:confirmation', booking_code=booking.booking_code)

    if booking.status not in [Booking.Status.CREATED, Booking.Status.HELD]:
        messages.error(request, 'Đơn đặt vé không ở trạng thái có thể thanh toán.')
        return redirect('cinema:home')

    expired_response = _redirect_if_payment_expired(request, booking)
    if expired_response:
        return expired_response

    order_id = (request.GET.get('token', '') or '').strip()
    if not order_id:
        _mark_payment_failed(booking, 'PayPal callback missing token')
        messages.error(request, 'PayPal không trả về mã giao dịch hợp lệ.')
        return redirect('bookings:payment_status', booking_code=booking.booking_code)

    try:
        result = capture_paypal_order(order_id)
    except PaymentGatewayError as exc:
        _mark_payment_failed(booking, str(exc))
        messages.error(request, str(exc))
        return redirect('bookings:payment_status', booking_code=booking.booking_code)

    if result.get('success'):
        _confirm_if_needed(
            booking,
            Booking.PaymentMethod.PAYPAL,
            str(result.get('reference', order_id)),
        )
        messages.success(request, 'Thanh toán PayPal thành công. Vé của bạn đã được xác nhận.')
        return redirect('bookings:confirmation', booking_code=booking.booking_code)

    messages.error(request, 'PayPal chưa xác nhận thanh toán thành công. Vui lòng thử lại.')
    _mark_payment_failed(booking, 'PayPal capture not completed')
    return redirect('bookings:payment_status', booking_code=booking.booking_code)


def paypal_cancel(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code)
    messages.warning(request, 'Bạn đã hủy giao dịch PayPal.')
    _mark_payment_failed(booking, 'User cancelled on PayPal')
    return redirect('bookings:payment_status', booking_code=booking.booking_code)


def vnpay_return(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code)

    if booking.status == Booking.Status.CONFIRMED:
        return redirect('bookings:confirmation', booking_code=booking.booking_code)

    if booking.status not in [Booking.Status.CREATED, Booking.Status.HELD]:
        messages.error(request, 'Đơn đặt vé không ở trạng thái có thể thanh toán.')
        return redirect('cinema:home')

    expired_response = _redirect_if_payment_expired(request, booking)
    if expired_response:
        return expired_response

    params = request.GET.dict()
    if not verify_vnpay_return_signature(params):
        _mark_payment_failed(booking, 'VNPay invalid signature')
        messages.error(request, 'VNPay callback signature không hợp lệ.')
        return redirect('bookings:payment_status', booking_code=booking.booking_code)

    txn_ref = str(params.get('vnp_TxnRef', ''))
    if txn_ref and not txn_ref.startswith(f'{booking.booking_code}-'):
        _mark_payment_failed(booking, 'VNPay order mismatch')
        messages.error(request, 'VNPay callback không khớp với đơn đặt vé.')
        return redirect('bookings:payment_status', booking_code=booking.booking_code)

    response_code = str(params.get('vnp_ResponseCode', ''))
    transaction_status = str(params.get('vnp_TransactionStatus', ''))
    if response_code == '00' and transaction_status in {'', '00'}:
        reference = str(params.get('vnp_TransactionNo') or txn_ref or booking.booking_code)
        _confirm_if_needed(booking, Booking.PaymentMethod.VNPAY, reference)
        messages.success(request, 'Thanh toán VNPay thành công. Vé của bạn đã được xác nhận.')
        return redirect('bookings:confirmation', booking_code=booking.booking_code)

    messages.error(request, f'VNPay giao dịch thất bại (code: {response_code}).')
    _mark_payment_failed(booking, f'VNPay failed code {response_code}')
    return redirect('bookings:payment_status', booking_code=booking.booking_code)


# ──────────────────────────────────────────────────────────────────────────────
# STEP 5 — CONFIRMATION / E-TICKET
# ──────────────────────────────────────────────────────────────────────────────

def confirmation(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code)
    tickets = booking.tickets.select_related('seat', 'seat__category', 'ticket_type')
    return render(request, 'bookings/confirmation.html', {
        'booking': booking,
        'tickets': tickets,
    })


# ──────────────────────────────────────────────────────────────────────────────
# USER HISTORY
# ──────────────────────────────────────────────────────────────────────────────

@login_required
def my_bookings(request):
    bookings = Booking.objects.filter(user=request.user).select_related(
        'showtime__movie', 'showtime__hall'
    ).prefetch_related('tickets').order_by('-created_at')
    return render(request, 'bookings/my_bookings.html', {'bookings': bookings})


@login_required
def booking_detail(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code, user=request.user)
    tickets = booking.tickets.select_related('seat', 'seat__category', 'ticket_type')
    return render(request, 'bookings/confirmation.html', {'booking': booking, 'tickets': tickets})


@login_required
def cancel_booking(request, booking_code):
    booking = get_object_or_404(Booking, booking_code=booking_code, user=request.user)
    if booking.status in [Booking.Status.CREATED, Booking.Status.HELD]:
        booking.cancel(reason='Khách hủy')
        messages.info(request, 'Đơn đặt vé đã được hủy.')
    else:
        messages.error(request, 'Không thể hủy đơn này.')
    return redirect('bookings:my_bookings')


# ──────────────────────────────────────────────────────────────────────────────
# STAFF DASHBOARD
# ──────────────────────────────────────────────────────────────────────────────

@login_required
def staff_dashboard(request):
    if not request.user.is_staff_member:
        messages.error(request, 'Bạn không có quyền truy cập trang này.')
        return redirect('cinema:home')

    today = timezone.now().date()
    today_showtimes = Showtime.objects.filter(
        start_time__date=today, is_active=True
    ).select_related('movie', 'hall').order_by('start_time')

    recent_bookings = Booking.objects.filter(
        status=Booking.Status.CONFIRMED
    ).select_related('user', 'showtime__movie').order_by('-confirmed_at')[:15]

    # Revenue stats
    from django.db.models import Sum, Count
    stats = Booking.objects.filter(status=Booking.Status.CONFIRMED)
    today_revenue = stats.filter(confirmed_at__date=today).aggregate(
        total=Sum('total_price'), count=Count('id')
    )

    return render(request, 'bookings/staff_dashboard.html', {
        'today_showtimes': today_showtimes,
        'recent_bookings': recent_bookings,
        'today_revenue': today_revenue,
    })
