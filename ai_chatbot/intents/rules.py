"""
Rule-based intent classification patterns (Phase 1).
Dùng regex matching cho các câu hỏi đơn giản, không cần LLM.
"""

import re
import unicodedata
from .definitions import Intent, ExtractedEntities

# Mỗi rule: (compiled_regex_pattern, intent, entity_extractor_func or None)
# Patterns sẽ được match theo thứ tự — pattern đầu tiên match sẽ được dùng.

GREETING_PATTERNS = re.compile(
    r'(xin chào|hello|hi |hey|chào bạn|bot ơi|ê bot|halo|chào)',
    re.IGNORECASE
)

NOW_SHOWING_PATTERNS = re.compile(
    r'(đang chiếu|phim gì (có|đang)|bây giờ có|hiện (có|đang)|'
    r'phim nào đang|có phim gì|đang có phim|chiếu phim gì)',
    re.IGNORECASE
)

NOW_SHOWING_CITY_PATTERNS = re.compile(
    r'(có suất chiếu phim gì|phim gì đang chiếu|phim gì có suất)',
    re.IGNORECASE
)

COMING_SOON_PATTERNS = re.compile(
    r'(sắp chiếu|sắp ra (mắt|rạp)|sắp có|phim mới|'
    r'phim nào sắp|coming soon|sắp tới có)',
    re.IGNORECASE
)

COMING_SOON_CITY_PATTERNS = re.compile(
    r'(phim gì sắp chiếu|sắp chiếu phim gì|sắp có phim gì)',
    re.IGNORECASE
)

SHOWTIME_PATTERNS = re.compile(
    r'(lịch chiếu|lich chieu|chiếu lúc mấy|chieu luc may|suất chiếu|suat chieu|'
    r'giờ chiếu|gio chieu|mấy giờ chiếu|may gio chieu|'
    r'khi nào chiếu|khi nao chieu|chiếu khi nào|chieu khi nao|xuất chiếu|xuat chieu|'
    r'lịch phim|lich phim)',
    re.IGNORECASE
)


BOOK_TICKET_PATTERNS = re.compile(
    r'(đặt vé|book vé|mua vé)\s+.+|'
    r'(?<!giá\s)(?<!gia\s)(?:vé|ve)\s+(?!của tôi|đã đặt|bao nhiêu|giá|gia)(.+)',
    re.IGNORECASE
)

TICKET_PRICE_PATTERNS = re.compile(
    r'(giá vé|gia ve|vé bao nhiêu|ve bao nhieu|bao nhiêu tiền|bao nhieu tien|giá bao nhiêu|gia bao nhieu|'
    r'vé.*giá|ve.*gia|tiền vé|tien ve|phí vé|phi ve|giá cả|gia ca)',
    re.IGNORECASE
)

MY_BOOKINGS_PATTERNS = re.compile(
    r'(đơn đặt|vé của tôi|booking của|đơn hàng|lịch sử đặt|'
    r'vé đã đặt|đã book|my booking)',
    re.IGNORECASE
)


FAQ_PATTERNS = re.compile(
    r'(giờ mở cửa|chính sách|huỷ vé|hủy vé|hoàn tiền|'
    r'quy định|liên hệ|địa chỉ|ở đâu|hotline|điện thoại|'
    r'thanh toán|phương thức)',
    re.IGNORECASE
)

GENRE_PATTERNS = re.compile(
    r'(phim.*(hành động|kinh dị|hài|tình cảm|lãng mạn|hoạt hình|'
    r'viễn tưởng|khoa học|phiêu lưu|tâm lý|chiến tranh|anime)|'
    r'gợi ý.*phim|recommend|đề xuất)',
    re.IGNORECASE
)

# ── Movie name extraction (keyword-stripping approach) ──

STRIP_KEYWORDS = re.compile(
    r'^(tra|tìm|xem|cho|giúp|hỏi|về|cho tôi biết|cho biết|cho xem|'
    r'lịch chiếu|giờ chiếu|suất chiếu|giá vé|còn ghế|đặt vé|mua vé|vé|'
    r'chiếu lúc mấy|mấy giờ chiếu|bao nhiêu tiền|'
    r'phim|rạp|rap)\s*',
    re.IGNORECASE
)

STRIP_TAIL_KEYWORDS = re.compile(
    r'\s*(chiếu lúc mấy|mấy giờ|giá bao nhiêu|bao nhiêu|'
    r'giúp tui|giúp tôi|giúp mình|nha|nhé|nhe|đi|ơi|vậy|'
    r'không|hả|hã|à|ạ|luôn|với|cho tôi|cho tui|cho mình|'
    r'giúp em|giúp|hộ|dùm)\s*[?.!]*\s*$',
    re.IGNORECASE
)

