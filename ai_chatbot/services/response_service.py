import json
import logging
import re
import sys
import time
import unicodedata

import requests

from ai_chatbot.config import (
    CHATBOT_LLM_COOLDOWN_SECONDS,
    CHATBOT_LLM_FALLBACK_MIN_MESSAGE_CHARS,
    CHATBOT_LLM_MAX_ACTIONS,
    CHATBOT_LLM_MAX_INPUT_CHARS,
    CHATBOT_LLM_MAX_MOVIES,
    CHATBOT_LLM_MAX_SHOWTIMES,
    CHATBOT_LOG_OLLAMA,
    CHATBOT_MAX_HISTORY,
    CHATBOT_PRINT_LLM_ERRORS_TERMINAL,
    CHATBOT_USE_LLM_RESPONSE,
    OLLAMA_BASE_URL,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_RESPONSE_MODEL,
    OLLAMA_RESPONSE_NUM_CTX,
    OLLAMA_RESPONSE_NUM_PREDICT,
    OLLAMA_RESPONSE_TIMEOUT_SECONDS,
)
from ai_chatbot.prompts import RESPONSE_SYSTEM_PROMPT


class ResponseService:
    _llm_blocked_until = 0.0

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.last_llm_error = ''

    def build_reply(
        self,
        intent: str,
        message: str,
        payload: dict,
        history: list[dict] | None = None,
        allow_llm: bool = True,
    ) -> str:
        self.last_llm_error = ''
        template_reply = self._build_template(intent=intent, payload=payload)
        if template_reply:
            return template_reply

        small_talk_reply = self._build_small_talk_template(message=message)
        if small_talk_reply:
            return small_talk_reply

        if not allow_llm or not CHATBOT_USE_LLM_RESPONSE:
            return self._default_fallback_response()

        if self._should_skip_fallback_llm(intent=intent, message=message, payload=payload):
            return self._default_fallback_response()

        if self._is_in_cooldown():
            self.last_llm_error = 'Response LLM cooldown active after recent timeout/connection failure'
            self._print_terminal_error(self.last_llm_error)
            return self._default_fallback_response()

        if not self._ollama_enabled():
            self.last_llm_error = self._disabled_reason()
            self._print_terminal_error(self.last_llm_error)
            return self._default_fallback_response()

        llm_reply = self._build_with_llm(intent=intent, message=message, payload=payload, history=history or [])
        if llm_reply:
            return llm_reply
        return self._default_fallback_response()

    def _build_with_llm(self, intent: str, message: str, payload: dict, history: list[dict]) -> str | None:
        started_at = time.perf_counter()
        try:
            if CHATBOT_LOG_OLLAMA:
                self.logger.warning('OLLAMA response call start model=%s intent=%s', OLLAMA_RESPONSE_MODEL, intent)

            compact_payload = self._compact_payload(payload)
            compact_history = self._compact_history(history)
            user_input = {
                'intent': intent,
                'message': (message or '').strip()[:CHATBOT_LLM_MAX_INPUT_CHARS],
                'history': compact_history,
                'data': compact_payload,
            }

            prompt = (
                f"{RESPONSE_SYSTEM_PROMPT}\n\n"
                'Ban chi duoc su dung du lieu trong INPUT_JSON. Neu thieu thong tin, hay hoi nguoi dung bo sung ngan gon.\n\n'
                f"INPUT_JSON:\n{json.dumps(user_input, ensure_ascii=False)}"
            )

            content = self._generate_with_ollama(prompt=prompt, temperature=0.25)
            if CHATBOT_LOG_OLLAMA:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                self.logger.warning(
                    'OLLAMA response call success model=%s intent=%s elapsed_ms=%d',
                    OLLAMA_RESPONSE_MODEL,
                    intent,
                    elapsed_ms,
                )
            return (content or '').strip()
        except Exception as exc:
            self.last_llm_error = self._format_llm_error(exc)
            self._print_terminal_error(self.last_llm_error)
            self._activate_cooldown_if_transient(exc)
            if CHATBOT_LOG_OLLAMA:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                self.logger.warning(
                    'OLLAMA response call failed model=%s elapsed_ms=%d, fallback to default: %s',
                    OLLAMA_RESPONSE_MODEL,
                    elapsed_ms,
                    exc,
                )
            return None

    def _generate_with_ollama(self, prompt: str, temperature: float) -> str:
        endpoint = f"{OLLAMA_BASE_URL.rstrip('/')}/api/generate"
        body = {
            'model': OLLAMA_RESPONSE_MODEL,
            'prompt': prompt,
            'stream': False,
            'keep_alive': OLLAMA_KEEP_ALIVE,
            'options': {
                'temperature': temperature,
                'num_predict': max(64, OLLAMA_RESPONSE_NUM_PREDICT),
                'num_ctx': max(1024, OLLAMA_RESPONSE_NUM_CTX),
            },
        }
        response = requests.post(endpoint, json=body, timeout=max(8, OLLAMA_RESPONSE_TIMEOUT_SECONDS))
        response.raise_for_status()
        payload = response.json()
        content = (payload.get('response') or '').strip()
        if not content:
            raise ValueError('Ollama returned empty content')
        return content

    def _print_terminal_error(self, message: str) -> None:
        if not CHATBOT_PRINT_LLM_ERRORS_TERMINAL or not message:
            return
        print(f'[AI_CHATBOT][RESPONSE][LLM_ERROR] {message}', file=sys.stderr, flush=True)

    def _ollama_enabled(self) -> bool:
        return bool((OLLAMA_BASE_URL or '').strip() and (OLLAMA_RESPONSE_MODEL or '').strip())

    def _disabled_reason(self) -> str:
        if not (OLLAMA_BASE_URL or '').strip():
            return 'Response LLM disabled: OLLAMA_BASE_URL missing'
        if not (OLLAMA_RESPONSE_MODEL or '').strip():
            return 'Response LLM disabled: OLLAMA_RESPONSE_MODEL missing'
        return 'Response LLM disabled: Ollama client initialization failed'

    def _format_llm_error(self, exc: Exception) -> str:
        if isinstance(exc, requests.exceptions.ConnectionError):
            return f'Ollama connection failed at {OLLAMA_BASE_URL}'
        if isinstance(exc, requests.exceptions.Timeout):
            return 'Ollama request timeout'
        if isinstance(exc, requests.exceptions.HTTPError):
            status = exc.response.status_code if exc.response is not None else 'unknown'
            return f'Ollama HTTP error ({status})'

        raw = f'{type(exc).__name__}: {exc}'
        return raw[:220]

    def _compact_payload(self, payload: dict) -> dict:
        movies: list[dict] = []
        for movie in (payload.get('movies') or [])[:max(1, CHATBOT_LLM_MAX_MOVIES)]:
            if not isinstance(movie, dict):
                continue
            movies.append({
                'title': (movie.get('title') or '')[:80],
                'genre': (movie.get('genre') or '')[:40],
                'duration_minutes': movie.get('duration_minutes'),
                'rating': movie.get('rating'),
                'trailer_url': movie.get('trailer_url') or '',
            })

        showtimes: list[dict] = []
        for item in (payload.get('showtimes') or [])[:max(1, CHATBOT_LLM_MAX_SHOWTIMES)]:
            if not isinstance(item, dict):
                continue
            showtimes.append({
                'movie_title': (item.get('movie_title') or '')[:80],
                'start_time_text': item.get('start_time_text') or '',
                'cinema_name': (item.get('cinema_name') or '')[:80],
                'booking_url': item.get('booking_url') or '',
            })

        actions: list[dict] = []
        for action in (payload.get('actions') or [])[:max(1, CHATBOT_LLM_MAX_ACTIONS)]:
            if not isinstance(action, dict):
                continue
            actions.append({
                'type': action.get('type') or '',
                'label': (action.get('label') or '')[:80],
                'url': action.get('url') or '',
            })

        return {
            'movies': movies,
            'showtimes': showtimes,
            'actions': actions,
            'booking_message': (payload.get('booking_message') or '')[:160],
            'profile_note': (payload.get('profile_note') or '')[:120],
        }

    def _compact_history(self, history: list[dict]) -> list[dict]:
        if not history:
            return []

        max_messages = max(2, min(8, CHATBOT_MAX_HISTORY * 2))
        compacted: list[dict] = []
        for item in history[-max_messages:]:
            if not isinstance(item, dict):
                continue
            role = item.get('role')
            content = (item.get('content') or '').strip()
            if role not in {'user', 'assistant'} or not content:
                continue
            compacted.append({'role': role, 'content': content[:CHATBOT_LLM_MAX_INPUT_CHARS]})
        return compacted

    def _build_small_talk_template(self, message: str) -> str | None:
        normalized = self._normalize(message)

        if self._contains_any_phrase(normalized, {'xin chao', 'chao ban', 'hello', 'hi'}):
            return 'Chao ban. Minh co the goi y phim, tim lich chieu va dat ve nhanh cho ban.'

        if self._contains_any_phrase(normalized, {'cam on', 'thanks', 'thank you'}):
            return 'Rat vui duoc ho tro ban. Neu can, minh co the goi y suat chieu phu hop ngay bay gio.'

        if self._contains_any_phrase(normalized, {'tam biet', 'bye', 'hen gap lai'}):
            return 'Hen gap lai ban. Khi can dat ve, cu nhan minh bat ky luc nao.'

        return None

    def _should_skip_fallback_llm(self, intent: str, message: str, payload: dict) -> bool:
        if intent != 'fallback':
            return False

        has_structured_data = bool((payload.get('movies') or []) or (payload.get('showtimes') or []) or (payload.get('actions') or []))
        if has_structured_data:
            return False

        return len((message or '').strip()) < max(4, CHATBOT_LLM_FALLBACK_MIN_MESSAGE_CHARS)

    def _normalize(self, value: str) -> str:
        lowered = (value or '').lower().strip()
        lowered = lowered.replace('đ', 'd')
        normalized = unicodedata.normalize('NFD', lowered)
        return ''.join(char for char in normalized if unicodedata.category(char) != 'Mn')

    def _contains_any_phrase(self, text: str, phrases: set[str]) -> bool:
        return any(self._contains_phrase(text, phrase) for phrase in phrases)

    def _contains_phrase(self, text: str, phrase: str) -> bool:
        if not text or not phrase:
            return False
        pattern = rf'(?<!\w){re.escape(phrase)}(?!\w)'
        return re.search(pattern, text) is not None

    def _is_in_cooldown(self) -> bool:
        return time.time() < self.__class__._llm_blocked_until

    def _activate_cooldown_if_transient(self, exc: Exception) -> None:
        if CHATBOT_LLM_COOLDOWN_SECONDS <= 0:
            return
        if isinstance(exc, (requests.exceptions.ConnectionError, requests.exceptions.Timeout)):
            self.__class__._llm_blocked_until = time.time() + CHATBOT_LLM_COOLDOWN_SECONDS

    def _build_template(self, intent: str, payload: dict) -> str | None:
        movies = payload.get('movies') or []
        showtimes = payload.get('showtimes') or []
        profile_note = (payload.get('profile_note') or '').strip()

        if intent == 'recommend_movie':
            if not movies:
                return 'Minh chua tim duoc phim phu hop theo yeu cau nay. Ban thu them the loai hoac khung gio muon xem nhe.'
            top_titles = ', '.join(movie['title'] for movie in movies[:3])
            personalize_hint = f" Mình đang ưu tiên theo thói quen xem của bạn ({profile_note})." if profile_note else ''
            return f"Mình gợi ý cho bạn: {top_titles}.{personalize_hint} Bạn muốn mình lọc theo thời lượng hoặc suất chiếu tối nay luôn không?"

        if intent == 'movie_info':
            if not movies:
                return 'Minh chua tim thay phim ban dang hoi. Ban gui lai ten phim chinh xac hoac ten gan dung de minh tra nhanh nhe.'
            movie = movies[0]
            trailer_msg = 'Có trailer kèm theo để bạn xem nhanh.' if movie.get('trailer_url') else 'Hiện chưa có trailer trong hệ thống.'
            return (
                f"{movie['title']} có thời lượng {movie['duration_minutes']} phút, phân loại {movie['rating']}. "
                f"{trailer_msg}"
            )

        if intent == 'showtime_query':
            if not showtimes:
                if movies:
                    top_titles = ', '.join(movie['title'] for movie in movies[:3])
                    return (
                        f"Hien tai chua co suat chieu phu hop trong khung ban hoi. "
                        f"Dang co cac phim: {top_titles}. Ban muon minh kiem tra suat toi nay hay ngay mai?"
                    )
                return (
                    'Hien tai minh chua tim thay suat chieu phu hop. '
                    'Ban thu cho minh ten phim cu the hoac doi ngay sang ngay mai nhe.'
                )
            top = ', '.join(item['start_time_text'] for item in showtimes[:3])
            personalize_hint = ' Các suất đã được ưu tiên theo lịch sử đặt vé của bạn.' if profile_note else ''
            return f"Mình đã tìm được suất chiếu: {top}.{personalize_hint} Bạn có thể bấm Đặt vé ở suất phù hợp nhất."

        if intent == 'book_ticket':
            booking_message = (payload.get('booking_message') or '').strip()
            if not showtimes:
                return booking_message or 'Minh chua thay suat chieu phu hop de dat ve ngay bay gio. Ban muon doi khung gio hoac phim khac khong?'
            first = showtimes[0]
            personalize_hint = ' Mình đã ưu tiên rạp/khung giờ bạn thường chọn.' if profile_note else ''
            prefix = f"{booking_message} " if booking_message else ''
            return (
                f"{prefix}Mình đã chuẩn bị các suất chiếu để bạn đặt vé. "
                f"Gợi ý nhanh: {first['movie_title']} lúc {first['start_time_text']} tại {first['cinema_name']}.{personalize_hint}"
            )

        return None

    def _default_fallback_response(self) -> str:
        return (
            'Mình có thể giúp bạn gợi ý phim, tra cứu lịch chiếu và đặt vé nhanh. '
            'Bạn thử nhắn: "Gợi ý phim kinh dị tối nay" hoặc "Đặt cho tôi 2 vé phim Batman lúc 7h".'
        )
