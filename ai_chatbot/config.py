from decouple import config


OLLAMA_BASE_URL = config('OLLAMA_BASE_URL', default='http://localhost:11434')
OLLAMA_MODEL = config('OLLAMA_MODEL', default='llama3')
OLLAMA_TIMEOUT_SECONDS = config('OLLAMA_TIMEOUT_SECONDS', default=120, cast=int)
CHATBOT_USE_LLM_INTENT = config('CHATBOT_USE_LLM_INTENT', default=False, cast=bool)
CHATBOT_USE_LLM_RESPONSE = config('CHATBOT_USE_LLM_RESPONSE', default=False, cast=bool)
CHATBOT_LOG_OLLAMA = config('CHATBOT_LOG_OLLAMA', default=False, cast=bool)
CHATBOT_DEBUG_LLM_ERRORS = config('CHATBOT_DEBUG_LLM_ERRORS', default=False, cast=bool)
CHATBOT_PRINT_LLM_ERRORS_TERMINAL = config('CHATBOT_PRINT_LLM_ERRORS_TERMINAL', default=False, cast=bool)
CHATBOT_MAX_HISTORY = config('CHATBOT_MAX_HISTORY', default=8, cast=int)
