"""
IntentClassifier — phân loại intent từ message người dùng.
Phase 1: rule-based (regex)
Phase 2: LLM-enhanced (Ollama) với fallback về rule-based
"""

import logging
from django.conf import settings

from ..intents.definitions import Intent, ExtractedEntities
from ..intents.rules import classify_by_rules
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class IntentClassifier:
    """Phân loại intent: thử LLM trước, fallback về rules."""

    def __init__(self):
        self.use_llm = getattr(settings, 'CHATBOT_USE_LLM', False)
        self.llm = LLMClient() if self.use_llm else None

    def classify(self, message: str, history=None) -> tuple[Intent, ExtractedEntities]:
        """
        Phân loại intent + extract entities.
        Returns: (Intent, ExtractedEntities)
        """
        # Rule-based first
        rule_intent, rule_entities, rule_meta = classify_by_rules(message)
        low_confidence = rule_meta.get("low_confidence", False)
        if rule_intent != Intent.UNKNOWN and not (self.use_llm and low_confidence):
            return rule_intent, rule_entities

        # LLM fallback when rules are unknown
        if self.use_llm and self.llm:
            intent, entities = self._classify_llm(message, history)
            if intent != Intent.UNKNOWN:
                rule_intent, rule_entities, _ = classify_by_rules(message)
                self._merge_missing_entities(entities, rule_entities)
                logger.debug(
                    "LLM intent=%s | entities=%s | rule_entities=%s",
                    intent,
                    entities,
                    rule_entities,
                )
                return intent, entities
            logger.debug("LLM returned UNKNOWN, keeping rule-based result")

        return rule_intent, rule_entities

    @staticmethod
    def _merge_missing_entities(target: ExtractedEntities, fallback: ExtractedEntities) -> None:
        """Fill missing entity fields in target from fallback rules."""
        for field in target.__dataclass_fields__.keys():
            if getattr(target, field) in (None, "") and getattr(fallback, field) not in (None, ""):
                setattr(target, field, getattr(fallback, field))

    def _classify_llm(self, message: str, history=None) -> tuple[Intent, ExtractedEntities]:
        """Phân loại qua Ollama LLM."""
        try:
            result = self.llm.classify(message, history)
            intent_str = result.get("intent", "unknown")
            entities_dict = result.get("entities", {})

            # Parse intent
            try:
                intent = Intent(intent_str)
            except ValueError:
                logger.warning("LLM returned unknown intent: %s", intent_str)
                intent = Intent.UNKNOWN

            # Parse entities
            entities = ExtractedEntities.from_dict(entities_dict)

            return intent, entities

        except Exception as e:
            logger.error("LLM classification error: %s", e)
            return Intent.UNKNOWN, ExtractedEntities()
