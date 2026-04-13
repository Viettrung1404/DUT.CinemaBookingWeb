"""Gateway helpers for PayPal and VNPay (sandbox/live)."""

from __future__ import annotations

import hashlib
import hmac
import time
from datetime import timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.urls import reverse
from django.utils import timezone


class PaymentGatewayError(Exception):
    """Raised when a gateway request or validation fails."""


def build_public_url(request, view_name: str, kwargs: dict[str, Any] | None = None) -> str:
    """Build callback URL, optionally using PAYMENT_PUBLIC_BASE_URL for external callbacks."""
    kwargs = kwargs or {}
    path = reverse(view_name, kwargs=kwargs)
    base_url = getattr(settings, 'PAYMENT_PUBLIC_BASE_URL', '').strip().rstrip('/')
    if base_url:
        return f"{base_url}{path}"
    return request.build_absolute_uri(path)


def _client_ip(request) -> str:
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '127.0.0.1')


# -------------------------------
# PayPal
# -------------------------------

def _paypal_api_base() -> str:
    mode = getattr(settings, 'PAYPAL_MODE', 'sandbox').lower().strip()
    if mode == 'live':
        return 'https://api-m.paypal.com'
    return 'https://api-m.sandbox.paypal.com'


def _paypal_amount_string(amount: Decimal, currency: str) -> str:
    zero_decimal = {'VND', 'JPY', 'KRW'}
    if currency.upper() in zero_decimal:
        return str(int(amount))
    return f"{amount.quantize(Decimal('0.01'))}"


def _paypal_access_token() -> str:
    client_id = getattr(settings, 'PAYPAL_CLIENT_ID', '').strip()
    client_secret = getattr(settings, 'PAYPAL_CLIENT_SECRET', '').strip()
    if not client_id or not client_secret:
        raise PaymentGatewayError('Thieu cau hinh PayPal. Vui long kiem tra PAYPAL_CLIENT_ID va PAYPAL_CLIENT_SECRET.')

    response = requests.post(
        f"{_paypal_api_base()}/v1/oauth2/token",
        auth=(client_id, client_secret),
        data={'grant_type': 'client_credentials'},
        headers={'Accept': 'application/json'},
        timeout=20,
    )
    if response.status_code >= 400:
        raise PaymentGatewayError(f"Khong lay duoc access token PayPal: {response.text[:300]}")

    data = response.json()
    token = data.get('access_token', '')
    if not token:
        raise PaymentGatewayError('PayPal khong tra ve access token hop le.')
    return token


def create_paypal_order(request, booking) -> dict[str, str]:
    token = _paypal_access_token()
    currency = getattr(settings, 'PAYPAL_CURRENCY', 'USD').upper().strip() or 'USD'
    amount = _paypal_amount_string(booking.total_price, currency)

    return_url = build_public_url(
        request,
        'bookings:paypal_return',
        kwargs={'booking_code': booking.booking_code},
    )
    cancel_url = build_public_url(
        request,
        'bookings:paypal_cancel',
        kwargs={'booking_code': booking.booking_code},
    )

    payload = {
        'intent': 'CAPTURE',
        'purchase_units': [
            {
                'reference_id': booking.booking_code,
                'description': f'Cinema booking #{booking.booking_code}',
                'amount': {
                    'currency_code': currency,
                    'value': amount,
                },
            }
        ],
        'application_context': {
            'return_url': return_url,
            'cancel_url': cancel_url,
            'user_action': 'PAY_NOW',
            'brand_name': 'CinemaX',
        },
    }

    response = requests.post(
        f"{_paypal_api_base()}/v2/checkout/orders",
        headers={
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
        },
        json=payload,
        timeout=20,
    )

    if response.status_code >= 400:
        raise PaymentGatewayError(f"Tao order PayPal that bai: {response.text[:500]}")

    data = response.json()
    order_id = data.get('id', '')
    approve_url = ''
    for link in data.get('links', []):
        if link.get('rel') == 'approve':
            approve_url = link.get('href', '')
            break

    if not approve_url or not order_id:
        raise PaymentGatewayError('PayPal khong tra ve approve_url hoac order_id.')

    return {
        'redirect_url': approve_url,
        'reference': order_id,
    }


