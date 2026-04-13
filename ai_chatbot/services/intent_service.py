import json
import logging
import re
import sys
import time
import unicodedata
from datetime import date, timedelta

import requests

from ai_chatbot.config import (
    CHATBOT_LLM_COOLDOWN_SECONDS,
    CHATBOT_LLM_FALLBACK_MIN_MESSAGE_CHARS,
    CHATBOT_LLM_MAX_INPUT_CHARS,
    CHATBOT_LOG_OLLAMA,
    CHATBOT_MAX_HISTORY,
    CHATBOT_PRINT_LLM_ERRORS_TERMINAL,
    CHATBOT_USE_LLM_INTENT,
    OLLAMA_BASE_URL,
    OLLAMA_INTENT_MODEL,
    OLLAMA_INTENT_NUM_CTX,
    OLLAMA_INTENT_NUM_PREDICT,
    OLLAMA_INTENT_TIMEOUT_SECONDS,
    OLLAMA_KEEP_ALIVE,
)
from ai_chatbot.prompts import INTENT_PARSER_SYSTEM_PROMPT
from ai_chatbot.schemas import ParsedIntent


class IntentService:
    _llm_blocked_until = 0.0

    GENERIC_MOVIE_WORDS = {
        'nao', 'gi', 'nay', 'kia', 'do', 'dang', 'co', 'nhung', 'phim', 'toi', 'hom', 'nay',
        'luc', 'may', 'bao', 'lau', 'thoi', 'luong', 'lich', 'chieu', 'suat', 've',
    }

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.last_llm_error = ''

    def parse_intent(self, message: str, history: list[dict] | None = None) -> ParsedIntent:
        self.last_llm_error = ''
        parsed_with_rules = self._parse_with_rules(message)
        if not CHATBOT_USE_LLM_INTENT:
            return parsed_with_rules

        if parsed_with_rules.intent != 'fallback':
            return parsed_with_rules

        if self._should_skip_llm_fallback(message):
            return parsed_with_rules

        if self._is_in_cooldown():
            self.last_llm_error = 'Intent LLM cooldown active after recent timeout/connection failure'
            self._print_terminal_error(self.last_llm_error)
            return parsed_with_rules

        if not self._ollama_enabled():
            self.last_llm_error = self._disabled_reason()
            self._print_terminal_error(self.last_llm_error)
            return parsed_with_rules

        llm_result = self._parse_with_llm(message=message, history=history or [])
        if llm_result is not None:
            return llm_result
        return parsed_with_rules

    def _parse_with_llm(self, message: str, history: list[dict]) -> ParsedIntent | None:
        started_at = time.perf_counter()
        user_payload = {
            'message': (message or '').strip()[:CHATBOT_LLM_MAX_INPUT_CHARS],
            'history': self._compact_history(history),
        }
        try:
            if CHATBOT_LOG_OLLAMA:
                self.logger.warning('OLLAMA intent call start model=%s', OLLAMA_INTENT_MODEL)

            prompt = (
                f"{INTENT_PARSER_SYSTEM_PROMPT}\n\n"
                f"INPUT_JSON:\n{json.dumps(user_payload, ensure_ascii=False)}"
            )

            content = self._generate_with_ollama(prompt=prompt, temperature=0.0, response_format='json')
            parsed = json.loads(content)
            intent = parsed.get('intent', 'fallback')
            confidence = float(parsed.get('confidence', 0.0))
            entities = parsed.get('entities') if isinstance(parsed.get('entities'), dict) else {}
            if intent not in {'recommend_movie', 'movie_info', 'showtime_query', 'book_ticket', 'fallback'}:
                intent = 'fallback'
            if CHATBOT_LOG_OLLAMA:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                self.logger.warning(
                    'OLLAMA intent call success model=%s intent=%s confidence=%.2f elapsed_ms=%d',
                    OLLAMA_INTENT_MODEL,
                    intent,
                    confidence,
                    elapsed_ms,
                )
            return ParsedIntent(intent=intent, confidence=max(0.0, min(1.0, confidence)), entities=entities)
        except Exception as exc:
            self.last_llm_error = self._format_llm_error(exc)
            self._print_terminal_error(self.last_llm_error)
            self._activate_cooldown_if_transient(exc)
            if CHATBOT_LOG_OLLAMA:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                self.logger.warning(
                    'OLLAMA intent call failed model=%s elapsed_ms=%d, fallback to rules: %s',
                    OLLAMA_INTENT_MODEL,
                    elapsed_ms,
                    exc,
                )
            return None

    def _generate_with_ollama(self, prompt: str, temperature: float, response_format: str | None = None) -> str:
        endpoint = f"{OLLAMA_BASE_URL.rstrip('/')}/api/generate"
        body: dict = {
            'model': OLLAMA_INTENT_MODEL,
            'prompt': prompt,
            'stream': False,
            'keep_alive': OLLAMA_KEEP_ALIVE,
            'options': {
                'temperature': temperature,
                'num_predict': max(32, OLLAMA_INTENT_NUM_PREDICT),
                'num_ctx': max(512, OLLAMA_INTENT_NUM_CTX),
            },
        }
        if response_format:
            body['format'] = response_format

        response = requests.post(endpoint, json=body, timeout=max(5, OLLAMA_INTENT_TIMEOUT_SECONDS))
        response.raise_for_status()
        payload = response.json()
        content = (payload.get('response') or '').strip()
        if not content:
            raise ValueError('Ollama returned empty content')
        return self._strip_fenced_json(content)

    def _print_terminal_error(self, message: str) -> None:
        if not CHATBOT_PRINT_LLM_ERRORS_TERMINAL or not message:
            return
        print(f'[AI_CHATBOT][INTENT][LLM_ERROR] {message}', file=sys.stderr, flush=True)

    def _ollama_enabled(self) -> bool:
        return bool((OLLAMA_BASE_URL or '').strip() and (OLLAMA_INTENT_MODEL or '').strip())

    def _disabled_reason(self) -> str:
        if not (OLLAMA_BASE_URL or '').strip():
            return 'Intent LLM disabled: OLLAMA_BASE_URL missing'
        if not (OLLAMA_INTENT_MODEL or '').strip():
            return 'Intent LLM disabled: OLLAMA_INTENT_MODEL missing'
        return 'Intent LLM disabled: Ollama client initialization failed'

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

    def _strip_fenced_json(self, text: str) -> str:
        cleaned = text.strip()
        cleaned = re.sub(r'^```json\s*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'^```\s*', '', cleaned)
        cleaned = re.sub(r'\s*```$', '', cleaned)
        return cleaned.strip()

    def _compact_history(self, history: list[dict]) -> list[dict]:
        if not history:
            return []

        max_messages = max(2, min(12, CHATBOT_MAX_HISTORY * 2))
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

    def _should_skip_llm_fallback(self, message: str) -> bool:
        normalized = self._normalize(message)
        message_len = len((message or '').strip())
        if message_len < max(4, CHATBOT_LLM_FALLBACK_MIN_MESSAGE_CHARS) and not self._has_domain_keywords(normalized):
            return True

        small_talk_tokens = {
            'xin chao',
            'chao ban',
            'hello',
            'hi',
            'cam on',
            'thanks',
            'thank you',
            'tam biet',
            'bye',
            'hen gap lai',
        }
        return self._contains_any_phrase(normalized, small_talk_tokens) and not self._has_domain_keywords(normalized)

    def _has_domain_keywords(self, normalized: str) -> bool:
        domain_tokens = {
            'phim',
            'lich chieu',
            'suat chieu',
            'dat ve',
            'mua ve',
            'rap',
            'showtime',
            'trailer',
        }
        return self._contains_any_phrase(normalized, domain_tokens)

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

    def _parse_with_rules(self, message: str) -> ParsedIntent:
        norm = self._normalize(message)
        entities = self._extract_entities(message=message, normalized=norm)

        intent = 'fallback'
        confidence = 0.45

        booking_patterns = [
            r'\bdat\b.{0,24}\bve\b',
            r'\bmua\b.{0,24}\bve\b',
            r'\bbook\b',
            r'\bgiu\b.*\bcho\b',
            r'\bgiu\b.*\bve\b',
            r'\bcho\s*(toi|minh|anh|chi|em)\s*\d+\s*ve\b',
            r'\bthanh\s*toan\b',
        ]
        showtime_patterns = [
            r'\blich\s*chieu\b',
            r'\bsuat\s*chieu\b',
            r'\bchieu\s*luc\b',
            r'\bchieu\s*(may\s*gio|khi\s*nao)\b',
            r'\bdang\s*chieu\b',
            r'\bhom\s*nay\s*co\s*phim\s*gi\b',
            r'\bhom\s*nay\s*co\s*phim\s*gi\s*dang\s*chieu\b',
            r'\bco\s*phim\s*gi\s*dang\s*chieu\b',
            r'\bphim\s*gi\s*dang\s*chieu\b',
            r'\bdang\s*chieu\s*phim\s*gi\b',
            r'\bphim\s*nao\s*dang\s*chieu\b',
            r'\bco\s*suat\s*nao\b',
            r'\bco\s*suat\b.*\bphim\b',
            r'\bphim\s*nao\b.*\bco\s*suat\b',
            r'\bshowtime\b',
        ]
        movie_info_patterns = [
            r'\bbao\s*lau\b',
            r'\bthoi\s*luong\b',
            r'\bnoi\s*dung\b',
            r'\btrailer\b',
            r'\brating\b',
            r'\bxep\s*hang\b',
            r'\bdien\s*vien\b',
            r'\bdao\s*dien\b',
            r'\btom\s*tat\b',
            r'\breview\b',
        ]
        recommend_patterns = [
            r'\bgoi\s*y\b',
            r'\bde\s*xuat\b',
            r'\bco\s*phim\s*nao\b',
            r'\bdang\s*co\s*nhung\s*phim\s*nao\b',
            r'\bxem\s*phim\s*gi\b',
            r'\bxem\s*gi\b',
            r'\bphim\s*nao\s*hay\b',
            r'\bnen\s*xem\b',
            r'\btu\s*van\b',
            r'\bgiong\b',
        ]

        if self._matches_any(norm, booking_patterns):
            intent = 'book_ticket'
            confidence = 0.9
        elif self._matches_any(norm, showtime_patterns):
            intent = 'showtime_query'
            confidence = 0.85
        elif self._matches_any(norm, movie_info_patterns):
            intent = 'movie_info'
            confidence = 0.8
        elif self._matches_any(norm, recommend_patterns):
            intent = 'recommend_movie'
            confidence = 0.8
        elif 'phim' in norm and any(key in norm for key in ['dang chieu', 'hom nay', 'toi nay', 'ngay mai', 'lich chieu', 'suat chieu']):
            intent = 'showtime_query'
            confidence = 0.75
        elif 'suat' in norm and any(key in norm for key in ['hom nay', 'toi nay', 'ngay mai', 'mai', 'ngay kia']):
            intent = 'showtime_query'
            confidence = 0.72
        elif 'phim' in norm:
            intent = 'recommend_movie'
            confidence = 0.65

        if not entities.get('movie_title') and 'phim nay' in norm:
            entities['movie_title'] = ''

        return ParsedIntent(intent=intent, confidence=confidence, entities=entities)

    def _extract_entities(self, message: str, normalized: str) -> dict:
        entities: dict = {
            'genre': '',
            'mood': '',
            'movie_title': '',
            'reference_movie': '',
            'datetime': '',
            'time': '',
            'ticket_quantity': 0,
            'max_duration': 0,
        }

        genre_map = {
            'hanh dong': [r'\bhanh\s*dong\b', r'\baction\b', r'\bsieu\s*anh\s*hung\b'],
            'kinh di': [r'\bkinh\s*di\b', r'\bhorror\b', r'\bphim\s*ma\b', r'\bma\b'],
            'hai': [r'\bhai\b', r'\bcomedy\b', r'\bvui\b'],
            'vien tuong': [r'\bvien\s*tuong\b', r'\bsci\s*-?\s*fi\b'],
            'lang man': [r'\blang\s*man\b', r'\btinh\s*cam\b', r'\bromance\b'],
            'hoat hinh': [r'\bhoat\s*hinh\b', r'\banime\b', r'\banimation\b'],
        }
        for genre, patterns in genre_map.items():
            if self._matches_any(normalized, patterns):
                entities['genre'] = genre
                break

        mood_map = {
            'vui': ['vui', 'thu gian', 'giai tri'],
            'gay can': ['cang thang', 'gay can', 'kich tinh'],
            'nhe nhang': ['nhe nhang', 'de chiu'],
            'cam dong': ['cam dong', 'sau lang'],
        }
        for mood, keywords in mood_map.items():
            if any(keyword in normalized for keyword in keywords):
                entities['mood'] = mood
                break

        if 'hom nay' in normalized:
            entities['datetime'] = 'today'
        elif 'toi nay' in normalized:
            entities['datetime'] = 'tonight'
        elif 'ngay mai' in normalized or self._contains_phrase(normalized, 'mai'):
            entities['datetime'] = 'tomorrow'
        elif 'ngay kia' in normalized:
            entities['datetime'] = (date.today() + timedelta(days=2)).isoformat()
        else:
            explicit_date = self._extract_explicit_date(normalized)
            if explicit_date:
                entities['datetime'] = explicit_date

        hhmm_match = re.search(r'\b([01]?\d|2[0-3])\s*[:h]\s*([0-5]\d)\b', normalized)
        if hhmm_match:
            entities['time'] = f"{int(hhmm_match.group(1)):02d}:{hhmm_match.group(2)}"
        else:
            time_match = re.search(r'\b([01]?\d|2[0-3])\s*(h|gio)\b', normalized)
            if time_match:
                entities['time'] = f"{int(time_match.group(1)):02d}:00"

        qty_match = re.search(r'(\d+)\s*(ve|ve\b)', normalized)
        if qty_match:
            entities['ticket_quantity'] = int(qty_match.group(1))

        duration_match = re.search(r'(khong qua|toi da|duoi)\s*(\d+)\s*(phut|gio|h)', normalized)
        if duration_match:
            value = int(duration_match.group(2))
            unit = duration_match.group(3)
            entities['max_duration'] = value * 60 if unit in {'gio', 'h'} else value

        quoted_movie = re.search(r'"([^"]+)"|\'([^\']+)\'', message)
        if quoted_movie:
            entities['movie_title'] = (quoted_movie.group(1) or quoted_movie.group(2) or '').strip()

        if not entities['movie_title']:
            similar_match = re.search(r'giong\s+([\w\-\s:]+)', normalized)
            if similar_match:
                entities['reference_movie'] = similar_match.group(1).strip().title()

        if not entities['movie_title']:
            movie_tail = re.search(r'phim\s+([\w\-\s:]{2,50})', message, re.IGNORECASE)
            if movie_tail:
                candidate = movie_tail.group(1).strip(' ?!,.')
                candidate = self._cleanup_movie_title(candidate)
                if candidate:
                    entities['movie_title'] = candidate

        if not entities['movie_title']:
            ticket_tail = re.search(r've\s+([\w\-\s:]{2,50})', normalized, re.IGNORECASE)
            if ticket_tail:
                candidate = ticket_tail.group(1).strip(' ?!,.')
                candidate = self._cleanup_movie_title(candidate)
                if candidate:
                    entities['movie_title'] = candidate

        if not entities['movie_title']:
            watch_tail = re.search(r'xem\s+([\w\-\s:]{2,50})', message, re.IGNORECASE)
            if watch_tail:
                candidate = watch_tail.group(1).strip(' ?!,.')
                candidate = self._cleanup_movie_title(candidate)
                if candidate:
                    entities['movie_title'] = candidate

        entities['movie_title'] = self._cleanup_movie_title(entities.get('movie_title', ''))
        if entities['movie_title'] and entities['movie_title'].lower() == entities.get('genre', ''):
            entities['movie_title'] = ''

        return entities

    def _extract_explicit_date(self, normalized: str) -> str:
        match = re.search(r'\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b', normalized)
        if not match:
            return ''

        day = int(match.group(1))
        month = int(match.group(2))
        year_raw = match.group(3)

        if year_raw:
            year = int(year_raw)
            if year < 100:
                year += 2000
            try:
                return date(year, month, day).isoformat()
            except ValueError:
                return ''

        # Keep dd/mm format so ShowtimeService can infer nearest valid year.
        try:
            _ = date(date.today().year, month, day)
            return f'{day:02d}/{month:02d}'
        except ValueError:
            return ''

    def _cleanup_movie_title(self, raw_title: str) -> str:
        if not raw_title:
            return ''

        title = raw_title.strip().strip('"\'')
        title_norm = self._normalize(title)

        title_norm = re.sub(
            r'\b(bao\s*lau|thoi\s*luong|noi\s*dung|chieu\s*luc\s*may|luc\s*may|luc\s*\d{1,2}(?::\d{2})?\s*(h|gio)|dang\s*chieu|hom\s*nay|toi\s*nay|ngay\s*mai)\b.*$',
            '',
            title_norm,
        ).strip()
        title_norm = re.sub(r'^(la|co|gi|nao)\s+', '', title_norm).strip()
        title_norm = re.sub(r'\s+', ' ', title_norm).strip(' ?!,.')

        if not title_norm:
            return ''

        words = title_norm.split()
        if len(words) <= 2 and all(word in self.GENERIC_MOVIE_WORDS for word in words):
            return ''

        if len(words) > 8:
            return ''

        return title_norm

    def _matches_any(self, text: str, patterns: list[str]) -> bool:
        return any(re.search(pattern, text) for pattern in patterns)

    def _normalize(self, value: str) -> str:
        lowered = value.lower().strip()
        lowered = lowered.replace('đ', 'd')
        normalized = unicodedata.normalize('NFD', lowered)
        normalized = ''.join(char for char in normalized if unicodedata.category(char) != 'Mn')
        return normalized
