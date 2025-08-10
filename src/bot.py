import logging
import os
from typing import Dict, List

from dotenv import load_dotenv
from openai import OpenAI
from telegram import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove, Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from .utils.constants import PREPARED_DIR
from .utils.count_context_len import count_tokens
from .utils.prompts import PROTECTION_PROMPT, RECOMMENDATION_PROMPT, START_PROMPT

load_dotenv()


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), base_url=os.getenv("PROXY_URL"))


MODEL_NAME = os.getenv("MODEL_NAME")
TOKEN_LIMIT = int(os.getenv("TOKEN_LIMIT"))  # gpt-4o: 128k токенов

# Предзагруженный контекст
PROGRAM_ID_TO_TEXT: Dict[str, str] = {}
FULL_CONTEXT_TEXT: str = ""


# Состояния диалога для рекомендаций
RECOMMEND_WAITING_BACKGROUND = 1


def preload_contexts() -> None:
    """Предзагружает весь контент программ в память.

    Заполняет `PROGRAM_ID_TO_TEXT` текстами по каждой программе и
    агрегирует общий текст в `FULL_CONTEXT_TEXT`.
    Логи пишутся только в консоль, пользователю это не показывается.
    """
    global PROGRAM_ID_TO_TEXT, FULL_CONTEXT_TEXT
    PROGRAM_ID_TO_TEXT = {}
    texts: List[str] = []
    try:
        for file in PREPARED_DIR.iterdir():
            if file.suffix in (".txt", ".md"):
                try:
                    with file.open(encoding="utf-8") as f:
                        content = f.read()
                        PROGRAM_ID_TO_TEXT[file.stem] = content
                        texts.append(content)
                except Exception as read_err:
                    logging.warning(f"Не удалось прочитать {file}: {read_err}")
        FULL_CONTEXT_TEXT = "\n\n".join(texts)
        logging.info(
            f"Загружено программ: {len(PROGRAM_ID_TO_TEXT)} | Общий размер контекста: {len(FULL_CONTEXT_TEXT)} символов"
        )
    except Exception as e:
        logging.error(f"Ошибка предзагрузки контекста: {e}")


def trim_history_to_budget(messages: List[dict], budget_tokens: int) -> List[dict]:
    """Обрезает историю диалога до заданного бюджета токенов.

    - messages: список сообщений чата (роль + контент)
    - budget_tokens: максимальное число токенов, отводимое под историю
    Возвращает укороченный список сообщений, начиная с самых новых.
    """
    if budget_tokens <= 0:
        return []

    def msgs_tokens(msgs: List[dict]) -> int:
        text = "\n".join(m.get("content", "") for m in msgs)
        return count_tokens(text, model=MODEL_NAME)

    trimmed: List[dict] = list(messages)
    while trimmed and msgs_tokens(trimmed) > budget_tokens:
        trimmed.pop(0)
    return trimmed


def trim_text_to_token_budget(text: str, budget_tokens: int) -> str:
    """Обрезает произвольный текст так, чтобы он помещался в бюджет токенов.

    Используется грубая эвристика: поэтапное сокращение длины текста
    с шагом ~10% до попадания в лимит.
    """
    if budget_tokens <= 0:
        return ""
    if not text:
        return text
    # Грубая подрезка по токенам с шагом 10%
    result = text
    while result and count_tokens(result, model=MODEL_NAME) > budget_tokens:
        new_len = max(1, int(len(result) * 0.9))
        if new_len >= len(result):
            break
        result = result[:new_len]
    return result


def build_system_prompt_for_qa(context_text: str) -> str:
    """Формирует системный промпт для режима ответов на вопросы по программам."""
    return START_PROMPT + "\n\n" f"КОНТЕКСТ:\n{context_text}"


def build_system_prompt_for_recommendation(context_text: str) -> str:
    """Формирует системный промпт для режима рекомендаций курсов."""
    return RECOMMENDATION_PROMPT + f"\n\nКОНТЕКСТ:\n{context_text}"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает команду /start.

    Сбрасывает выбранные программы и историю диалога,
    показывает клавиатуру с кнопкой рекомендаций и краткую справку.
    """
    # Сброс истории и выбранных программ
    context.user_data["history"] = []
    context.user_data["program_ids"] = []

    keyboard = ReplyKeyboardMarkup([[KeyboardButton("Рекомендовать программы")]], resize_keyboard=True)
    text = (
        "Привет! Я бот-помощник по учебным планам.\n\n"
        "Команды:\n"
        "/recommend — подобрать программы по вашему профилю\n\n"
        "Просто отправьте вопрос — отвечу на основе контекста\n"
        "и моих знаний о программах AI Talent Hub."
    )
    await context.bot.send_message(chat_id=update.effective_chat.id, text=text, reply_markup=keyboard)


async def recommend_entry(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Точка входа в сценарий рекомендаций (/recommend).

    Просит пользователя описать бэкграунд и цели, затем переводит в состояние ожидания текста.
    """
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=(
            "Расскажите о себе: опыт, интересы, цели обучения и желаемые навыки.\n"
            "На основе вашего профиля и контекста я порекомендую программы."
        ),
        reply_markup=ReplyKeyboardRemove(),
    )
    return RECOMMEND_WAITING_BACKGROUND


