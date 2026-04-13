from copy import deepcopy

from .config import CHATBOT_MAX_HISTORY


class ConversationMemory:
    SESSION_KEY = 'ai_chatbot_state'

    def __init__(self, request):
        self.request = request

    def load(self) -> dict:
        state = self.request.session.get(self.SESSION_KEY, {})
        if not isinstance(state, dict):
            return {'history': [], 'context': {}}
        history = state.get('history') or []
        context = state.get('context') or {}
        if not isinstance(history, list):
            history = []
        if not isinstance(context, dict):
            context = {}
        return {'history': history, 'context': context}

    def save(self, state: dict) -> None:
        history = list((state or {}).get('history') or [])
        context = dict((state or {}).get('context') or {})
        max_messages = max(2, CHATBOT_MAX_HISTORY * 2)
        trimmed = history[-max_messages:]
        self.request.session[self.SESSION_KEY] = {'history': trimmed, 'context': deepcopy(context)}
        self.request.session.modified = True

    def reset(self) -> None:
        if self.SESSION_KEY in self.request.session:
            del self.request.session[self.SESSION_KEY]
            self.request.session.modified = True
