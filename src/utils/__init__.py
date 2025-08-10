"""Вспомогательные модули проекта (utils).

Содержит константы путей, функции подсчёта токенов и текстовые шаблоны промптов.
"""

from .constants import PARSING_DIR, PREPARED_DIR, STUDYPLANS_DIR
from .count_context_len import count_tokens, total_tokens_in_dir
from .prompts import PROTECTION_PROMPT, RECOMMENDATION_PROMPT, START_PROMPT

__all__ = [
    "PARSING_DIR",
    "PREPARED_DIR",
    "STUDYPLANS_DIR",
    "count_tokens",
    "total_tokens_in_dir",
    "START_PROMPT",
    "PROTECTION_PROMPT",
    "RECOMMENDATION_PROMPT",
]
