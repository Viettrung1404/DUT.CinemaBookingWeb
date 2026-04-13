from django.urls import path
from . import views

app_name = 'bookings'

urlpatterns = [
    # Booking flow
    path('book/<int:showtime_id>/seats/', views.select_seats, name='select_seats'),
    path('book/<int:showtime_id>/tickets/', views.select_ticket_types, name='select_ticket_types'),
    path('book/<int:showtime_id>/review/', views.booking_review, name='booking_review'),
    path('pay/<str:booking_code>/', views.payment, name='payment'),
    path('pay/<str:booking_code>/paypal/return/', views.paypal_return, name='paypal_return'),
    path('pay/<str:booking_code>/paypal/cancel/', views.paypal_cancel, name='paypal_cancel'),
    path('pay/<str:booking_code>/vnpay/return/', views.vnpay_return, name='vnpay_return'),
    path('pay/<str:booking_code>/status/', views.payment_status, name='payment_status'),
    path('pay/<str:booking_code>/status-data/', views.payment_status_data, name='payment_status_data'),
    path('confirmation/<str:booking_code>/', views.confirmation, name='confirmation'),
    # User bookings
    path('my-bookings/', views.my_bookings, name='my_bookings'),
    path('my-bookings/<str:booking_code>/', views.booking_detail, name='booking_detail'),
    path('cancel/<str:booking_code>/', views.cancel_booking, name='cancel_booking'),
    # Staff
    path('staff/', views.staff_dashboard, name='staff_dashboard'),
]