CINEMA_TAIL_KEYWORDS = re.compile(
    r'\s*(có suất nào|suất nào|suat nao|suất chiếu|suat chieu|'
    r'lúc mấy|luc may|mấy giờ|may gio|không|khong)\s*[?.!]*\s*$',
    re.IGNORECASE
)

QUOTED_NAME = re.compile(r'["\u201c](.+?)["\u201d]')

# Trích xuất thể loại
GENRE_EXTRACTOR = re.compile(
    r'(hành động|kinh dị|hài|tình cảm|lãng mạn|hoạt hình|'
    r'viễn tưởng|khoa học|phiêu lưu|tâm lý|chiến tranh|anime|'
    r'drama|action|horror|comedy|romance|thriller)',
    re.IGNORECASE
)

# Trích xuất khu vực/thành phố (theo câu nói của người dùng)
CITY_PATTERNS = [
    r'hà nội', r'ha noi',
    r'hồ chí minh', r'ho chi minh', r'tp hcm', r'tphcm', r'sài gòn', r'sai gon',
    r'đà nẵng', r'da nang',
]

CITY_EXTRACTOR = re.compile(
    r'(?:\b(?:quận|khu vực|rạp\s*(?:ở|tại))\s*)?'
    r'(?P<city>' + r'|'.join(CITY_PATTERNS) + r')',
    re.IGNORECASE
)

CITY_TRAIL = re.compile(
    r'\s*(?:ở|tại)\s+(?P<city>' + r'|'.join(CITY_PATTERNS) + r')\s*$',
    re.IGNORECASE
)

# Trích xuất nhãn hiệu rạp
CINEMA_BRANDS = [
    r'cgv', r'lotte', r'galaxy', r'bhd', r'beta', r'cinestar'
]

CINEMA_EXTRACTOR = re.compile(
    r'(?P<brand>' + r'|'.join(CINEMA_BRANDS) + r')\s*'
    r'(?P<name>[a-zA-Z0-9\-\s]{0,30})',
    re.IGNORECASE
)

# Quy tắc phân loại, theo thứ tự ưu tiên
RULES = [
    (GREETING_PATTERNS, Intent.GREETING),
    # Specific action intents first (these contain explicit action keywords)
    (SHOWTIME_PATTERNS, Intent.SHOWTIMES),
    (BOOK_TICKET_PATTERNS, Intent.SHOWTIMES),
    (TICKET_PRICE_PATTERNS, Intent.TICKET_PRICE),
    (MY_BOOKINGS_PATTERNS, Intent.MY_BOOKINGS),
    # General browsing intents (broader patterns like "phim mới")
    (NOW_SHOWING_PATTERNS, Intent.NOW_SHOWING),
    (COMING_SOON_PATTERNS, Intent.COMING_SOON),
    (FAQ_PATTERNS, Intent.FAQ),
    (GENRE_PATTERNS, Intent.RECOMMEND_GENRE),
]

NO_SPACE_KEYWORDS = {
    Intent.SHOWTIMES: [
        "lichchieu", "suatchieu", "giochieu", "chieu luc may", "chieu luc may", "maygiochieu",
        "khinaochieu", "chieuxuat", "lichphim"
    ],
    Intent.TICKET_PRICE: [
        "giave", "vebaonhieu", "baonhieutien", "giabaonhieu", "tienve", "phive", "giaca"
    ],
    Intent.NOW_SHOWING: [
        "dangchieu", "phimgi", "phimnaodang", "cophimgi", "chieuphimgi"
    ],
    Intent.COMING_SOON: [
        "sapchieu", "phimmoi", "phimnaosap", "comingssoon", "saptco"
    ],
    Intent.MY_BOOKINGS: [
        "vedatoi", "donhang", "lichsudat", "mybooking"
    ],
}


def extract_movie_name(text: str) -> str | None:
    """
    Trích xuất tên phim từ message.
    Chiến lược:
      1. Nếu có dấu ngoặc kép -> lấy nội dung trong ngoặc
      2. Nếu có từ "phim" -> lấy mọi thứ sau "phim" rồi strip tail
      3. Strip prefix keywords -> nếu còn text -> đó là tên phim
    """
    cleaned = text.strip()

    # 1. Thử trích xuất từ dấu ngoặc kép
    quoted = QUOTED_NAME.search(cleaned)
    if quoted:
        name = quoted.group(1).strip()
        if len(name) >= 2:
            return name

    # 2. Tìm "phim <tên phim>" — lấy greedy mọi thứ sau "phim"
    phim_match = re.search(r'phim\s+(.+)', cleaned, re.IGNORECASE)
    if phim_match:
        name = phim_match.group(1).strip()
        name = STRIP_TAIL_KEYWORDS.sub('', name).strip()
        name = CITY_TRAIL.sub('', name).strip()
        if len(name) >= 2:
            return name

    # 3. Strip tất cả prefix keywords rồi xem còn gì
    remaining = cleaned
    prev = None
    while prev != remaining:
        prev = remaining
        remaining = STRIP_KEYWORDS.sub('', remaining, count=1).strip()

    remaining = STRIP_TAIL_KEYWORDS.sub('', remaining).strip()
    remaining = CITY_TRAIL.sub('', remaining).strip()
    if len(remaining) >= 2 and remaining.lower() != cleaned.lower():
        return remaining

    return None


