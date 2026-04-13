from ai_chatbot.schemas import ChatPayload
from ai_chatbot.config import CHATBOT_DEBUG_LLM_ERRORS
from cinema.models import Movie
import unicodedata

from .booking_service import BookingService
from .catalog_service import CatalogService
from .intent_service import IntentService
from .personalization_service import PersonalizationService
from .recommendation_service import RecommendationService
from .response_service import ResponseService
from .showtime_service import ShowtimeService


class ChatService:
    def __init__(self):
        self.intent_service = IntentService()
        self.catalog_service = CatalogService()
        self.recommendation_service = RecommendationService()
        self.showtime_service = ShowtimeService()
        self.booking_service = BookingService()
        self.personalization_service = PersonalizationService()
        self.response_service = ResponseService()

    def handle(self, message: str, state: dict, user=None) -> ChatPayload:
        state = state or {'history': [], 'context': {}}
        history = list(state.get('history') or [])
        context = dict(state.get('context') or {})
        user_profile = self.personalization_service.build_profile(user=user)
        profile_note = self.personalization_service.profile_note(profile=user_profile)

        parsed = self.intent_service.parse_intent(message=message, history=history)
        intent = parsed.intent
        entities = parsed.entities or {}

        movies: list[dict] = []
        showtimes: list[dict] = []
        actions: list[dict] = []
        booking_message = ''
        needs_clarification = False

        if intent == 'recommend_movie':
            movies = self.recommendation_service.recommend(
                entities=entities,
                message=message,
                limit=5,
                user_profile=user_profile,
            )
            if movies:
                context['last_movie_title'] = movies[0]['title']
                context['last_movie_id'] = movies[0]['id']

        elif intent == 'movie_info':
            movie_query = (entities.get('movie_title') or '').strip() or context.get('last_movie_title', '')
            movie = self.catalog_service.find_best_movie(movie_query)
            if movie:
                card = self.catalog_service.to_movie_card(movie)
                movies = [card]
                context['last_movie_title'] = movie.title
                context['last_movie_id'] = movie.id
            else:
                needs_clarification = True

        elif intent == 'showtime_query':
            movie_query = (entities.get('movie_title') or '').strip()
            if not movie_query and not self._is_generic_showtime_query(message):
                movie_query = context.get('last_movie_title', '')
            movie = self.catalog_service.find_best_movie(movie_query)
            showtimes = self.showtime_service.list_showtimes(
                movie=movie,
                date_hint=(entities.get('datetime') or ''),
                time_hint=(entities.get('time') or ''),
                limit=10,
                user_profile=user_profile,
            )
            if showtimes and movie is None:
                movie_ids = []
                for item in showtimes:
                    movie_id = item.get('movie_id')
                    if movie_id and movie_id not in movie_ids:
                        movie_ids.append(movie_id)
                if movie_ids:
                    for matched_movie in Movie.objects.filter(id__in=movie_ids, is_active=True)[:5]:
                        movies.append(self.catalog_service.to_movie_card(matched_movie))
            if not showtimes and movie is None:
                movies = self.recommendation_service.recommend(
                    entities=entities,
                    message=message,
                    limit=5,
                    user_profile=user_profile,
                )
            if showtimes:
                actions.append({'type': 'book', 'label': 'Dat ve nhanh', 'url': showtimes[0]['booking_url']})
            else:
                needs_clarification = True

        elif intent == 'book_ticket':
            booking_result = self.booking_service.suggest_booking(
                entities=entities,
                message=message,
                context=context,
                user_profile=user_profile,
            )
            booking_message = booking_result.get('message', '')
            showtimes = booking_result.get('showtimes') or []
            if booking_result.get('movie'):
                movies = [booking_result['movie']]
                context['last_movie_title'] = booking_result['movie']['title']
                context['last_movie_id'] = booking_result['movie']['id']
            elif booking_result.get('status') == 'movie_not_found':
                movies = self.recommendation_service.recommend(
                    entities=entities,
                    message=message,
                    limit=5,
                    user_profile=user_profile,
                )
                showtimes = self.showtime_service.list_showtimes(
                    movie=None,
                    date_hint=(entities.get('datetime') or ''),
                    time_hint=(entities.get('time') or ''),
                    limit=6,
                    user_profile=user_profile,
                )
                if not showtimes and (entities.get('time') or '').strip():
                    showtimes = self.showtime_service.list_showtimes(
                        movie=None,
                        date_hint=(entities.get('datetime') or ''),
                        time_hint='',
                        limit=6,
                        user_profile=user_profile,
                    )
            for item in showtimes:
                actions.append({
                    'type': 'book',
                    'label': f"Dat ve {item['start_time_text']}",
                    'url': item['booking_url'],
                })
            if booking_result.get('status') in {'need_movie', 'no_showtime', 'movie_not_found'}:
                needs_clarification = True

        else:
            needs_clarification = True

        payload_for_reply = {
            'movies': movies,
            'showtimes': showtimes,
            'actions': actions,
            'booking_message': booking_message,
            'profile_note': profile_note,
        }
        allow_llm_response = not (
            intent == 'fallback'
            and bool(self.intent_service.last_llm_error)
            and not movies
            and not showtimes
            and not actions
        )
        reply = self.response_service.build_reply(
            intent=intent,
            message=message,
            payload=payload_for_reply,
            history=history,
            allow_llm=allow_llm_response,
        )

        llm_debug: dict = {}
        if CHATBOT_DEBUG_LLM_ERRORS:
            if self.intent_service.last_llm_error:
                llm_debug['intent'] = self.intent_service.last_llm_error
            if self.response_service.last_llm_error:
                llm_debug['response'] = self.response_service.last_llm_error

        history.append({'role': 'user', 'content': message})
        history.append({'role': 'assistant', 'content': reply})

        state_out = {
            'history': history,
            'context': context,
        }

        return ChatPayload(
            reply=reply,
            intent=intent,
            confidence=parsed.confidence,
            entities=entities,
            movies=movies,
            showtimes=showtimes,
            actions=actions,
            llm_debug=llm_debug,
            needs_clarification=needs_clarification,
            state=state_out,
        )

    def _is_generic_showtime_query(self, message: str) -> bool:
        normalized = unicodedata.normalize('NFD', message.lower())
        normalized = ''.join(char for char in normalized if unicodedata.category(char) != 'Mn')
        normalized = normalized.replace('đ', 'd')
        generic_patterns = [
            'hom nay co phim gi',
            'hom nay co phim gi dang chieu',
            'co phim gi dang chieu',
            'phim gi dang chieu',
            'dang chieu phim gi',
            'dang co nhung phim nao',
            'phim nao dang chieu',
            'lich chieu hom nay',
            'lich phim hom nay',
            'co suat nao',
        ]
        return any(pattern in normalized for pattern in generic_patterns)
