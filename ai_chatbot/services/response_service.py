import json
import logging
import sys

import requests

from ai_chatbot.config import (
    CHATBOT_LOG_OLLAMA,
    CHATBOT_PRINT_LLM_ERRORS_TERMINAL,
    CHATBOT_USE_LLM_RESPONSE,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_TIMEOUT_SECONDS,
)
from ai_chatbot.prompts import RESPONSE_SYSTEM_PROMPT


class ResponseService:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.last_llm_error = ''

    def build_reply(self, intent: str, message: str, payload: dict) -> str:
        self.last_llm_error = ''
        template_reply = self._build_template(intent=intent, payload=payload)
        if template_reply:
            return template_reply

        if not CHATBOT_USE_LLM_RESPONSE:
            return self._default_fallback_response()

        if not self._ollama_enabled():
            self.last_llm_error = self._disabled_reason()
            self._print_terminal_error(self.last_llm_error)
            return self._default_fallback_response()

        llm_reply = self._build_with_llm(intent=intent, message=message, payload=payload)
        if llm_reply:
            return llm_reply
        return self._default_fallback_response()

    def _build_with_llm(self, intent: str, message: str, payload: dict) -> str | None:
        try:
            if CHATBOT_LOG_OLLAMA:
                self.logger.warning('OLLAMA response call start model=%s intent=%s', OLLAMA_MODEL, intent)

            prompt = (
                f"{RESPONSE_SYSTEM_PROMPT}\n\n"
                'Ban chi duoc su dung du lieu trong INPUT_JSON. Neu thieu thong tin, hay hoi nguoi dung bo sung ngan gon.\n\n'
                f"INPUT_JSON:\n{json.dumps({'intent': intent, 'message': message, 'data': payload}, ensure_ascii=False)}"
            )

            content = self._generate_with_ollama(prompt=prompt, temperature=0.4)
            if CHATBOT_LOG_OLLAMA:
                self.logger.warning('OLLAMA response call success intent=%s', intent)
            return (content or '').strip()
        except Exception as exc:
            self.last_llm_error = self._format_llm_error(exc)
            self._print_terminal_error(self.last_llm_error)
            if CHATBOT_LOG_OLLAMA:
                self.logger.warning('OLLAMA response call failed, fallback to default: %s', exc)
            return None

    def _generate_with_ollama(self, prompt: str, temperature: float) -> str:
        endpoint = f"{OLLAMA_BASE_URL.rstrip('/')}/api/generate"
        body = {
            'model': OLLAMA_MODEL,
            'prompt': prompt,
            'stream': False,
            'options': {
                'temperature': temperature,
            },
        }
        response = requests.post(endpoint, json=body, timeout=max(10, OLLAMA_TIMEOUT_SECONDS))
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
        return bool((OLLAMA_BASE_URL or '').strip() and (OLLAMA_MODEL or '').strip())

    def _disabled_reason(self) -> str:
        if not (OLLAMA_BASE_URL or '').strip():
            return 'Response LLM disabled: OLLAMA_BASE_URL missing'
        if not (OLLAMA_MODEL or '').strip():
            return 'Response LLM disabled: OLLAMA_MODEL missing'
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

    def _build_template(self, intent: str, payload: dict) -> str | None:
        movies = payload.get('movies') or []
        showtimes = payload.get('showtimes') or []
        profile_note = (payload.get('profile_note') or '').strip()

        if intent == 'recommend_movie':
            if not movies:
                return None
            top_titles = ', '.join(movie['title'] for movie in movies[:3])
            personalize_hint = f" Mình đang ưu tiên theo thói quen xem của bạn ({profile_note})." if profile_note else ''
            return f"Mình gợi ý cho bạn: {top_titles}.{personalize_hint} Bạn muốn mình lọc theo thời lượng hoặc suất chiếu tối nay luôn không?"

        if intent == 'movie_info':
            if not movies:
                return None
            movie = movies[0]
            trailer_msg = 'Có trailer kèm theo để bạn xem nhanh.' if movie.get('trailer_url') else 'Hiện chưa có trailer trong hệ thống.'
            return (
                f"{movie['title']} có thời lượng {movie['duration_minutes']} phút, phân loại {movie['rating']}. "
                f"{trailer_msg}"
            )

        if intent == 'showtime_query':
            if not showtimes:
                return None
            top = ', '.join(item['start_time_text'] for item in showtimes[:3])
            personalize_hint = ' Các suất đã được ưu tiên theo lịch sử đặt vé của bạn.' if profile_note else ''
            return f"Mình đã tìm được suất chiếu: {top}.{personalize_hint} Bạn có thể bấm Đặt vé ở suất phù hợp nhất."

        if intent == 'book_ticket':
            booking_message = (payload.get('booking_message') or '').strip()
            if not showtimes:
                return booking_message or None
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
