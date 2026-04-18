"""
LLMClient — wrapper gọi Ollama local API.
Ollama server mặc định: http://localhost:11434
"""

import json
import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Gọi Ollama REST API cho intent classification và response generation."""

    def __init__(self):
        self.base_url = getattr(settings, 'OLLAMA_BASE_URL', 'http://localhost:11434')
        self.model = getattr(settings, 'OLLAMA_MODEL', 'gemma3:4b')
        self.timeout = getattr(settings, 'OLLAMA_TIMEOUT_SECONDS', 30)

    CLASSIFY_PROMPT = """\
Bạn là trợ lý AI của rạp chiếu phim CinemaX. Phân tích câu hỏi sau và trả về \
ĐÚNG định dạng JSON (không giải thích thêm, không markdown):
{{
  "intent": "<intent_name>",
  "entities": {{
    "movie_name": null,
    "genre": null,
    "date": null,
    "cinema_name": null,
        "city": null,
        "seat_category": null
  }}
}}

Danh sách intent hợp lệ:
greeting, now_showing, coming_soon, movie_search, showtimes,
ticket_price, my_bookings,
recommend_genre, recommend_personal, faq, unknown

Câu hỏi của người dùng: "{message}"

Lưu ý trích xuất:
- city: tên khu vực/quận/thành phố (vd: "Thủ Đức", "Quận 1", "Gò Vấp").
- cinema_name: tên rạp hoặc thương hiệu rạp + địa điểm (vd: "CGV Landmark", "Lotte Gò Vấp").
"""

    RESPONSE_PROMPT = """\
Bạn là trợ lý thân thiện của rạp chiếu phim CinemaX.
Dựa vào thông tin sau, hãy trả lời ngắn gọn, thân thiện bằng tiếng Việt.
Sử dụng emoji phù hợp. Không dùng markdown heading.

{context}
"""

    def classify(self, message: str, history: list = None) -> dict:
        """Phân loại intent + extract entities qua Ollama."""
        prompt = self.CLASSIFY_PROMPT.format(message=message)
        raw = self._call(prompt, num_predict=256, temperature=0.1)

        if not raw:
            return {"intent": "unknown", "entities": {}}

        try:
            # gemma3 đôi khi bọc JSON trong ```json ... ```
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[-1]  # bỏ dòng ```json
            if cleaned.endswith("```"):
                cleaned = cleaned.rsplit("```", 1)[0]
            cleaned = cleaned.strip()
            return json.loads(cleaned)
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning("LLM JSON parse error: %s | raw: %s", e, raw[:200])
            return {"intent": "unknown", "entities": {}}

    def generate_response(self, context: str) -> str:
        """Sinh câu trả lời tự nhiên tiếng Việt từ data context."""
        prompt = self.RESPONSE_PROMPT.format(context=context)
        result = self._call(prompt, num_predict=512, temperature=0.4)
        return result.strip() if result else ""

    def is_available(self) -> bool:
        """Kiểm tra Ollama server có đang chạy không."""
        try:
            resp = requests.get(
                f"{self.base_url}/api/tags", timeout=3
            )
            return resp.status_code == 200
        except requests.RequestException:
            return False

    def _call(self, prompt: str, num_predict: int = 512, temperature: float = 0.2) -> str:
        """Gọi Ollama REST API (non-streaming)."""
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": num_predict,
            }
        }
        try:
            resp = requests.post(url, json=payload, timeout=self.timeout)
            resp.raise_for_status()
            return resp.json().get("response", "")
        except requests.Timeout:
            logger.warning("Ollama timeout after %ds", self.timeout)
            return ""
        except requests.RequestException as e:
            logger.warning("Ollama request error: %s", e)
            return ""