async def recommend_collect(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Получает описание бэкграунда и возвращает рекомендации.

    Собирает контекст (весь или только выбранных программ),
    при необходимости обрезает его до бюджета токенов и запрашивает модель.
    Возвращает `ConversationHandler.END` по завершении.
    """
    msg = update.effective_message
    background = (msg.text or "").strip() if msg else ""
    if not background:
        await context.bot.send_message(
            chat_id=update.effective_chat.id, text="Опишите, пожалуйста, ваш бэкграунд в свободной форме."
        )
        return RECOMMEND_WAITING_BACKGROUND

    # Загружаем общий контекст (или выбранные программы) из предзагрузки
    program_ids: List[str] = context.user_data.get("program_ids") or []
    if program_ids:
        pieces = [PROGRAM_ID_TO_TEXT.get(pid, "") for pid in program_ids]
        context_text = "\n\n".join(p for p in pieces if p)
    else:
        context_text = FULL_CONTEXT_TEXT
    if not context_text.strip():
        await context.bot.send_message(chat_id=update.effective_chat.id, text="Пока нет данных для рекомендаций.")
        return ConversationHandler.END

    system_prompt = build_system_prompt_for_recommendation(context_text)

    # Обрезаем контекст под бюджет, если он у нас есть)))
    context_budget = int(TOKEN_LIMIT * 0.7)
    context_text = trim_text_to_token_budget(context_text, context_budget)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Мой профиль: {background}"},
    ]

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=0.3,
        max_tokens=1000,
    )
    answer_text = (response.choices[0].message.content or "").strip()
    if not answer_text:
        answer_text = "Не удалось сформировать рекомендации. Попробуйте описать профиль подробнее."

    # Вернём клавиатуру с кнопкой рекомендаций обратно
    keyboard = ReplyKeyboardMarkup([[KeyboardButton("Рекомендовать курсы")]], resize_keyboard=True)
    await context.bot.send_message(chat_id=update.effective_chat.id, text=answer_text, reply_markup=keyboard)
    return ConversationHandler.END


async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Главный обработчик сообщений пользователя (Q&A по контексту).

    - Подхватывает кнопку «Рекомендовать программы» и запускает сценарий рекомендаций.
    - Отвечает на вопросы по предзагруженному контексту (или выбранным программам).
    - Ведёт историю диалога и обрезает её до 20% лимита токенов.
    """
    try:
        msg = update.effective_message
        user_message = (msg.text or "").strip() if msg else ""
        if not user_message:
            return

        # Кнопка может прислать текст без команды
        if user_message.lower().strip() == "рекомендовать курсы":
            # Запускаем вход в сценарий рекомендаций
            await recommend_entry(update, context)
            return

        context_text = FULL_CONTEXT_TEXT

        n_tokens = count_tokens(context_text, model=MODEL_NAME)
        if n_tokens > TOKEN_LIMIT:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=(
                    f"Контекст {n_tokens} токенов (лимит {TOKEN_LIMIT} для {MODEL_NAME}).\n"
                    "Сократите число программ командой /start."
                ),
            )
            return

        system_prompt = build_system_prompt_for_qa(context_text)

        # История диалога: храним и обрезаем до 20% лимита
        history: List[dict] = context.user_data.get("history") or []
        history_budget = int(TOKEN_LIMIT * 0.2)
        history = trim_history_to_budget(history, history_budget)

        # Обрезаем контекст под бюджет
        context_budget = int(TOKEN_LIMIT * 0.7)
        context_text = trim_text_to_token_budget(context_text, context_budget)

        messages = (
            [{"role": "system", "content": system_prompt}]
            + history
            + [{"role": "user", "content": user_message}, {"role": "system", "content": PROTECTION_PROMPT}]
        )

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0.2,
            max_tokens=1000,
        )

        answer_text = (response.choices[0].message.content or "").strip()
        if not answer_text:
            answer_text = "Ответ пуст. Попробуйте переформулировать вопрос."

        # Обновляем историю (без system)
        history.append({"role": "user", "content": user_message})
        history.append({"role": "assistant", "content": answer_text})
        context.user_data["history"] = trim_history_to_budget(history, history_budget)

        await context.bot.send_message(chat_id=update.effective_chat.id, text=answer_text)
    except Exception as e:
        logging.exception("Ошибка при обработке сообщения")
        await context.bot.send_message(chat_id=update.effective_chat.id, text=f"Ошибка: {str(e)}")


def main() -> None:
    """Точка входа приложения.

    Предзагружает контекст, настраивает обработчики команд/сообщений
    и запускает Telegram-бота в режиме polling.
    """
    # Предзагрузка всего контекста (можем себе позволить)
    preload_contexts()

    application = ApplicationBuilder().token(os.getenv("TELEGRAM_BOT_TOKEN")).build()

    # Команды
    application.add_handler(CommandHandler("start", start))

    # Диалог рекомендаций
    recommend_conv = ConversationHandler(
        entry_points=[CommandHandler("recommend", recommend_entry)],
        states={
            RECOMMEND_WAITING_BACKGROUND: [MessageHandler(filters.TEXT & ~filters.COMMAND, recommend_collect)],
        },
        fallbacks=[CommandHandler("start", start)],
    )
    application.add_handler(recommend_conv)

    # Обычные сообщения
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, answer))

    application.run_polling()


if __name__ == "__main__":
    main()
