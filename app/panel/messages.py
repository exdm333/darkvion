"""Public presentation of saved Telegram messages. Never expose raw updates or file IDs."""
import asyncio
import json

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiohttp import ClientError, web

from ..core import settings
from ..database.models import Mirror
from ..database.session import async_session
from ..services.mirrors import decrypt
from cryptography.fernet import InvalidToken
from sqlalchemy import select
from ..database.message_details import service_text

LABELS = {
    "text": "Текст", "animation": "Анимация", "audio": "Аудио", "document": "Документ",
    "live_photo": "Живое фото", "paid_media": "Платное медиа", "photo": "Фото",
    "sticker": "Стикер", "story": "История", "video": "Видео", "video_note": "Видеосообщение",
    "voice": "Голосовое сообщение", "checklist": "Список задач", "contact": "Контакт",
    "dice": "Игральная кость", "game": "Игра", "poll": "Опрос", "venue": "Место",
    "location": "Геопозиция", "new_chat_members": "Новые участники", "left_chat_member": "Участник вышел",
    "chat_owner_left": "Владелец вышел", "chat_owner_changed": "Владелец изменён",
    "new_chat_title": "Новое название чата", "new_chat_photo": "Новое фото чата",
    "delete_chat_photo": "Фото чата удалено", "group_chat_created": "Группа создана",
    "supergroup_chat_created": "Супергруппа создана", "channel_chat_created": "Канал создан",
    "message_auto_delete_timer_changed": "Изменён таймер автоудаления",
    "migrate_to_chat_id": "Переезд в чат", "migrate_from_chat_id": "Переезд из чата",
    "pinned_message": "Закреплено сообщение", "invoice": "Счёт", "successful_payment": "Оплата",
    "refunded_payment": "Возврат платежа", "users_shared": "Переданы пользователи",
    "chat_shared": "Передан чат", "gift": "Подарок", "unique_gift": "Уникальный подарок",
    "gift_upgrade_sent": "Улучшение подарка", "connected_website": "Подключён сайт",
    "write_access_allowed": "Разрешена отправка сообщений", "passport_data": "Telegram Passport",
    "proximity_alert_triggered": "Уведомление о приближении", "boost_added": "Добавлен голос",
    "chat_background_set": "Фон чата изменён", "checklist_tasks_done": "Статус задач изменён",
    "checklist_tasks_added": "Добавлены задачи", "direct_message_price_changed": "Цена сообщений изменена",
    "forum_topic_created": "Тема создана", "forum_topic_edited": "Тема изменена",
    "forum_topic_closed": "Тема закрыта", "forum_topic_reopened": "Тема открыта",
    "general_forum_topic_hidden": "Общая тема скрыта", "general_forum_topic_unhidden": "Общая тема открыта",
    "giveaway_created": "Создан розыгрыш", "giveaway": "Розыгрыш", "giveaway_winners": "Победители розыгрыша",
    "giveaway_completed": "Розыгрыш завершён", "managed_bot_created": "Создан управляемый бот",
    "paid_message_price_changed": "Стоимость сообщения изменена", "poll_option_added": "Добавлен ответ",
    "poll_option_deleted": "Удалён ответ", "suggested_post_approved": "Публикация одобрена",
    "suggested_post_approval_failed": "Ошибка одобрения публикации",
    "suggested_post_declined": "Публикация отклонена", "suggested_post_paid": "Публикация оплачена",
    "suggested_post_refunded": "Возврат за публикацию", "video_chat_scheduled": "Видеочат запланирован",
    "video_chat_started": "Видеочат начался", "video_chat_ended": "Видеочат завершён",
    "video_chat_participants_invited": "Приглашение в видеочат", "web_app_data": "Данные мини-приложения",
    "rich_message": "Форматированное сообщение", "community_chat_added": "Чат сообщества добавлен",
    "community_chat_removed": "Чат сообщества удалён", "community_chat_joined": "Вход в сообщество",
    "user_shared": "Передан пользователь", "unknown": "Неизвестный тип", "any": "Сообщение",
}

FORMATS = {
    "photo": "image/jpeg", "new_chat_photo": "image/jpeg", "live_photo": "video/mp4",
    "video": "video/mp4", "video_note": "video/mp4", "voice": "audio/ogg",
    "audio": "audio/mpeg", "sticker": "image/webp", "animation": "video/mp4",
    "document": "application/octet-stream",
}
LIMIT = 20 * 1024 * 1024
SLOTS = asyncio.Semaphore(3)


def file_info(kind, data, preview=False):
    if kind not in FORMATS or data.get("protected"):
        return None, None
    ids = data.get("file_ids") or []
    file_id = ids[0 if preview else -1] if ids else data.get("file_id")
    mime = FORMATS[kind]
    if kind == "sticker":
        if data.get("is_animated"):
            mime = "application/x-tgsticker"
        elif data.get("is_video"):
            mime = "video/webm"
    if kind in ("animation", "audio", "video", "voice") and data.get("mime_type") in {
        "image/gif", "video/mp4", "video/webm", "audio/mpeg", "audio/ogg", "audio/mp4", "audio/wav"
    }:
        mime = data["mime_type"]
    return file_id, mime


def describe(kind, data):
    info = {key: data[key] for key in (
        "file_name", "file_size", "duration", "title", "performer", "emoji", "set_name",
        "latitude", "longitude", "address", "first_name", "last_name", "phone_number",
        "value", "question", "options", "total_voter_count", "is_closed", "reply_to", "details", "formatting",
    ) if data.get(key) is not None}
    if data.get("raw_data"):
        try:
            raw = json.loads(data["raw_data"])
            info["details"] = service_text(kind, raw.get(kind))
        except (ValueError, AttributeError, TypeError):
            pass
    file_id, mime = file_info(kind, data)
    if file_id:
        info["mime"] = mime
        info["preview"] = len(data.get("file_ids") or []) > 1
    return info


async def download_file(kind, data, preview):
    file_id, mime = file_info(kind, data, preview)
    if not file_id:
        raise web.HTTPNotFound()
    try:
        token = settings.BOT_TOKEN.get_secret_value()
        if data.get("mirror_id"):
            async with async_session() as session:
                encrypted = await session.scalar(select(Mirror.encrypted).where(
                    Mirror.bot_id == data["mirror_id"], Mirror.enabled))
            if not encrypted:
                raise web.HTTPNotFound()
            token = decrypt(encrypted)
        async with SLOTS, asyncio.timeout(35), Bot(token) as bot:
            file = await bot.get_file(file_id)
            if not file.file_path:
                raise web.HTTPNotFound()
            if (file.file_size or 0) > LIMIT:
                raise web.HTTPRequestEntityTooLarge(max_size=LIMIT, actual_size=file.file_size)
            stream = await bot.download_file(file.file_path)
            if not stream:
                raise web.HTTPNotFound()
            return web.Response(body=stream.getvalue(), content_type=mime, headers={
                "Cache-Control": "private, no-store", "Content-Disposition": "attachment",
                "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'",
            })
    except (InvalidToken, TimeoutError, TelegramAPIError, ClientError, ValueError):
        raise web.HTTPBadGateway() from None
