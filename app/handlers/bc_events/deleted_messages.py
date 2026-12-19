from aiogram import Bot, Router, F
from aiogram.types import BusinessMessagesDeleted
from aiogram_i18n import I18nContext

from ...database.models import Message
from ...database.repositories import UserRepository, MessageRepository
from ...utils.bc_cache import get_bc_owner

from html import escape
from datetime import timezone, timedelta

import asyncio
import logging


deleted_messages_router = Router(name='deleted_messages_router')
logger = logging.getLogger(__name__)


@deleted_messages_router.deleted_business_messages()
async def cmd_deleted_messages(
    event: BusinessMessagesDeleted,
    bot: Bot,
    user_repo: UserRepository,
    message_repo: MessageRepository,
    i18n: I18nContext
) -> None:
    owner = await get_bc_owner(bot, event.business_connection_id)
    if not owner:
        return
    owner_id = owner['id']
    user_data = await user_repo.get_user(telegram_id=owner_id)
    if user_data.notify_on_delete is False:
        return
    messages = await message_repo.get_messages_bulk(owner_id, event.message_ids)
    if not messages:
        return
    tasks = [
    _send_notification(bot, owner_id, message, i18n)
    for message in messages
    if message.sender_data.get('telegram_id') != owner_id
    ]

    results = await asyncio.gather(*tasks, return_exceptions=True)

    for message, result in zip(
        [m for m in messages if m.sender_data.get('telegram_id') != owner_id],
        results
    ):
        if isinstance(result, Exception):
            logger.error(
                'Failed to send deleted message notification. '
                'owner_id=%s, message_id=%s',
                owner_id,
                message.telegram_message_id,
                exc_info=(type(result), result, result.__traceback__)
            )


async def _send_notification(
    bot: Bot,
    owner_id: int,
    message: Message,
    i18n: I18nContext
) -> None:
    sender = message.sender_data
    sender_firstname = sender.get('first_name') or ''
    sender_lastname = sender.get('last_name') or ''
    sender_fullname = escape(f'{sender_firstname} {sender_lastname}'.strip()) or ''
    sender_username = escape('@' + sender.get('username')) if sender.get('username') else '?'
    created_at_local = message.created_at.astimezone(timezone(timedelta(hours=3)))
    formatted_date = created_at_local.strftime('%d.%m.%Y %H:%M:%S')
    message_data = message.message_data
    match message.content_type:
        case 'text':
            text = message.message_text or '*'
            await bot.send_message(
                chat_id=owner_id,
                text=i18n(
                    'message-deleted-text',
                    user_id=str(sender.get('telegram_id')),
                    user_fullname=sender_fullname,
                    user_username=sender_username,
                    message=text,
                    date=formatted_date
                ))
        case 'photo':
            file_ids = message_data.get('file_ids', [])
            if file_ids:
                await bot.send_photo(
                    chat_id=owner_id,
                    photo=file_ids[-1],
                    caption=i18n(
                        'message-deleted-photo',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        caption=message_data.get('caption') if message_data.get('caption') else '-',
                        date=formatted_date
                ))
        case 'video':
            if file_id := message_data.get('file_id'):
                await bot.send_video(
                    chat_id=owner_id,
                    video=file_id,
                    caption=i18n(
                        'message-deleted-video',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        caption=message_data.get('caption') if message_data.get('caption') else '-',
                        date=formatted_date
                ))
        case 'video_note':
            if file_id := message_data.get('file_id'):
                vn_message = await bot.send_video_note(
                    chat_id=owner_id,
                    video_note=file_id
                )
                await vn_message.reply(
                    i18n(
                        'message-deleted-video-note',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'voice':
            if file_id := message_data.get('file_id'):
                await bot.send_voice(
                    chat_id=owner_id,
                    voice=file_id,
                    caption=i18n(
                        'message-deleted-voice',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'document':
            if file_id := message_data.get('file_id'):
                await bot.send_document(
                    chat_id=owner_id,
                    document=file_id,
                    caption=i18n(
                        'message-deleted-document',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'audio':
            if file_id := message_data.get('file_id'):
                await bot.send_audio(
                    chat_id=owner_id,
                    audio=file_id,
                    caption=i18n(
                        'message-deleted-audio',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'sticker':
            if file_id := message_data.get('file_id'):
                st_message = await bot.send_sticker(
                    chat_id=owner_id,
                    sticker=file_id
                )
                await st_message.reply(
                    i18n(
                        'message-deleted-sticker',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'animation':
            if file_id := message_data.get('file_id'):
                await bot.send_animation(
                    chat_id=owner_id,
                    animation=file_id,
                    caption=i18n(
                        'message-deleted-animation',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'location':
            lat, lon = message_data.get('latitude'), message_data.get('longitude')
            if lat and lon:
                lc_message = await bot.send_location(
                    chat_id=owner_id,
                    latitude=lat,
                    longitude=lon
                )
                await lc_message.reply(
                    i18n(
                        'message-deleted-location',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'venue':
            venue_data = message_data
            if all(k in venue_data for k in ['latitude', 'longitude', 'title', 'address']):
                ve_message = await bot.send_venue(
                    chat_id=owner_id,
                    latitude=venue_data['latitude'],
                    longitude=venue_data['longitude'],
                    title=venue_data['title'],
                    address=venue_data['address']
                )
                await ve_message.reply(
                    i18n(
                        'message-deleted-venue',
                        user_id=str(sender.get('telegram_id')),
                        user_fullname=sender_fullname,
                        user_username=sender_username,
                        date=formatted_date
                ))
        case 'contact':
            contact_data = message_data
            ct_message = await bot.send_contact(
                chat_id=owner_id,
                phone_number=contact_data.get('phone_number'),
                first_name=contact_data.get('first_name'),
                last_name=contact_data.get('last_name'),
                vcard=contact_data.get('vcard')
            )
            await ct_message.reply(
                i18n(
                    'message-deleted-contact',
                    user_id=str(sender.get('telegram_id')),
                    user_fullname=sender_fullname,
                    user_username=sender_username,
                    date=formatted_date
                ))
        case 'poll':
            poll_data = message_data
            pl_message = await bot.send_poll(
                chat_id=owner_id,
                question=poll_data.get('question'),
                options=poll_data.get('options'),
                correct_option_id=poll_data.get('correct_option_id'),
                type=poll_data.get('type', 'regular')
            )
            await pl_message.reply(
                i18n(
                    'message-deleted-poll',
                    user_id=str(sender.get('telegram_id')),
                    user_fullname=sender_fullname,
                    user_username=sender_username,
                    date=formatted_date
            ))
        case _:
            await bot.send_message(
                chat_id=owner_id,
                text=i18n(
                    'message-deleted-unknown',
                    user_id=str(sender.get('telegram_id')),
                    user_fullname=sender_fullname,
                    user_username=sender_username,
                    date=formatted_date
            ))