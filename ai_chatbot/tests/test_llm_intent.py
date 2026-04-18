from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from ai_chatbot.intents.definitions import Intent
from ai_chatbot.services.intent_classifier import IntentClassifier


@override_settings(CHATBOT_USE_LLM=True)
class IntentClassifierLLMTests(SimpleTestCase):
    def test_rule_based_short_circuit(self):
        classifier = IntentClassifier()
        with patch("ai_chatbot.services.intent_classifier.LLMClient.classify") as mock_llm:
            intent, entities = classifier.classify("lịch chiếu Dune")
        self.assertEqual(intent, Intent.SHOWTIMES)
        self.assertFalse(mock_llm.called)

    def test_llm_used_when_rules_unknown(self):
        classifier = IntentClassifier()
        with patch("ai_chatbot.services.intent_classifier.LLMClient.classify") as mock_llm:
            mock_llm.return_value = {
                "intent": "showtimes",
                "entities": {"movie_name": "Dune"},
            }
            intent, entities = classifier.classify("abc xyz")
        self.assertEqual(intent, Intent.SHOWTIMES)
        self.assertEqual(entities.movie_name, "Dune")
        self.assertTrue(mock_llm.called)

    def test_llm_unknown_falls_back_to_rules_unknown(self):
        classifier = IntentClassifier()
        with patch("ai_chatbot.services.intent_classifier.LLMClient.classify") as mock_llm:
            mock_llm.return_value = {"intent": "unknown", "entities": {}}
            intent, entities = classifier.classify("abc xyz")
        self.assertEqual(intent, Intent.UNKNOWN)
        self.assertTrue(mock_llm.called)

    def test_llm_merge_missing_entities_from_rules(self):
        classifier = IntentClassifier()
        with patch("ai_chatbot.services.intent_classifier.LLMClient.classify") as mock_llm:
            mock_llm.return_value = {
                "intent": "showtimes",
                "entities": {},
            }
            intent, entities = classifier.classify("ở đà nẵng")
        self.assertEqual(intent, Intent.SHOWTIMES)
        self.assertEqual(entities.city, "đà nẵng")
        self.assertTrue(mock_llm.called)
