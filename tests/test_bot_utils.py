import importlib
from typing import Any

from pytest import MonkeyPatch


def setup_bot(monkeypatch: MonkeyPatch) -> Any:
    """Настраивает тестовое окружение для бота.

    Args:
        monkeypatch: Фикстура pytest для подмены переменных окружения

    Returns:
        Модуль бота с тестовыми настройками
    """
    monkeypatch.setenv("MODEL_NAME", "gpt-4.1")
    monkeypatch.setenv("TOKEN_LIMIT", "1000")
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("PROXY_URL", "http://localhost")
    import src.bot as bot

    importlib.reload(bot)
    return bot


def test_build_system_prompts(monkeypatch: MonkeyPatch) -> None:
    """Тестирует построение системных промптов для разных режимов.

    Проверяет, что в промпты корректно добавляется контекст.
    """
    bot = setup_bot(monkeypatch)
    ctx = "Контекст тест"
    qa_prompt = bot.build_system_prompt_for_qa(ctx)
    rec_prompt = bot.build_system_prompt_for_recommendation(ctx)
    assert "КОНТЕКСТ:" in qa_prompt and ctx in qa_prompt
    assert "КОНТЕКСТ:" in rec_prompt and ctx in rec_prompt


def test_trim_history_to_budget(monkeypatch: MonkeyPatch) -> None:
    """Тестирует обрезку истории диалога под токеновый бюджет.

    Проверяет, что длинная история корректно сокращается,
    но не обнуляется полностью.
    """
    bot = setup_bot(monkeypatch)
    # 100 сообщений по 10 символов
    messages = [{"role": "user", "content": "x" * 10} for _ in range(100)]
    trimmed = bot.trim_history_to_budget(messages, budget_tokens=50)
    # Должно быть обрезано, но не пусто
    assert 0 < len(trimmed) < len(messages)


def test_trim_text_to_token_budget(monkeypatch: MonkeyPatch) -> None:
    """Тестирует обрезку текста под токеновый бюджет.

    Проверяет, что длинный текст корректно обрезается
    до заданного количества токенов.
    """
    bot = setup_bot(monkeypatch)
    long_text = ("abc " * 1000).strip()
    budget = 100
    trimmed = bot.trim_text_to_token_budget(long_text, budget)
    assert bot.count_tokens(trimmed, model=bot.MODEL_NAME) <= budget
