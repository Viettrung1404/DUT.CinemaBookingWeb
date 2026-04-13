"""
Utility functions for bookings app.
"""

from decimal import Decimal


def generate_seat_layout(hall):
    """
    Build a 2D grid dict for template rendering:
    { row_index: { col_index: seat_obj or None } }
    """
    seats = hall.seats.select_related('category').order_by('grid_y', 'grid_x')
    if not seats.exists():
        return {}

    layout = {}
    for seat in seats:
        row = layout.setdefault(seat.grid_y, {})
        row[seat.grid_x] = seat

    return layout


def calculate_ticket_price(base_price: Decimal, seat_category, ticket_type) -> dict:
    """Return price breakdown dict."""
    surcharge = seat_category.calculate_surcharge(base_price)
    subtotal = base_price + surcharge
    discount = ticket_type.calculate_discount(subtotal)
    final = max(subtotal - discount, Decimal('0'))
    return {
        'base_price': base_price,
        'category_surcharge': surcharge,
        'ticket_discount': discount,
        'final_price': final,
    }
