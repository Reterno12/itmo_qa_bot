import os
import re
from pathlib import Path

import pdfplumber
from dotenv import load_dotenv

from .utils.constants import PREPARED_DIR, STUDYPLANS_DIR

load_dotenv()


def clean_row(row: list) -> list:
    """Очищает строку таблицы от пустых значений и лишних пробелов"""
    return [cell.strip() if cell else "" for cell in row]


def is_block(row: list) -> bool:
    """Проверяет, является ли строка заголовком блока"""
    return any(re.match(r"^Блок\s+\d+", cell) for cell in row if cell)


def get_block_name(row: list) -> str | None:
    """Извлекает название блока из строки"""
    for cell in row:
        match = re.match(r"^(Блок\s+\d+.*)", cell)
        if match:
            return match.group(1)
    return None


def is_useless_row(row: list) -> bool:
    """Проверяет, является ли строка технической информацией, которую нужно пропустить"""
    if not row:
        return True
    joined = " ".join(row).lower()
    return (
        ("учебный план" in joined)
        or ("наименование модулей" in joined)
        or ("трудоемк" in joined)
        or (not any(cell.strip() for cell in row))
    )


def table_to_text(table: list) -> str:
    """
    Преобразует таблицу в структурированный текст

    Args:
        table: Список строк таблицы

    Returns:
        Строка с форматированным текстом
    """
    lines = []
    current_block = None

    for row in table:
        row = clean_row(row)

        if is_useless_row(row):
            continue

        if is_block(row):
            current_block = get_block_name(row)
            lines.append(f"\n{current_block}\n")
            continue

        # Всё, что похоже на дисциплину, цепляем к текущему блоку
        if len(row) >= 4 and row[0] and row[1] and current_block:
            semester, name, credits, hours = row[:4]
            lines.append(
                f"{current_block}. Семестр: {semester}. Дисциплина: {name}. Зачетных единиц: {credits}. Часов: {hours}."
            )

    return "\n".join(lines)


def process_study_plan(input_path: Path, output_path: Path) -> None:
    """
    Обрабатывает PDF файл учебного плана и сохраняет результат

    Args:
        input_path: Путь к входному PDF файлу
        output_path: Путь для сохранения результата
    """
    all_lines = []
    with pdfplumber.open(input_path) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                text = table_to_text(table)
                if text:
                    all_lines.append(text)

    output_path.write_text("\n".join(all_lines), encoding="utf-8")
    print(f"✓ Обработан файл: {output_path}")


if __name__ == "__main__":
    os.makedirs(STUDYPLANS_DIR, exist_ok=True)
    for pdf_name in os.getenv("STUDY_PLAN_NAMES", "").split(","):
        process_study_plan(STUDYPLANS_DIR / f"{pdf_name}.pdf", PREPARED_DIR / f"{pdf_name}_studyplan.txt")
