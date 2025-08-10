import os
from pathlib import Path
import openai
from dotenv import load_dotenv
from utils.constants import PREPARED_DIR
from openai import OpenAI
import tiktoken

load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")
TOKEN_LIMIT = int(os.getenv("TOKEN_LIMIT")) # gpt-4o: 128k токенов
PROXY_URL = os.getenv("PROXY_URL")

def list_programs():
    """Выводит список доступных файлов-программ"""
    print("Доступные магистратуры:")
    for file in PREPARED_DIR.iterdir():
        if file.suffix in ('.txt', '.md'):
            print(f"  {file.stem}")

def load_all_context():
    """Загружает контекст из всех файлов"""
    texts = []
    for file in PREPARED_DIR.iterdir():
        if file.suffix in ('.txt', '.md'):
            with file.open(encoding="utf-8") as f:
                texts.append(f.read())
    return "\n\n".join(texts)

def load_context(program_ids):
    """Собирает контекст из выбранных программ (по именам файлов без расширения)"""
    texts = []
    for pid in program_ids:
        file = PREPARED_DIR / f"{pid}.md"
        if not file.exists():
            file = PREPARED_DIR / f"{pid}.txt"
        if not file.exists():
            print(f"⚠️ Файл для программы '{pid}' не найден")
            continue
        with file.open(encoding="utf-8") as f:
            texts.append(f.read())
    return "\n\n".join(texts)

def count_tokens(text, model=MODEL_NAME):
    # Используем o200k_base для gpt-4o/gpt-4.1, иначе cl100k_base
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = tiktoken.get_encoding("o200k_base")
    return len(enc.encode(text))

def main():
    client = OpenAI(
        api_key=f"{os.getenv('OPENAI_API_KEY')}",
        base_url=os.getenv("PROXY_URL"),
    )

    # Покажи доступные магистратуры
    list_programs()

    inp = input("\nВведите id нужных программ (через запятую, Enter — все): ").strip()
    if inp:
        program_ids = [x.strip() for x in inp.split(",") if x.strip()]
        context_text = load_context(program_ids)
    else:
        program_ids = []
        context_text = load_all_context()

    if not context_text.strip():
        print("Контекст пуст.")
        return

    n_tokens = count_tokens(context_text, model=MODEL_NAME)
    print(f"\nКонтекст: {n_tokens} токенов (лимит {TOKEN_LIMIT} для {MODEL_NAME})")

    if n_tokens > TOKEN_LIMIT:
        print(f"\n❌ Контекст превышает лимит для {MODEL_NAME} ({TOKEN_LIMIT} токенов)!")
        print("Уменьшите число программ или удалите часть файлов.")
        return

    # Задай вопрос
    user_question = input("Ваш вопрос: ").strip()
    if not user_question:
        print("Вопрос не задан.")
        return

    # Сформируй системный промпт
    system_prompt = (
        "Ты — бот-помощник по учебным планам магистратуры ИТМО. "
        "Отвечай ТОЛЬКО по информации из контекста ниже. "
        "Если ответа нет — честно скажи об этом.\n\n"
        f"КОНТЕКСТ:\n{context_text}"
    )

    # Отправь в OpenAI
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_question}
        ],
        temperature=0.2,
        max_tokens=1000,
    )

    print("\nОтвет:\n", response.choices[0].message.content.strip())

if __name__ == "__main__":
    main()
