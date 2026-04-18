"""
Intent definitions and entity dataclass for the chatbot.
"""

from enum import Enum
from dataclasses import dataclass, field, asdict


class Intent(str, Enum):
    """Danh sach intent chatbot ho tro."""

    # Phase 1 -- Rule-based
    GREETING          = "greeting"
    NOW_SHOWING       = "now_showing"
    COMING_SOON       = "coming_soon"
    MOVIE_SEARCH      = "movie_search"
    SHOWTIMES         = "showtimes"
    FAQ               = "faq"

    # Phase 2 -- LLM intent parsing
    RECOMMEND_GENRE   = "recommend_genre"
    TICKET_PRICE      = "ticket_price"
    MY_BOOKINGS       = "my_bookings"

    # Phase 2.5 -- Showtime selection
    SHOWTIME_SELECT   = "showtime_select"

    # Phase 3 -- Multi-turn
    RECOMMEND_PERSONAL = "recommend_personal"
    BOOKING_GUIDE      = "booking_guide"
    BOOK_TICKET        = "book_ticket"

    UNKNOWN            = "unknown"


@dataclass
class ExtractedEntities:
    """Entities extracted from user message."""

    movie_name: str | None = None
    genre: str | None = None
    date: str | None = None
    cinema_name: str | None = None
    seat_category: str | None = None
    raw_time: str | None = None
    city: str | None = None
    showtime_index: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'ExtractedEntities':
        known_fields = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered)
