import os
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

from .utils.constants import STUDYPLANS_DIR


def download_pdf_from_url(url: str, out_path: Path, description: str = "") -> bool:
    """Скачивает PDF-файл по URL и сохраняет на диск.

    Args:
        url: Абсолютный URL PDF-файла.
        out_path: Путь для сохранения файла.
        description: Описание для логов/консоли.

    Returns:
        True при успешной загрузке, иначе False.
    """
    try:
        session = requests.Session()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

        print(f"Скачиваем: {description or url}")
        resp = session.get(url, headers=headers)
        resp.raise_for_status()

        with open(out_path, "wb") as f:
            f.write(resp.content)

        print(f"✓ Сохранено: {out_path}")
        return True

    except requests.exceptions.RequestException as e:
        print(f"❌ Ошибка при скачивании {url}: {e}")
        return False


def parse_env_list(env_string: Optional[str], default_separator: str = ",") -> list[str]:
    """Парсит строку из переменной окружения в список значений.

    Args:
        env_string: Исходная строка (например, из os.getenv), может быть None.
        default_separator: Базовый разделитель (необязательно, учитываются и другие).

    Returns:
        Список непустых элементов.
    """
    if not env_string:
        return []

    # Попробуем разные разделители
    for separator in [",", ";", "\n", "|"]:
        if separator in env_string:
            return [item.strip() for item in env_string.split(separator) if item.strip()]

    # Если разделителей нет, возвращаем один элемент
    return [env_string.strip()]


def generate_filename(name: Optional[str], index: int, url: str) -> str:
    """Генерирует имя файла на основе имени или URL.

    Args:
        name: Пользовательское имя файла без расширения (или None).
        index: Индекс элемента (используется как fallback).
        url: URL, из которого можно извлечь имя файла.

    Returns:
        Имя файла с расширением .pdf.
    """
    if name:
        # Убираем недопустимые символы из имени файла
        safe_name = "".join(c for c in name if c.isalnum() or c in "._-")
        return f"{safe_name}.pdf"

    # Fallback: пытаемся извлечь имя из URL
    parsed = urlparse(url)
    path_parts = parsed.path.split("/")
    if path_parts and path_parts[-1]:
        filename = path_parts[-1]
        if not filename.endswith(".pdf"):
            filename += ".pdf"
        return filename

    # Последний fallback: генерируем по индексу
    return f"studyplan_{index + 1}.pdf"


def download_studyplans_from_env() -> None:
    """Загружает учебные планы из URLs и имён, указанных в переменных окружения."""

    # Загружаем переменные окружения
    load_dotenv()

    # Создаем выходную директорию
    out_dir = STUDYPLANS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    # Получаем строки с URL и именами
    urls_string = os.getenv("STUDY_PLAN_URLS")
    names_string = os.getenv("STUDY_PLAN_NAMES")

    if not urls_string:
        print("❌ Переменная STUDY_PLAN_URLS не найдена в .env файле")
        print("Добавьте в .env файл:")
        print("STUDY_PLAN_URLS=url1,url2,url3")
        print("STUDY_PLAN_NAMES=name1,name2,name3")
        return

    # Парсим URL и имена
    urls = parse_env_list(urls_string)
    names = parse_env_list(names_string) if names_string else []

    if not urls:
        print("❌ Не найдено валидных URL в STUDY_PLAN_URLS")
        return

    print(f"Найдено URL: {len(urls)}")
    print(f"Найдено имен: {len(names)}")

    # Предупреждение если количество не совпадает
    if names and len(names) != len(urls):
        print("⚠️  Количество имен не совпадает с количеством URL")
        print("   Недостающие имена будут сгенерированы автоматически")

    downloaded_count = 0

    for index, url in enumerate(urls):
        if not url.startswith("http"):
            print(f"⚠️  Пропускаем некорректный URL: {url}")
            continue

        # Получаем имя файла (если есть) или генерируем
        name = names[index] if index < len(names) else None
        filename = generate_filename(name, index, url)
        out_path = out_dir / filename

        description = f"Учебный план: {name or filename}"

        if download_pdf_from_url(url, out_path, description):
            downloaded_count += 1

    print(f"\n✅ Успешно загружено файлов: {downloaded_count} из {len(urls)}")
    print(f"📁 Файлы сохранены в: {out_dir}")


if __name__ == "__main__":
    download_studyplans_from_env()