def capture_paypal_order(order_id: str) -> dict[str, str | bool]:
    token = _paypal_access_token()
    response = requests.post(
        f"{_paypal_api_base()}/v2/checkout/orders/{order_id}/capture",
        headers={
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
        },
        timeout=20,
    )

    if response.status_code >= 400:
        raise PaymentGatewayError(f"Capture PayPal that bai: {response.text[:500]}")

    data = response.json()
    status = str(data.get('status', ''))

    reference = order_id
    purchase_units = data.get('purchase_units') or []
    if purchase_units:
        payments = purchase_units[0].get('payments') or {}
        captures = payments.get('captures') or []
        if captures and captures[0].get('id'):
            reference = captures[0]['id']

    return {
        'success': status.upper() == 'COMPLETED',
        'status': status,
        'reference': reference,
    }


# -------------------------------
# VNPay
# -------------------------------

def create_vnpay_payment(request, booking) -> dict[str, str]:
    tmn_code = getattr(settings, 'VNPAY_TMN_CODE', '').strip()
    hash_secret = getattr(settings, 'VNPAY_HASH_SECRET', '').strip()
    endpoint = getattr(
        settings,
        'VNPAY_ENDPOINT',
        'https://sandbox.vnpayment.vn/paymentv2/vpcpay.html',
    ).strip()

    if not tmn_code or not hash_secret:
        raise PaymentGatewayError('Thieu cau hinh VNPay. Vui long kiem tra VNPAY_TMN_CODE va VNPAY_HASH_SECRET.')

    local_now = timezone.localtime(timezone.now())
    create_date = local_now.strftime('%Y%m%d%H%M%S')

    expire_source = booking.held_until or (timezone.now() + timedelta(minutes=15))
    expire_at = timezone.localtime(expire_source)
    expire_date = expire_at.strftime('%Y%m%d%H%M%S')

    txn_ref = f"{booking.booking_code}-{int(time.time())}"

    params = {
        'vnp_Version': '2.1.0',
        'vnp_Command': 'pay',
        'vnp_TmnCode': tmn_code,
        'vnp_Amount': str(int(booking.total_price) * 100),
        'vnp_CurrCode': 'VND',
        'vnp_TxnRef': txn_ref,
        'vnp_OrderInfo': f'Thanh toan ve {booking.booking_code}',
        'vnp_OrderType': 'other',
        'vnp_Locale': getattr(settings, 'VNPAY_LOCALE', 'vn').strip() or 'vn',
        'vnp_ReturnUrl': build_public_url(
            request,
            'bookings:vnpay_return',
            kwargs={'booking_code': booking.booking_code},
        ),
        'vnp_IpAddr': _client_ip(request),
        'vnp_CreateDate': create_date,
        'vnp_ExpireDate': expire_date,
    }

    bank_code = getattr(settings, 'VNPAY_BANK_CODE', '').strip()
    if bank_code:
        params['vnp_BankCode'] = bank_code

    sorted_params = sorted(params.items())
    hash_data = urlencode(sorted_params)
    secure_hash = hmac.new(
        hash_secret.encode('utf-8'),
        hash_data.encode('utf-8'),
        hashlib.sha512,
    ).hexdigest()

    query = urlencode(sorted_params)
    redirect_url = f"{endpoint}?{query}&vnp_SecureHash={secure_hash}"

    return {
        'redirect_url': redirect_url,
        'reference': txn_ref,
        'qr_url': redirect_url,
    }


def verify_vnpay_return_signature(params: dict[str, Any]) -> bool:
    hash_secret = getattr(settings, 'VNPAY_HASH_SECRET', '').strip()
    if not hash_secret:
        return False

    provided_hash = str(params.get('vnp_SecureHash', ''))
    if not provided_hash:
        return False

    data = {}
    for key, value in params.items():
        if key.startswith('vnp_') and key not in {'vnp_SecureHash', 'vnp_SecureHashType'}:
            data[key] = value

    sorted_items = sorted(data.items())
    hash_data = urlencode(sorted_items)
    expected_hash = hmac.new(
        hash_secret.encode('utf-8'),
        hash_data.encode('utf-8'),
        hashlib.sha512,
    ).hexdigest()

    return hmac.compare_digest(expected_hash, provided_hash)
