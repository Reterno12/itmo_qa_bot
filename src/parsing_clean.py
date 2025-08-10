"""Парсер страниц программ ИТМО: извлекает ключевые разделы страницы и
сохраняет результат в удобном Markdown-формате.

Скрипт умеет доставать основные параметры программы, информацию о менеджере,
даты экзаменов и поступления, направления подготовки, команду, ссылки на
документы и содержимое аккордеонов.
"""

import re
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from .utils.constants import PARSING_DIR


def extract_card_params(soup: BeautifulSoup) -> list[str]:
    """Возвращает строки вида '**Метка:** Значение' из простых карточек
    с двумя колонками (метка и значение).
    """
    results: list[str] = []
    for card in soup.find_all("div", class_=re.compile(r"(card|param|item|box)", re.I)):
        items = card.find_all("div", recursive=False)
        if len(items) >= 2:
            label = items[0].get_text(strip=True)
            value = items[1].get_text(strip=True)
            if label and value:
                results.append(f"**{label}:** {value}")
    return results


def extract_section_by_title(soup: BeautifulSoup, title_regex: str) -> BeautifulSoup | None:
    """Находит секцию по заголовку, совпадающему с регулярным выражением.

    Возвращает ближайший родительский контейнер (section/div/ul/ol) или None,
    если подходящий заголовок не найден.
    """
    header = soup.find(string=re.compile(title_regex, re.I))
    if header:
        return header.find_parent(["section", "div", "ul", "ol"])
    return None


def parse_manager(soup: BeautifulSoup) -> list[str]:
    """Извлекает информацию о менеджере программы в виде списка строк.

    Первая строка — основная, последующие строки дополняют описание (контакты и пр.).
    """
    block = extract_section_by_title(soup, r"Менеджер программы")
    if not block:
        return []
    lines = block.get_text("\n", strip=True).split("\n")
    out = [f"**Менеджер программы:** {lines[0].strip()}"]
    for ln in lines[1:]:
        ln = ln.strip()
        if ln:
            out.append(ln)
    return out


# TODO это нужно переписать
def extract_exam_dates_list(soup: BeautifulSoup) -> list[str]:
    """Извлекает даты вступительных экзаменов.

    Пытается собрать элементы, содержащие даты формата ДД.ММ.ГГГГ и время ЧЧ:ММ.
    Если структурированный список найти не получилось — возвращает текст блока
    целиком одной строкой.
    """
    block = extract_section_by_title(soup, r"Даты вступительного экзамена")
    if not block:
        return []
    entries: list[str] = []
    for elem in block.find_all(["li", "p", "div", "span"]):
        txt = elem.get_text(" ", strip=True)
        if re.search(r"\d{2}\.\d{2}\.\d{4}", txt) and re.search(r"\d{2}:\d{2}", txt):
            entries.append(txt)
    entries = list(dict.fromkeys(entries))
    if entries:
        return ["**Даты вступительного экзамена:**"] + [f"- {e}" for e in entries]
    text = block.get_text(" ", strip=True)
    return [f"**Даты вступительного экзамена:** {text}"]


def extract_admission_deadlines(soup: BeautifulSoup) -> list[str]:
    """Ищет раздел "Как поступить" и извлекает строки с датами.

    Возвращает список строк с маркерами, отсортированных по появлению на странице.
    """
    section = extract_section_by_title(soup, r"Как поступить")
    if not section:
        return []
    lines: list[str] = []
    for tag in section.find_all(["li", "p", "div", "span"]):
        txt = tag.get_text(" ", strip=True)
        if re.search(r"\d{2}\.\d{2}\.\d{4}", txt):
            lines.append(f"- {txt}")
    lines = list(dict.fromkeys(lines))
    if lines:
        return ["**Основные даты поступления:**"] + lines
    return []


def extract_directions(soup: BeautifulSoup) -> list[str]:
    """Извлекает направления подготовки из карточек на странице.

    Для каждого направления возвращает строку вида
    '**Код Название:** статистика', где статистика — собранные числа из карточки.
    """
    results: list[str] = []
    for card in soup.find_all("div", class_=re.compile(r"(direction|specialty|spec|program)", re.I)):
        code = card.find(string=re.compile(r"\d{2}\.\d{2}\.\d{2}"))
        name = code.find_next("div") if code else None
        nums = card.find_all(string=re.compile(r"\d+"))
        if code and name:
            stat = ", ".join(n for n in nums)
            results.append(f"**{code.strip()} {name.get_text(strip=True)}:** {stat}")
    return results


