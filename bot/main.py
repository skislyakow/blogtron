import logging
import os
from datetime import datetime
from html import escape as escape_html
from typing import Any, Dict, List, Tuple

import httpx
from dotenv import load_dotenv
from telegram import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
REQUEST_TIMEOUT = float(os.getenv("API_TIMEOUT", "10"))
POSTS_PER_PAGE = 8


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Приветствие при команде /start."""
    if update.message is None:
        return
    await update.message.reply_text(
        "Привет! Я бот для показа постов из блога. "
        "Используй /posts, чтобы увидеть список, и /help для списка команд."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Показывает список доступных команд."""
    if update.message is None:
        return
    await update.message.reply_text(
        "/start — приветствие\n"
        "/posts — список постов с кнопками\n"
        "/help — эта справка"
    )


def build_posts_keyboard(
    posts: List[Dict[str, Any]], page: int = 0
) -> Tuple[InlineKeyboardMarkup, int, int]:
    """Строит клавиатуру с постраничным списком постов.

    Возвращает разметку, текущую страницу и общее число страниц.
    """
    total_pages = max(1, (len(posts) + POSTS_PER_PAGE - 1) // POSTS_PER_PAGE)
    page = max(0, min(page, total_pages - 1))
    chunk = posts[page * POSTS_PER_PAGE : (page + 1) * POSTS_PER_PAGE]

    keyboard = [
        [InlineKeyboardButton(post["title"], callback_data=f"post_{post['id']}")]
        for post in chunk
    ]
    navigation = []
    if page > 0:
        navigation.append(
            InlineKeyboardButton("◀ Назад", callback_data=f"posts_page_{page - 1}")
        )
    if page < total_pages - 1:
        navigation.append(
            InlineKeyboardButton("Вперёд ▶", callback_data=f"posts_page_{page + 1}")
        )
    if navigation:
        keyboard.append(navigation)
    return InlineKeyboardMarkup(keyboard), page, total_pages


def back_to_list_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("« К списку постов", callback_data="posts_page_0")]]
    )


def format_post(post: Dict[str, Any]) -> str:
    """Форматирует пост в HTML, экранируя данные, пришедшие из API."""
    created_at = datetime.fromisoformat(post["created_at"])
    formatted_date = created_at.strftime("%d.%m.%Y %H:%M")
    return (
        f"<b>{escape_html(post['title'])}</b>\n\n"
        f"{escape_html(post['text'])}\n\n"
        f"<i>Дата создания: {formatted_date} UTC</i>"
    )


async def fetch_posts() -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(f"{API_BASE_URL}/posts/")
        response.raise_for_status()
        return response.json()


async def fetch_post(post_id: int) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        response = await client.get(f"{API_BASE_URL}/posts/{post_id}")
        response.raise_for_status()
        return response.json()


async def show_posts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Показывает первую страницу списка постов."""
    if update.message is None:
        return
    try:
        posts = await fetch_posts()
    except httpx.HTTPStatusError as exc:
        logger.error("HTTP error fetching posts: %s", exc.response.text)
        await update.message.reply_text(
            f"Ошибка API (HTTP {exc.response.status_code}). Попробуйте позже."
        )
        return
    except httpx.RequestError as exc:
        logger.error("Network error fetching posts: %s", exc)
        await update.message.reply_text(
            "Не удалось подключиться к API. Проверьте, что сервер запущен."
        )
        return
    except Exception as exc:
        logger.exception("Unexpected error fetching posts: %s", exc)
        await update.message.reply_text("Непредвиденная ошибка. Попробуйте позже.")
        return

    if not posts:
        await update.message.reply_text(
            "Постов пока нет. Добавьте их через API-админку!"
        )
        return

    markup, page, total_pages = build_posts_keyboard(posts)
    await update.message.reply_text(
        f"Выберите пост (стр. {page + 1}/{total_pages}):", reply_markup=markup
    )


async def show_posts_page(query: CallbackQuery, page: int) -> None:
    """Показывает запрошенную страницу списка постов."""
    try:
        posts = await fetch_posts()
        if not posts:
            await query.edit_message_text("Постов пока нет.")
            return
        markup, current, total_pages = build_posts_keyboard(posts, page)
        await query.edit_message_text(
            f"Выберите пост (стр. {current + 1}/{total_pages}):", reply_markup=markup
        )
    except httpx.HTTPStatusError as exc:
        logger.error("HTTP error fetching posts: %s", exc.response.text)
        await query.edit_message_text(
            f"Ошибка API (HTTP {exc.response.status_code}). Попробуйте позже."
        )
    except httpx.RequestError as exc:
        logger.error("Network error fetching posts: %s", exc)
        await query.edit_message_text("Не удалось подключиться к API.")
    except Exception as exc:
        logger.exception("Unexpected error fetching posts: %s", exc)
        await query.edit_message_text("Непредвиденная ошибка. Попробуйте позже.")


async def show_post_detail(query: CallbackQuery, post_id: int) -> None:
    """Показывает текст поста с кнопкой возврата к списку."""
    try:
        post = await fetch_post(post_id)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            await query.edit_message_text(
                "Пост не найден или был удалён.", reply_markup=back_to_list_keyboard()
            )
        else:
            logger.error("HTTP error fetching post: %s", exc.response.text)
            await query.edit_message_text(
                f"Ошибка при получении поста (HTTP {exc.response.status_code}).",
                reply_markup=back_to_list_keyboard(),
            )
        return
    except httpx.RequestError as exc:
        logger.error("Network error fetching post: %s", exc)
        await query.edit_message_text(
            "Не удалось подключиться к API.", reply_markup=back_to_list_keyboard()
        )
        return
    except Exception as exc:
        logger.exception("Unexpected error fetching post: %s", exc)
        await query.edit_message_text(
            "Непредвиденная ошибка.", reply_markup=back_to_list_keyboard()
        )
        return

    await query.edit_message_text(
        format_post(post), parse_mode="HTML", reply_markup=back_to_list_keyboard()
    )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обрабатывает нажатия на кнопки постов и навигации."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()

    data = query.data
    if data.startswith("posts_page_"):
        await show_posts_page(query, int(data.removeprefix("posts_page_")))
    elif data.startswith("post_"):
        await show_post_detail(query, int(data.removeprefix("post_")))
    else:
        await query.edit_message_text("Неизвестный запрос.")


def main() -> None:
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не установлен в .env файле.")
        print("Ошибка: BOT_TOKEN не установлен. Добавьте его в файл .env")
        return

    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("posts", show_posts))
    application.add_handler(
        CallbackQueryHandler(button_callback, pattern=r"^(post_\d+|posts_page_\d+)$")
    )

    logger.info("Бот запущен. Ожидание обновлений...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
