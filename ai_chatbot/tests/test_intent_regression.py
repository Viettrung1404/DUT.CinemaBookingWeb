from datetime import date, timedelta

from django.test import SimpleTestCase

import ai_chatbot.services.intent_service as intent_module


class IntentRegressionTest(SimpleTestCase):
    """Regression tests for common Vietnamese intent queries."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._original_use_llm_intent = intent_module.CHATBOT_USE_LLM_INTENT
        intent_module.CHATBOT_USE_LLM_INTENT = False
        intent_module.IntentService._llm_blocked_until = 0.0

    @classmethod
    def tearDownClass(cls):
        intent_module.CHATBOT_USE_LLM_INTENT = cls._original_use_llm_intent
        super().tearDownClass()

    def setUp(self):
        self.service = intent_module.IntentService()

    def test_common_vietnamese_queries_intent_regression(self):
        cases = [
            ('Hôm nay có phim gì đang chiếu?', 'showtime_query'),
            ('Có phim gì đang chiếu', 'showtime_query'),
            ('Lịch chiếu hôm nay', 'showtime_query'),
            ('Tối nay có suất nào không?', 'showtime_query'),
            ('Chiếu mấy giờ vậy?', 'showtime_query'),
            ('Mai có suất phim nào không?', 'showtime_query'),
            ('Lịch chiếu 15/04', 'showtime_query'),
            ('Gợi ý phim kinh dị tối nay', 'recommend_movie'),
            ('Đề xuất phim hài cho mình', 'recommend_movie'),
            ('Phim nào hay để xem cuối tuần?', 'recommend_movie'),
            ('Tôi nên xem phim gì', 'recommend_movie'),
            ('Tư vấn phim nhẹ nhàng', 'recommend_movie'),
            ('Tôi muốn xem phim giống Interstellar', 'recommend_movie'),
            ('Phim Interstellar dài bao lâu', 'movie_info'),
            ('Nội dung phim Parasite là gì', 'movie_info'),
            ('Phim Batman có trailer không', 'movie_info'),
            ('Rating phim Dune bao nhiêu', 'movie_info'),
            ('Đạo diễn phim Oppenheimer là ai', 'movie_info'),
            ('Đặt cho tôi 2 vé phim Lật Mặt lúc 19h', 'book_ticket'),
            ('Mua vé phim Doraemon ngày mai', 'book_ticket'),
            ('Giữ cho mình 4 vé suất 20h', 'book_ticket'),
            ('Book vé phim Avengers', 'book_ticket'),
            ('Thanh toán booking của tôi', 'book_ticket'),
            ('Đặt giúp mình 3 vé tối nay', 'book_ticket'),
            ('Hello bạn', 'fallback'),
            ('Cảm ơn bạn nhé', 'fallback'),
            ('Tạm biệt nha', 'fallback'),
        ]

        for message, expected_intent in cases:
            with self.subTest(message=message):
                parsed = self.service.parse_intent(message=message, history=[])
                self.assertEqual(parsed.intent, expected_intent)

    def test_entity_extraction_regression(self):
        booking_case = self.service.parse_intent('Đặt cho tôi 2 vé phim Lật Mặt lúc 19h', history=[])
        self.assertEqual(booking_case.intent, 'book_ticket')
        self.assertEqual(booking_case.entities.get('ticket_quantity'), 2)
        self.assertEqual(booking_case.entities.get('time'), '19:00')

        recommend_case = self.service.parse_intent('Gợi ý phim kinh dị tối nay', history=[])
        self.assertEqual(recommend_case.intent, 'recommend_movie')
        self.assertEqual(recommend_case.entities.get('genre'), 'kinh di')
        self.assertEqual(recommend_case.entities.get('datetime'), 'tonight')

        schedule_case = self.service.parse_intent('Lịch chiếu 15/04', history=[])
        self.assertEqual(schedule_case.intent, 'showtime_query')
        self.assertEqual(schedule_case.entities.get('datetime'), '15/04')

        next_day_case = self.service.parse_intent('Ngày kia có phim gì', history=[])
        self.assertIn(next_day_case.intent, {'showtime_query', 'recommend_movie'})
        self.assertEqual(next_day_case.entities.get('datetime'), (date.today() + timedelta(days=2)).isoformat())
