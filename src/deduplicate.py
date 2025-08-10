"""Утилита для дедупликации содержимого Markdown-файлов с описаниями программ.

Скрипт разбивает входной текст на блоки, пытается определить ключ каждого
блока (по жирной первой строке или заголовку), и собирает итоговый текст,
исключая повторы. При необходимости используется «фаззи»-сравнение, чтобы
отсеивать очень похожие блоки.
"""

import re
from difflib import SequenceMatcher

from .utils.constants import PARSING_DIR, PREPARED_DIR


def split_blocks(md_text: str) -> list[str]:
    """Разбивает Markdown-текст на логические блоки.

    Разделителями считаются пустые строки и заголовки (`# ...`). Возвращает
    список непустых обрезанных блоков.
    """
    blocks = re.split(r"\n(?=\s*#)|\n{2,}", md_text)
    return [b.strip() for b in blocks if b.strip()]


def get_block_key(block: str) -> str:
    """Возвращает ключ блока для определения уникальности.

    Приоритетно берётся первая жирная строка (`**...**`) или заголовок (`# ...`).
    Если их нет, используется начало первой строки (до 32 символов), приведённое
    к нижнему регистру.
    """
    first_line = block.strip().split("\n", 1)[0]
    m = re.match(r"^\*\*(.+?)\*\*", first_line)
    if m:
        return m.group(1).strip().lower()
    m = re.match(r"^#+\s+(.+)", first_line)
    if m:
        return m.group(1).strip().lower()
    return first_line.strip().lower()[:32]


def is_duplicate(new_block: str, existing_blocks: list[str], min_ratio: float = 0.9) -> bool:
    """Проверяет, похож ли новый блок на уже добавленные блоки.

    Сравниваются первые 64 символа (в нижнем регистре) с помощью
    :class:`difflib.SequenceMatcher`. Если коэффициент сходства выше `min_ratio`,
    блок считается дубликатом.
    """
    new_start = new_block.strip()[:64].lower()
    for b in existing_blocks:
        old_start = b.strip()[:64].lower()
        ratio = SequenceMatcher(None, new_start, old_start).ratio()
        if ratio > min_ratio:
            return True
    return False


def deduplicate_blocks(md_text: str, fuzzy: bool = True) -> str:
    """Удаляет дубликаты блоков из Markdown-текста.

    - Разбивает текст на блоки
    - Строит ключи блоков и отсеивает повторы по ключам
    - При `fuzzy=True` дополнительно отсекает очень похожие блоки по подобию

    Возвращает строку со склеенными уникальными блоками через пустую строку.
    """
    blocks = split_blocks(md_text)
    out_blocks = []
    seen_keys = set()
    for b in blocks:
        key = get_block_key(b)
        if key not in seen_keys:
            # Фаззи-сравнение только если ключ не уникален
            if fuzzy and is_duplicate(b, out_blocks):
                continue
            out_blocks.append(b)
            seen_keys.add(key)
    return "\n\n".join(out_blocks)


if __name__ == "__main__":
    # Подготовим выходную директорию
    PREPARED_DIR.mkdir(parents=True, exist_ok=True)

    for input_file in PARSING_DIR.glob("*.md"):
        output_file = PREPARED_DIR / f"{input_file.stem}_deduped.md"
        text = input_file.read_text(encoding="utf-8")
        deduped = deduplicate_blocks(text)
        output_file.write_text(deduped, encoding="utf-8")
        print(f"✓ Обработан файл: {output_file}")