def extract_genre(text: str) -> str | None:
    """Trích xuất thể loại phim từ message."""
    match = GENRE_EXTRACTOR.search(text)
    return match.group(1).strip() if match else None


def extract_city(text: str) -> str | None:
    """Trích xuất khu vực/thành phố từ message."""
    match = CITY_EXTRACTOR.search(text)
    return match.group('city').strip() if match else None


def extract_cinema_name(text: str) -> str | None:
    """Trích xuất tên rạp từ message."""
    match = CINEMA_EXTRACTOR.search(text)
    if not match:
        return None
    brand = match.group('brand').strip()
    name = (match.group('name') or '').strip()
    name = STRIP_TAIL_KEYWORDS.sub('', name).strip()
    name = CINEMA_TAIL_KEYWORDS.sub('', name).strip()
    return f"{brand} {name}".strip()


def classify_by_rules(text: str) -> tuple[Intent, ExtractedEntities, dict]:
    """
    Phân loại intent bằng rule-based regex patterns.
    Returns: (intent, entities)
    """
    normalized = re.sub(r"\s+", " ", text.lower().strip())
    normalized_nospace = normalized.replace(" ", "")
    normalized_ascii = _strip_diacritics(normalized)
    entities = ExtractedEntities()

    # Extract entities first
    entities.movie_name = extract_movie_name(text)
    entities.genre = extract_genre(text)
    entities.city = extract_city(text)
    entities.cinema_name = extract_cinema_name(text)

    if entities.city and NOW_SHOWING_CITY_PATTERNS.search(normalized):
        return Intent.NOW_SHOWING, entities, {"low_confidence": False}

    if entities.city and COMING_SOON_CITY_PATTERNS.search(normalized):
        return Intent.COMING_SOON, entities, {"low_confidence": False}

    # Nếu có tên phim nhưng không match pattern cụ thể nào
    # -> mặc định MOVIE_SEARCH
    has_movie_name = entities.movie_name is not None

    for pattern, intent in RULES:
        if pattern.search(normalized):
            low_confidence = False
            if not pattern.search(normalized_ascii) and pattern.search(normalized_ascii):
                low_confidence = True
            return intent, entities, {"low_confidence": low_confidence}

        keywords = NO_SPACE_KEYWORDS.get(intent, [])
        if keywords and any(k.replace(" ", "") in normalized_nospace for k in keywords):
            return intent, entities, {"low_confidence": True}

    # Nếu có tên phim -> cân nhắc MOVIE_SEARCH theo scoring
    if has_movie_name:
        if _should_movie_search(text, entities):
            return Intent.MOVIE_SEARCH, entities, {"low_confidence": False}
        return Intent.UNKNOWN, entities, {"low_confidence": False}

    return Intent.UNKNOWN, entities, {"low_confidence": False}


def _should_movie_search(text: str, entities: ExtractedEntities) -> bool:
    """Decide whether to treat message as MOVIE_SEARCH based on heuristic scoring."""
    normalized = text.strip()
    lowered = normalized.lower()
    tokens = [t for t in re.split(r"\s+", lowered) if t]

    search_score = 0
    intent_score = 0

    # Search signals
    if len(tokens) <= 4:
        search_score += 2
    if re.search(r"\d", normalized):
        search_score += 1
    if re.search(r"\b[A-Z][a-z]+", normalized):
        search_score += 1
    if "phim" in lowered and entities.movie_name:
        search_score += 1

    # Intent signals
    if re.search(r"(giá vé|gia ve|lịch chiếu|lich chieu|suất chiếu|suat chieu|đang chiếu|dang chieu|sắp chiếu|sap chieu|đặt vé|dat ve)", lowered):
        intent_score += 3
    if re.search(r"(tương tự|tuong tu|giống|giong|khác|khac|gợi ý|goi y|recommend)", lowered):
        intent_score += 2
    if re.search(r"(ở|o|tại|tai)\s+", lowered) and entities.city:
        intent_score += 1
    if re.search(r"(thể loại|the loai)", lowered) and entities.genre:
        intent_score += 1
    if re.search(r"(bạn có thể|ban co the|giúp|giup|làm sao|lam sao|có thể|co the)", lowered):
        intent_score += 1

    # Decision thresholds
    if intent_score >= search_score + 2:
        return False
    if search_score >= intent_score + 2:
        return True

    # Tie-breaker: short messages default to search
    return len(tokens) <= 3


def _strip_diacritics(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    stripped = "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn")
    return stripped
