"""
ResponseFormatter -- dong goi data thanh cau tra loi than thien cho user.
Phase 1: template-based (string format)
Phase 2+: LLM-assisted cho unknown hoac cau tra loi phuc tap
"""

import logging
from django.conf import settings

from ..intents.definitions import Intent, ExtractedEntities
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class ResponseFormatter:
    """Format response text tu intent + data."""

    def __init__(self):
        self.use_llm = getattr(settings, 'CHATBOT_USE_LLM', False)
        self.llm = LLMClient() if self.use_llm else None

    def format(self, intent: Intent, data: dict, entities: ExtractedEntities = None) -> str:
        """
        Chuyen doi data thanh cau tra loi text.
        Returns: formatted response string
        """
        formatter_map = {
            Intent.GREETING: self._format_greeting,
            Intent.NOW_SHOWING: self._format_now_showing,
            Intent.COMING_SOON: self._format_coming_soon,
            Intent.MOVIE_SEARCH: self._format_movie_search,
            Intent.SHOWTIMES: self._format_showtimes,
            Intent.TICKET_PRICE: self._format_ticket_price,
            Intent.MY_BOOKINGS: self._format_my_bookings,
            Intent.RECOMMEND_GENRE: self._format_genre_recommend,
            Intent.FAQ: self._format_faq,
            Intent.UNKNOWN: self._format_unknown,
        }

        formatter = formatter_map.get(intent, self._format_unknown)
        return formatter(data, entities)

    # -- Format methods --

    def _format_greeting(self, data: dict, entities: ExtractedEntities) -> str:
        return (
            "\U0001f44b Xin ch\u00e0o! T\u00f4i l\u00e0 tr\u1ee3 l\u00fd CinemaX.\n"
            "T\u00f4i c\u00f3 th\u1ec3 gi\u00fap b\u1ea1n:\n"
            "\U0001f3ac Xem phim \u0111ang chi\u1ebfu / s\u1eafp chi\u1ebfu\n"
            "\U0001f550 Tra l\u1ecbch chi\u1ebfu, gi\u00e1 v\u00e9\n"
            "\U0001f39f\ufe0f Xem \u0111\u01a1n \u0111\u1eb7t v\u00e9\n\n"
            "H\u00e3y h\u1ecfi t\u00f4i b\u1ea5t c\u1ee9 \u0111i\u1ec1u g\u00ec!"
        )

    def _format_now_showing(self, data: dict, entities: ExtractedEntities) -> str:
        movies = data.get("movies", [])
        if not movies:
            if entities and entities.city:
                return (
                    f"\U0001f4ed Hi\u1ec7n t\u1ea1i ch\u01b0a c\u00f3 phim \u0111ang chi\u1ebfu t\u1ea1i **{entities.city}**."
                )
            return "\U0001f614 Hi\u1ec7n t\u1ea1i ch\u01b0a c\u00f3 phim n\u00e0o \u0111ang chi\u1ebfu. H\u00e3y quay l\u1ea1i sau nh\u00e9!"

        title = "Phim \u0111ang chi\u1ebfu"
        if entities and entities.city:
            title = f"Phim \u0111ang chi\u1ebfu t\u1ea1i {entities.city}"
        lines = [f"\U0001f3ac **{title}:**\n"]
        for i, m in enumerate(movies, 1):
            lines.append(
                f"{i}. **{m['title']}** \u2014 {m['genre']} \u2022 {m['duration']} \u2022 {m['rating']}"
            )
        lines.append("\n\U0001f4a1 H\u1ecfi t\u00f4i \"l\u1ecbch chi\u1ebfu [t\u00ean phim]\" \u0111\u1ec3 xem su\u1ea5t chi\u1ebfu!")
        return "\n".join(lines)

    def _format_coming_soon(self, data: dict, entities: ExtractedEntities) -> str:
        movies = data.get("movies", [])
        if not movies:
            if entities and entities.city:
                return (
                    f"\U0001f4ed Ch\u01b0a c\u00f3 th\u00f4ng tin phim s\u1eafp chi\u1ebfu t\u1ea1i **{entities.city}**."
                )
            return "\U0001f4ed Ch\u01b0a c\u00f3 th\u00f4ng tin phim s\u1eafp chi\u1ebfu. H\u00e3y quay l\u1ea1i sau nh\u00e9!"

        title = "Phim s\u1eafp chi\u1ebfu"
        if entities and entities.city:
            title = f"Phim s\u1eafp chi\u1ebfu t\u1ea1i {entities.city}"
        lines = [f"\U0001f51c **{title}:**\n"]
        for i, m in enumerate(movies, 1):
            lines.append(
                f"{i}. **{m['title']}** \u2014 {m['genre']} \u2022 {m['duration']}"
            )
        return "\n".join(lines)

    def _format_movie_search(self, data: dict, entities: ExtractedEntities) -> str:
        movies = data.get("movies", [])
        if not movies:
            name = entities.movie_name if entities else "phim"
            return f"\U0001f50d Kh\u00f4ng t\u00ecm th\u1ea5y phim \"{name}\". B\u1ea1n th\u1eed t\u00ecm t\u00ean kh\u00e1c nh\u00e9!"

        if len(movies) == 1:
            m = movies[0]
            lines = [
                f"\U0001f3ac **{m['title']}**\n",
                f"\U0001f4cc Th\u1ec3 lo\u1ea1i: {m['genre']}",
                f"\u23f1 Th\u1eddi l\u01b0\u1ee3ng: {m['duration']}",
                f"\U0001f3f7 Ph\u00e2n lo\u1ea1i: {m['rating']}",
                f"\U0001f4ca Tr\u1ea1ng th\u00e1i: {m['status']}",
            ]
            if m.get('director'):
                lines.append(f"\U0001f3ac \u0110\u1ea1o di\u1ec5n: {m['director']}")
            if m.get('description'):
                lines.append(f"\n\U0001f4dd {m['description']}...")
            lines.append(f"\n\U0001f4a1 G\u00f5 \"l\u1ecbch chi\u1ebfu {m['title']}\" \u0111\u1ec3 xem su\u1ea5t chi\u1ebfu!")
            return "\n".join(lines)

        lines = [f"\U0001f50d T\u00ecm th\u1ea5y {len(movies)} phim:\n"]
        for i, m in enumerate(movies, 1):
            lines.append(f"{i}. **{m['title']}** \u2014 {m['genre']} \u2022 {m['status']}")
        return "\n".join(lines)

    def _format_showtimes(self, data: dict, entities: ExtractedEntities) -> str:
        showtimes = data.get("showtimes", [])
        if not showtimes:
            if data.get("location_filtered") and data.get("location_hint"):
                location = data.get("location_hint")
                return (
                    f"\U0001f4ed Kh\u00f4ng t\u00ecm th\u1ea5y l\u1ecbch chi\u1ebfu t\u1ea1i **{location}**.\n"
                    "H\u00e3y th\u1eed \u0111\u1ed5i r\u1ea1p/\u0111\u1ecba \u0111i\u1ec3m kh\u00e1c nh\u00e9!"
                )
            # Phim ton tai nhung chua co lich chieu
            if data.get("movie_exists"):
                title = data.get("movie_title", "")
                status = data.get("movie_status", "")
                if status == "COMING_SOON":
                    release = data.get("release_date", "")
                    return (
                        f"\U0001f51c Phim **{title}** hi\u1ec7n \u0111ang \u1edf tr\u1ea1ng th\u00e1i **s\u1eafp chi\u1ebfu** "
                        f"(d\u1ef1 ki\u1ebfn kh\u1edfi chi\u1ebfu {release}).\n\n"
                        "L\u1ecbch chi\u1ebfu ch\u01b0a \u0111\u01b0\u1ee3c m\u1edf b\u00e1n. H\u00e3y quay l\u1ea1i sau nh\u00e9!\n\n"
                        "\U0001f4a1 Th\u1eed xem phim **\u0111ang chi\u1ebfu** \u0111\u1ec3 \u0111\u1eb7t v\u00e9 ngay!"
                    )
                elif status == "ENDED":
                    return f"\U0001f4ed Phim **{title}** \u0111\u00e3 k\u1ebft th\u00fac chi\u1ebfu r\u1ed3i. Th\u1eed t\u00ecm phim kh\u00e1c nh\u00e9!"
                else:
                    return (
                        f"\U0001f4ed Phim **{title}** hi\u1ec7n ch\u01b0a c\u00f3 l\u1ecbch chi\u1ebfu trong 7 ng\u00e0y t\u1edbi.\n"
                        "H\u00e3y quay l\u1ea1i sau ho\u1eb7c th\u1eed phim kh\u00e1c nh\u00e9!"
                    )
            return "\U0001f4ed Kh\u00f4ng t\u00ecm th\u1ea5y l\u1ecbch chi\u1ebfu ph\u00f9 h\u1ee3p. Th\u1eed t\u00ecm phim ho\u1eb7c ng\u00e0y kh\u00e1c nh\u00e9!"

        # Group by date (de-dup by id)
        by_date = {}
        seen_ids = set()
        for s in showtimes:
            sid = s.get('id')
            if sid in seen_ids:
                continue
            seen_ids.add(sid)
            by_date.setdefault(s['date'], []).append(s)

        lines = ["\U0001f550 **L\u1ecbch chi\u1ebfu:**\n"]
        for dt, shows in by_date.items():
            lines.append(f"\U0001f4c5 **{dt}:**")
            for s in shows:
                price = f"{s['base_price']:,}\u0111"
                lines.append(
                    f"  \u2022 {s['time']} \u2014 **{s['movie']}** t\u1ea1i {s['cinema']} ({price})"
                )
            lines.append("")

        lines.append("\U0001f4a1 B\u1ea1n mu\u1ed1n \u0111\u1eb7t v\u00e9 su\u1ea5t n\u00e0o?")
        return "\n".join(lines)

    def _format_ticket_price(self, data: dict, entities: ExtractedEntities) -> str:
        if not data.get("found"):
            return "\U0001f614 " + data.get("message", "Kh\u00f4ng t\u00ecm th\u1ea5y th\u00f4ng tin gi\u00e1 v\u00e9.")

        movie = data['movie']
        lines = [f"\U0001f4b0 **Gi\u00e1 v\u00e9 \u2014 {movie}:**\n"]

        for p in data.get("prices", []):
            lines.append(
                f"  \u2022 {p['category']}: **{p['total']:,}\u0111**"
                + (f" (g\u1ed1c {p['base_price']:,}\u0111 + ph\u1ee5 thu {p['surcharge']:,}\u0111)" if p['surcharge'] else "")
            )

        lines.append("\n\U0001f4a1 Gi\u00e1 c\u00f3 th\u1ec3 thay \u0111\u1ed5i theo su\u1ea5t chi\u1ebfu v\u00e0 lo\u1ea1i v\u00e9.")
        return "\n".join(lines)


    def _format_my_bookings(self, data: dict, entities: ExtractedEntities) -> str:
        if data.get("requires_login"):
            return "\U0001f512 B\u1ea1n c\u1ea7n \u0111\u0103ng nh\u1eadp \u0111\u1ec3 xem \u0111\u01a1n \u0111\u1eb7t v\u00e9. Nh\u1ea5n n\u00fat **\u0110\u0103ng nh\u1eadp** ph\u00eda tr\u00ean nh\u00e9!"

        bookings = data.get("bookings", [])
        if not bookings:
            return "\U0001f4ed B\u1ea1n ch\u01b0a c\u00f3 \u0111\u01a1n \u0111\u1eb7t v\u00e9 n\u00e0o. H\u00e3y \u0111\u1eb7t v\u00e9 xem phim \u0111i n\u00e0o! \U0001f3ac"

        lines = ["\U0001f39f\ufe0f **\u0110\u01a1n \u0111\u1eb7t v\u00e9 c\u1ee7a b\u1ea1n:**\n"]
        for b in bookings:
            status_emoji = {
                'CONFIRMED': '\u2705', 'HELD': '\u23f3', 'CREATED': '\U0001f4dd',
                'CANCELLED': '\u274c', 'EXPIRED': '\u23f0'
            }.get(b['status_raw'], '\u2753')

            lines.append(
                f"  {status_emoji} **{b['code']}** \u2014 {b['movie']}\n"
                f"     \U0001f4c5 {b['showtime']} \u2022 {b['hall']}\n"
                f"     \U0001f3ab {b['tickets']} v\u00e9 \u2022 {b['total']:,}\u0111 \u2022 {b['status']}"
            )
            lines.append("")
        return "\n".join(lines)

    def _format_genre_recommend(self, data: dict, entities: ExtractedEntities) -> str:
        genre = entities.genre if entities else "phim"
        movies = data.get("movies", [])
        if not movies:
            return f"\U0001f614 Kh\u00f4ng t\u00ecm th\u1ea5y phim th\u1ec3 lo\u1ea1i \"{genre}\". Th\u1eed th\u1ec3 lo\u1ea1i kh\u00e1c nh\u00e9!"

        lines = [f"\U0001f3ad **Phim {genre}:**\n"]
        for i, m in enumerate(movies, 1):
            lines.append(f"{i}. **{m['title']}** \u2014 {m['duration']} \u2022 {m['status']}")
        lines.append("\n\U0001f4a1 H\u1ecfi \"l\u1ecbch chi\u1ebfu [t\u00ean phim]\" \u0111\u1ec3 xem su\u1ea5t chi\u1ebfu!")
        return "\n".join(lines)

    def _format_faq(self, data: dict, entities: ExtractedEntities) -> str:
        return (
            "\u2139\ufe0f **Th\u00f4ng tin CinemaX:**\n\n"
            "\U0001f550 **Gi\u1edd m\u1edf c\u1eeda:** 8:00 \u2014 23:00 h\u00e0ng ng\u00e0y\n"
            "\U0001f4cd **\u0110\u1ecba ch\u1ec9:** Li\u00ean h\u1ec7 hotline \u0111\u1ec3 bi\u1ebft r\u1ea1p g\u1ea7n nh\u1ea5t\n"
            "\U0001f4de **Hotline:** 1900-xxxx\n"
            "\U0001f4b3 **Thanh to\u00e1n:** PayPal, VNPay, ti\u1ec1n m\u1eb7t t\u1ea1i qu\u1ea7y\n\n"
            "\U0001f4cb **Ch\u00ednh s\u00e1ch hu\u1ef7 v\u00e9:**\n"
            "  \u2022 Hu\u1ef7 tr\u01b0\u1edbc gi\u1edd chi\u1ebfu 2 ti\u1ebfng: ho\u00e0n 100%\n"
            "  \u2022 Hu\u1ef7 tr\u01b0\u1edbc 1 ti\u1ebfng: ho\u00e0n 50%\n"
            "  \u2022 Sau \u0111\u00f3: kh\u00f4ng ho\u00e0n ti\u1ec1n\n\n"
            "\U0001f4a1 B\u1ea1n c\u1ea7n h\u1ecfi th\u00eam g\u00ec kh\u00f4ng?"
        )

    def _format_unknown(self, data: dict, entities: ExtractedEntities) -> str:
        # Thu dung LLM neu co
        if self.use_llm and self.llm and data.get("original_message"):
            response = self.llm.generate_response(
                f"Ng\u01b0\u1eddi d\u00f9ng h\u1ecfi: \"{data['original_message']}\"\n"
                "\u0110\u00e2y l\u00e0 c\u00e2u h\u1ecfi v\u1ec1 r\u1ea1p chi\u1ebfu phim CinemaX. "
                "H\u00e3y tr\u1ea3 l\u1eddi h\u1eefu \u00edch ho\u1eb7c g\u1ee3i \u00fd c\u00e2u h\u1ecfi ph\u00f9 h\u1ee3p."
            )
            if response:
                return response

        return (
            "\U0001f914 T\u00f4i ch\u01b0a hi\u1ec3u c\u00e2u h\u1ecfi n\u00e0y. B\u1ea1n c\u00f3 th\u1ec3 th\u1eed:\n\n"
            "\u2022 \"Phim \u0111ang chi\u1ebfu\"\n"
            "\u2022 \"L\u1ecbch chi\u1ebfu [t\u00ean phim]\"\n"
            "\u2022 \"Gi\u00e1 v\u00e9 [t\u00ean phim]\"\n"
            "\u2022 \"\u0110\u01a1n \u0111\u1eb7t v\u00e9 c\u1ee7a t\u00f4i\"\n"
            "\n"
            "\U0001f4a1 Ho\u1eb7c h\u1ecfi theo c\u00e1ch kh\u00e1c, t\u00f4i s\u1ebd c\u1ed1 hi\u1ec3u nh\u00e9!"
        )
