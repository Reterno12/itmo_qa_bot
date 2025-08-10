"""Утилиты для оценки объёма контента в токенах.

Предоставляет функции для получения кодировок моделей и подсчёта токенов
в тексте и во всей директории с подготовленными файлами.
"""

from pathlib import Path
from typing import Any

import tiktoken

DATA_DIR: Path = Path("data/prepared")
# Задаём модели и их лимит
TOKEN_LIMIT: dict[str, int] = {
    "gpt-4o": 128_000,
    "gpt-4.1": 1_000_000,
}


def get_encoding(model_name: str) -> Any:
    try:
        return tiktoken.encoding_for_model(model_name)
    except KeyError:
        # Если модель не известна — fallback
        if model_name.startswith("gpt-4") or model_name.startswith("gpt-4o") or model_name.startswith("gpt-4.1"):
            # используем o200k_base для GPT‑4.1 и GPT‑4o
            return tiktoken.get_encoding("o200k_base")
        # иначе — cl100k_base
        return tiktoken.get_encoding("cl100k_base")


def total_tokens_in_dir(model_name: str = "gpt-4.1") -> tuple[dict[str, int], int]:
    """Считает число токенов по каждому файлу и суммарно в каталоге DATA_DIR.

    Args:
        model_name: Имя модели, для которой подбирается кодировка.

    Returns:
        Пару (sizes, total), где sizes — словарь файл→количество токенов,
        total — суммарное количество токенов по всем файлам.
    """
    enc = get_encoding(model_name)
    total_tokens: int = 0
    sizes: dict[str, int] = {}
    for f in DATA_DIR.glob("*"):
        text = f.read_text(encoding="utf-8")
        cnt = len(enc.encode(text))
        sizes[f.name] = cnt
        total_tokens += cnt
    return sizes, total_tokens


def count_tokens(text: str, model: str = "gpt-4.1") -> int:
    """Возвращает количество токенов в тексте для заданной модели.

    Для моделей GPT-4.1/GPT-4o используется кодировка o200k_base, иначе —
    выбирается подходящая/дефолтная кодировка из tiktoken.
    """
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = tiktoken.get_encoding("o200k_base")
    return len(enc.encode(text))


if __name__ == "__main__":
    sizes, total = total_tokens_in_dir("gpt-4.1")
    print("Токены по файлам:")
    for fn, cnt in sizes.items():
        print(f"  {fn:30}: {cnt}")
    print(f"\nОбщий токенов: {total}")
    print("\nПроверка лимита:")
    for model, limit in TOKEN_LIMIT.items():
        status = "OK" if total <= limit else "ПРЕВЫШЕН"
        print(f"  {model:6}: {status} (limit = {limit})")
