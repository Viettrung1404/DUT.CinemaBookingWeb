"""
ChatService -- main orchestrator.
Receives message -> classify intent -> query DB -> format response.
"""

import logging
import re
from dataclasses import asdict

from django.utils import timezone

from ..models import ChatSession, ChatMessage
from ..intents.definitions import Intent, ExtractedEntities
from .intent_classifier import IntentClassifier
from .query_service import QueryService
from .response_formatter import ResponseFormatter

logger = logging.getLogger(__name__)

# Regex to detect placeholder text like [tên phim], [ten phim], etc.
PLACEHOLDER_RE = re.compile(r'\[.*\]')

# Heuristic: mention of cinema/brand in the current message
CINEMA_HINT_RE = re.compile(
    r'\b(rạp|cgv|lotte|galaxy|bhd|beta|cinestar)\b',
    re.IGNORECASE
)

# Intents that require a movie name
NEEDS_MOVIE = {Intent.TICKET_PRICE}



class ChatService:
    """Orchestrator: receive message -> return response."""

    def __init__(self, session: ChatSession, user=None):
        self.session = session
        self.user = user
        self.intent_clf = IntentClassifier()
        self.query_svc = QueryService()
        self.formatter = ResponseFormatter()

    @staticmethod
    def _is_placeholder_movie(name):
        """Check if movie_name is a placeholder or junk text."""
        if not name:
            return True
        stripped = name.strip('[]() ')
        if not stripped:
            return True
        if PLACEHOLDER_RE.search(name):
            return True
        low = stripped.lower()
        if low in ('phim', 'ten phim', 't\u00ean phim'):
            return True
        # Only brackets/punctuation, no real characters
        if not re.search(r'[a-zA-Z\u00C0-\u024F\u1E00-\u1EFF]', stripped):
            return True
        return False

    @staticmethod
    def _has_explicit_placeholder(name):
        """Check if movie_name contains bracket placeholder like [tên phim]."""
        if not name:
            return False
        return '[' in name or ']' in name

    def _make_missing_movie_response(self, intent, forgot=False):
        """Build response for missing movie name."""
        # Clear last_movie so follow-up won't auto-fill stale context
        ctx = self.session.context or {}
        ctx.pop('last_movie', None)
        self.session.context = ctx
        self.session.save(update_fields=['context'])

        if forgot:
            msg = (
                "\U0001f3ac B\u1ea1n qu\u00ean ghi t\u00ean phim r\u1ed3i! "
                "H\u00e3y nh\u1eadp t\u00ean phim v\u00e0o nh\u00e9!\n\n"
                "\U0001f4a1 V\u00ed d\u1ee5: \"L\u1ecbch chi\u1ebfu B\u1eaby Ti\u1ec1n\" ho\u1eb7c \"Gi\u00e1 v\u00e9 Qu\u1ef7 Nh\u1eadp Tr\u00e0ng 2\""
            )
        else:
            msg = (
                "\U0001f3ac B\u1ea1n mu\u1ed1n h\u1ecfi v\u1ec1 phim n\u00e0o? "
                "H\u00e3y nh\u1eadp t\u00ean phim v\u00e0o nh\u00e9!\n\n"
                "\U0001f4a1 V\u00ed d\u1ee5: \"L\u1ecbch chi\u1ebfu B\u1eaby Ti\u1ec1n\" ho\u1eb7c \"Gi\u00e1 v\u00e9 Qu\u1ef7 Nh\u1eadp Tr\u00e0ng 2\""
            )
        self._save_message(role='bot', content=msg, intent=intent.value)
        return {
            "message": msg,
            "intent": intent.value,
            "quick_replies": self._get_quick_replies(intent, data={}, need_movie=True),
            "action_url": None,
        }

    def handle(self, user_message: str) -> dict:
        """
        Process user message and return response dict.
        Returns: {message, intent, quick_replies, action_url}
        """
        # 1. Save user message
        self._save_message(role='user', content=user_message)

        # 2. Classify intent + entities
        intent, entities = self.intent_clf.classify(
            user_message,
            history=self._get_recent_history()
        )
        logger.info("Intent: %s | Entities: %s", intent, entities)

        # 3. If user typed a PLACEHOLDER like "[tên phim]" -> reject immediately
        #    Don't try context fill for explicit placeholders
        if intent in NEEDS_MOVIE and self._has_explicit_placeholder(entities.movie_name):
            entities.movie_name = None
            return self._make_missing_movie_response(intent, forgot=True)

        # 4. Enrich entities from context (follow-up: movie_name is None)
        self._enrich_entities_from_context(intent, entities, user_message)


        # 5. Still no movie_name after context fill -> ask user
        if intent in NEEDS_MOVIE and self._is_placeholder_movie(entities.movie_name):
            entities.movie_name = None
            return self._make_missing_movie_response(intent, forgot=False)

        # 6. Query DB
        data = self._dispatch_query(intent, entities, user_message)

        # 7. Re-rank showtimes when needed
        if intent == Intent.SHOWTIMES and data.get("showtimes"):
            data["showtimes"] = self._rerank_showtimes(data["showtimes"])

        # 8. Format response
        response_text = self.formatter.format(intent, data, entities)

        # 9. Update session context
        self._update_context(intent, entities)

        # 10. Save bot message
        message_entities = entities.to_dict()
        if intent == Intent.SHOWTIMES and data.get("showtimes"):
            message_entities["showtimes"] = data.get("showtimes")

        self._save_message(
            role='bot',
            content=response_text,
            intent=intent.value,
            entities=message_entities,
        )

        return {
            "message": response_text,
            "intent": intent.value,
            "quick_replies": self._get_quick_replies(intent, data),
            "action_url": self._get_action_url(intent, data),
            "showtimes": data.get("showtimes") if intent == Intent.SHOWTIMES else None,
        }

    def _dispatch_query(self, intent: Intent, entities: ExtractedEntities, original_message: str = "") -> dict:
        """Dispatch DB query based on intent."""
        try:
            if intent == Intent.GREETING:
                return {}

            elif intent == Intent.NOW_SHOWING:
                return {"movies": self.query_svc.get_now_showing(entities.city)}

            elif intent == Intent.COMING_SOON:
                return {"movies": self.query_svc.get_coming_soon(entities.city)}

            elif intent == Intent.MOVIE_SEARCH:
                return {"movies": self.query_svc.search_movie(entities.movie_name or "")}

            elif intent == Intent.SHOWTIMES:
                return self.query_svc.get_showtimes(
                    movie_name=entities.movie_name,
                    cinema_name=entities.cinema_name,
                    city=entities.city,
                )

            elif intent == Intent.TICKET_PRICE:
                return self.query_svc.get_ticket_price(
                    movie_name=entities.movie_name
                )

            elif intent == Intent.MY_BOOKINGS:
                if not self.user or not self.user.is_authenticated:
                    return {"requires_login": True}
                return {"bookings": self.query_svc.get_user_bookings(self.user)}

            elif intent == Intent.RECOMMEND_GENRE:
                return {"movies": self.query_svc.get_genre_recommendations(
                    entities.genre or ""
                )}

            elif intent == Intent.FAQ:
                return {}

            else:
                return {"original_message": original_message}

        except Exception as e:
            logger.error("Query error for intent %s: %s", intent, e)
            return {"original_message": original_message}

    def _get_quick_replies(self, intent: Intent, data: dict = None, need_movie: bool = False) -> list[dict]:
        """
        Quick reply suggestions.
        Returns list of {text, type, select?}
        type='send'     -> send immediately on click
        type='template' -> fill input, select placeholder
        """
        S = lambda t: {"text": t, "type": "send"}
        T = lambda t, sel: {"text": t, "type": "template", "select": sel}
        data = data or {}

        if need_movie:
            return [
                T("Lịch chiếu [tên phim]", "[tên phim]"),
                T("Giá vé [tên phim]", "[tên phim]"),
                S("Phim đang chiếu"),
            ]

        if intent in (Intent.NOW_SHOWING, Intent.COMING_SOON, Intent.RECOMMEND_GENRE):
            movies = data.get("movies", [])
            if movies:
                return [
                    T("Lịch chiếu [tên phim]", "[tên phim]"),
                    T("Giá vé [tên phim]", "[tên phim]"),
                    S("Phim sắp chiếu" if intent == Intent.NOW_SHOWING else "Phim đang chiếu"),
                ]

        if intent == Intent.MOVIE_SEARCH:
            movies = data.get("movies", [])
            if movies:
                return [
                    T("Lịch chiếu [tên phim]", "[tên phim]"),
                    T("Giá vé [tên phim]", "[tên phim]"),
                ]
            else:
                return self._not_found_replies()

        if intent == Intent.SHOWTIMES:
            showtimes = data.get("showtimes", [])
            if showtimes:
                return [S("Giá vé"), S("Phim đang chiếu")]
            else:
                return self._not_found_replies()

        if intent == Intent.TICKET_PRICE:
            if data.get("found"):
                return [S("Lịch chiếu"), S("Phim đang chiếu")]
            return self._not_found_replies()

        defaults = {
            Intent.GREETING: [S("Phim đang chiếu"), S("Phim sắp chiếu"), S("Giá vé")],
            Intent.MY_BOOKINGS: [S("Phim đang chiếu"), S("Phim sắp chiếu")],
            Intent.FAQ: [S("Phim đang chiếu"), T("Lịch chiếu [tên phim]", "[tên phim]")],
            Intent.UNKNOWN: [S("Phim đang chiếu"), S("Phim sắp chiếu"), S("Giá vé")],
        }
        return defaults.get(intent, [S("Phim đang chiếu"), S("Giá vé")])

    def _not_found_replies(self) -> list[dict]:
        """Quick replies for not-found scenarios."""
        S = lambda t: {"text": t, "type": "send"}
        return [
            S("Phim \u0111ang chi\u1ebfu"),
            S("Phim s\u1eafp chi\u1ebfu"),
            S("Phim kinh d\u1ecb"),
        ]

    def _get_action_url(self, intent: Intent, data: dict) -> str | None:
        """Return action URL if applicable."""
        if intent == Intent.MY_BOOKINGS and data.get("requires_login"):
            return "/accounts/login/"

        if intent == Intent.SHOWTIMES:
            showtimes = data.get("showtimes", [])
            if len(showtimes) == 1 and showtimes[0].get("is_bookable"):
                return f"/bookings/book/{showtimes[0]['id']}/seats/"

        return None

    def _enrich_entities_from_context(self, intent: Intent, entities: ExtractedEntities, user_message: str = ""):
        """
        Fill missing entities from session context (previous conversation).
        Only fill when movie_name is truly None (not placeholder).
        """
        needs_movie = {
            Intent.SHOWTIMES, Intent.TICKET_PRICE,
            Intent.MOVIE_SEARCH,
        }
        needs_genre = {Intent.RECOMMEND_GENRE}

        ctx = self.session.context or {}

        # Only fill from context when movie_name is None (not placeholder)
        if intent in needs_movie and entities.movie_name is None:
            last_movie = ctx.get('last_movie')
            if last_movie:
                entities.movie_name = last_movie
                logger.info("Context fill: movie_name = %s", last_movie)

        if intent in needs_genre and not entities.genre:
            last_genre = ctx.get('last_genre')
            if last_genre:
                entities.genre = last_genre
                logger.info("Context fill: genre = %s", last_genre)

        if not entities.cinema_name:
            last_cinema = ctx.get('last_cinema')
            if last_cinema and CINEMA_HINT_RE.search(user_message or ""):
                entities.cinema_name = last_cinema

        if not entities.city and not entities.cinema_name and intent != Intent.TICKET_PRICE:
            last_city = ctx.get('last_city')
            if intent == Intent.SHOWTIMES and entities.movie_name:
                return
            if intent in (Intent.NOW_SHOWING, Intent.COMING_SOON):
                return
            if last_city:
                entities.city = last_city

    def _get_recent_history(self) -> list:
        """Get 6 most recent messages in session."""
        return list(
            self.session.messages.order_by('-created_at')[:6]
        )

    def _save_message(self, role: str, content: str, intent: str = '', entities: dict = None):
        """Save message to DB."""
        ChatMessage.objects.create(
            session=self.session,
            role=role,
            content=content,
            intent=intent,
            entities=entities or {},
        )
        self.session.last_active = timezone.now()
        self.session.save(update_fields=['last_active'])

    def _update_context(self, intent: Intent, entities: ExtractedEntities):
        """Update session context with new info."""
        ctx = self.session.context or {}

        if entities.movie_name:
            ctx['last_movie'] = entities.movie_name
        if entities.genre:
            ctx['last_genre'] = entities.genre
        if entities.cinema_name:
            ctx['last_cinema'] = entities.cinema_name
        if entities.city:
            ctx['last_city'] = entities.city

        ctx['last_intent'] = intent.value
        self.session.context = ctx
        self.session.save(update_fields=['context'])

    def _rerank_showtimes(self, showtimes: list[dict]) -> list[dict]:
        """Prefer last mentioned city/cinema when available."""
        ctx = self.session.context or {}
        last_city = ctx.get("last_city")
        last_cinema = ctx.get("last_cinema")

        if not last_city and not last_cinema:
            return showtimes

        def score(item: dict) -> tuple[int, int]:
            cinema = item.get("cinema") or ""
            city = item.get("city") or ""
            cinema_hit = 0 if (last_cinema and last_cinema.lower() in cinema.lower()) else 1
            city_hit = 0 if (last_city and last_city.lower() in city.lower()) else 1
            return (cinema_hit, city_hit)

        return sorted(showtimes, key=score)