def extract_team(soup: BeautifulSoup) -> list[str]:
    """Извлекает список команды образовательной программы.

    Пытается найти имя и краткое описание/роль для каждого участника. Если
    разметка неоднозначна — возвращает построчно текст всей секции.
    """
    section = extract_section_by_title(soup, r"Команда образовательной программы")
    if not section:
        return []
    results: list[str] = []
    for card in section.find_all(
        [
            "div",
            "li",
            "article",
            "span",
        ],
        class_=re.compile(r"(team|person|profile|employee|member|card|item)", re.I),
    ):
        name = card.find(
            [
                "h3",
                "h4",
                "div",
                "span",
            ],
            class_=re.compile(r"(name|fio|title)", re.I),
        ) or card.find(
            [
                "h3",
                "h4",
                "div",
                "span",
            ]
        )
        desc = (
            name.find_next(
                [
                    "p",
                    "div",
                    "span",
                ],
                class_=re.compile(r"(role|post|position|desc)", re.I),
            )
            if name
            else None
        )
        if name:
            results.append(f"**{name.get_text(strip=True)}:** {desc.get_text(strip=True) if desc else ''}")
    if not results:
        for ln in section.get_text("\n", strip=True).split("\n"):
            if ln.strip():
                results.append(f"- {ln.strip()}")
    return results


def extract_documents(soup: BeautifulSoup, base_url: str) -> list[str]:
    """Собирает ссылки на документы (PDF/DOC/DOCX/XLS/XLSX) на странице.

    Возвращает список строк в формате Markdown со ссылками с абсолютными URLs.
    """
    results: list[str] = []
    for a in soup.find_all("a", href=True):
        if re.search(r"\.(pdf|docx?|xlsx?)$", a["href"], re.I):
            text = a.get_text(strip=True) or a["href"]
            link = urljoin(base_url, a["href"])
            results.append(f"- [{text}]({link})")
    return results


def extract_accordions(soup: BeautifulSoup) -> list[str]:
    """Извлекает содержимое аккордеонов/раскрывающихся блоков с заголовками.

    Для каждого найденного блока формирует Markdown-заголовок и текст.
    """
    results: list[str] = []
    for acc in soup.find_all("div", class_=re.compile(r"(accordion|collaps|expand|plus|toggle)", re.I)):
        h = acc.find_previous(["h2", "h3", "h4"])
        title = h.get_text(strip=True) if h else "Блок"
        content = acc.get_text(" ", strip=True)
        results.append(f"**{title}:**\n{content}")
    return results


def parse_full_itmo(url: str, out_path: Path) -> None:
    """Парсит страницу программы ИТМО и сохраняет результат в Markdown.

    Загружает HTML, извлекает ключевые разделы с помощью вспомогательных
    функций и последовательно записывает их в файл `out_path`.
    """
    resp = requests.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        },
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("# Основные параметры программы\n")
        for line in extract_card_params(soup):
            f.write(line + "\n")
        f.write("\n")

        for line in parse_manager(soup):
            f.write(line + "\n")
        f.write("\n")

        for line in extract_exam_dates_list(soup):
            f.write(line + "\n")
        f.write("\n")

        for line in extract_admission_deadlines(soup):
            f.write(line + "\n")
        f.write("\n")

        f.write("# Направления подготовки\n")
        for line in extract_directions(soup):
            f.write(line + "\n")
        f.write("\n")

        f.write("# Команда образовательной программы\n")
        for line in extract_team(soup):
            f.write(line + "\n")
        f.write("\n")

        f.write("# Документы\n")
        for line in extract_documents(soup, url):
            f.write(line + "\n")
        f.write("\n")

        f.write("# Аккордеоны и раскрывающиеся блоки\n")
        for line in extract_accordions(soup):
            f.write(line + "\n\n")

    print(f"\u2713 Сохранено в {out_path}")


if __name__ == "__main__":
    urls = [
        ("https://abit.itmo.ru/program/master/ai", "ai_master.md"),
        ("https://abit.itmo.ru/program/master/ai_product", "ai_product.md"),
    ]
    out = PARSING_DIR
    out.mkdir(exist_ok=True, parents=True)
    for url, fname in urls:
        parse_full_itmo(url, out / fname)
