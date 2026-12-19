from aiogram import Bot
from aiogram.enums import ContentType
from aiogram.types import BufferedInputFile, Message

import asyncio
import logging
import uuid


logger = logging.getLogger(__name__)


async def _download_file(
    bot: Bot,
    file_id: str,
    extension: str
) -> BufferedInputFile | None:
    semaphore = asyncio.Semaphore(5)
    async with semaphore:
        file = await bot.get_file(file_id)
        if file.file_size and file.file_size > 20 * 1024 * 1024:
            return None
        data = await bot.download_file(file.file_path)
        return BufferedInputFile(
            file=data.read(),
            filename=f'self_destruct_{uuid.uuid4()}.{extension}'
        )


async def process_self_destruct(
    bot: Bot,
    owner_id: int,
    message: Message
) -> None:
    reply = message.reply_to_message
    if reply is None or not reply.has_protected_content:
        return
    if message.from_user.id == owner_id and not reply.has_protected_content:
        return
    protected = bool(reply.has_protected_content)
    try:
        match reply.content_type:
            case ContentType.PHOTO:
                file_id = reply.photo[-1].file_id
                if protected:
                    media = await _download_file(bot, file_id, 'jpg')
                    if media is None:
                        return
                else:
                    media = file_id
                await bot.send_photo(
                    chat_id=owner_id,
                    photo=media,
                    caption=reply.caption
                )
            case ContentType.VIDEO:
                file_id = reply.video.file_id
                if protected:
                    media = await _download_file(bot, file_id, 'mp4')
                    if media is None:
                        return
                else:
                    media = file_id
                await bot.send_video(
                    chat_id=owner_id,
                    video=media,
                    caption=reply.caption
                )
            case _:
                return
    except Exception as e:
        logger.error(f'Self-destruct processing failed: {e}')