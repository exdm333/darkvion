from sqlalchemy import select, insert, func
from sqlalchemy.ext.asyncio import AsyncSession

from aiogram.types import Message as TgMessage, User as TgUser

from ..models import Message, User
from ...services.mirrors import current_bot
from ..message_details import service_text

from typing import Any


def sender_info(author: TgUser) -> dict:
    return {
        'telegram_id': author.id, 'first_name': author.first_name,
        'last_name': author.last_name, 'username': author.username,
        'is_bot': author.is_bot, 'is_premium': author.is_premium,
    }


class MessageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        
    async def save_message(
        self, 
        telegram_id: int, 
        owner_firstname: str | None, 
        owner_lastname: str | None,
        owner_username: str | None,
        message: TgMessage
    ) -> None:
        msg_data = self.extract_message_data(telegram_id, owner_firstname, owner_lastname, owner_username, message)
        await self.session.execute(insert(Message).values(**msg_data))
        
    async def incoming(self, owner_id: int, peer_id: int, ids: list[int]) -> list[Message]:
        stmt = select(Message).where(
            Message.telegram_id == owner_id,
            Message.telegram_message_id.in_(ids),
            Message.sender_data.contains({'telegram_id': peer_id}),
            Message.recipient_data.contains({'telegram_id': owner_id}),
        ).order_by(Message.id.desc()).with_for_update()
        rows = await self.session.scalars(stmt)
        latest = {}
        for message in rows:
            latest.setdefault(message.telegram_message_id, message)
        return list(latest.values())

    async def get_messages_statistics(
        self,
        telegram_id: int,
        sent_only: bool = True
    ) -> dict[str, int]:
        query = (
            select(
                Message.content_type,
                func.count(Message.id).label('count')
            )
            .where(Message.telegram_id == telegram_id)
            .group_by(Message.content_type)
        )

        if sent_only:
            query = query.where(
                Message.sender_data.contains({
                    'telegram_id': telegram_id
                })
            )
        result = await self.session.execute(query)
        return {
            row.content_type: row.count
            for row in result
        }
        
    @staticmethod
    def extract_message_data(
        telegram_id: int, 
        owner_firstname: str | None,
        owner_lastname: str | None,
        owner_username: str | None,
        message: TgMessage
    ) -> dict[str, Any]:
        sender: dict[str, Any]
        recipient: dict[str, Any]
        if message.from_user.id == telegram_id:
            sender = {
                'telegram_id': telegram_id,
                'first_name': owner_firstname,
                'last_name': owner_lastname,
                'username': owner_username
            }
            recipient = {
                'telegram_id': message.chat.id,
                'first_name': message.chat.first_name,
                'last_name': message.chat.last_name,
                'username': message.chat.username,
            }
        else:
            sender = sender_info(message.from_user)
            recipient = {
                'telegram_id': telegram_id,
                'first_name': owner_firstname,
                'last_name': owner_lastname,
                'username': owner_username
            }
        data: dict[str, Any] = {
            'telegram_id': telegram_id,
            'sender_data': sender,
            'recipient_data': recipient,
            'telegram_message_id': message.message_id,
            'content_type': message.content_type,
            'message_text': message.text if message.content_type == 'text' else None,
            'message_data': {}
        }
        metadata: dict[str, Any] = {}
        
        match message.content_type:
            case 'text':
                if message.reply_to_message:
                    metadata['reply_to'] = message.reply_to_message.message_id
                    
            case 'photo':
                metadata.update({
                    'file_ids': [p.file_id for p in message.photo],
                    'caption': message.caption,
                })
                
            case 'video':
                video = message.video
                metadata.update({
                    'file_id': video.file_id,
                    'caption': message.caption,
                    'duration': video.duration,
                    'width': video.width,
                    'height': video.height
                })
                
            case 'video_note':
                video_note = message.video_note
                metadata.update({
                    'file_id': video_note.file_id,
                    'duration': video_note.duration,
                    'length': video_note.length
                })
                
            case 'voice':
                voice = message.voice
                metadata.update({
                    'file_id': voice.file_id,
                    'duration': voice.duration
                })
                
            case 'document':
                document = message.document
                metadata.update({
                    'file_id': document.file_id,
                    'file_name': document.file_name,
                    'mime_type': document.mime_type,
                    'file_size': document.file_size,
                    'caption': message.caption
                })
                
            case 'audio':
                audio = message.audio
                metadata.update({
                    'file_id': audio.file_id,
                    'title': audio.title,
                    'performer': audio.performer,
                    'duration': audio.duration
                })
                
            case 'sticker':
                sticker = message.sticker
                metadata.update({
                    'file_id': sticker.file_id,
                    'emoji': sticker.emoji,
                    'set_name': sticker.set_name,
                    'is_animated': sticker.is_animated,
                    'is_video': sticker.is_video
                })
                
            case 'animation':
                animation = message.animation
                metadata.update({
                    'file_id': animation.file_id,
                    'caption': message.caption,
                    'duration': animation.duration,
                    'width': animation.width,
                    'height': animation.height
                })
                
            case 'location':
                location = message.location
                metadata.update({
                    'latitude': location.latitude,
                    'longitude': location.longitude,
                    'horizontal_accuracy': location.horizontal_accuracy
                })
                
            case 'venue':
                venue = message.venue
                metadata.update({
                    'title': venue.title,
                    'address': venue.address,
                    'latitude': venue.location.latitude,
                    'longitude': venue.location.longitude,
                    'foursquare_id': venue.foursquare_id
                })
                
            case 'contact':
                contact = message.contact
                metadata.update({
                    'phone_number': contact.phone_number,
                    'first_name': contact.first_name,
                    'last_name': contact.last_name,
                    'vcard': contact.vcard,
                    'user_id': contact.user_id
                })
                
            case 'dice':
                dice = message.dice
                metadata.update({
                    'emoji': dice.emoji,
                    'value': dice.value
                })
                
            case 'poll':
                poll = message.poll
                metadata.update({
                    'question': poll.question,
                    'options': [o.text for o in poll.options],
                    'total_voter_count': poll.total_voter_count,
                    'is_closed': poll.is_closed,
                    'is_anonymous': poll.is_anonymous,
                    'type': poll.type,
                    'allows_multiple_answers': poll.allows_multiple_answers
                })
                if poll.type == 'quiz' and poll.correct_option_id is not None:
                    metadata['correct_option_id'] = poll.correct_option_id
                    
            case 'new_chat_photo':
                metadata['file_ids'] = [p.file_id for p in message.new_chat_photo]
            case 'live_photo':
                metadata['file_id'] = message.live_photo.file_id
            case _:
                kind = str(message.content_type.value)
                value = message.model_dump(mode="json", include={kind}, exclude_none=True).get(kind)
                metadata["details"] = service_text(kind, value)

        metadata["sent_at"] = message.date.isoformat()
        entities = message.entities or message.caption_entities
        if entities:
            metadata["formatting"] = [
                {"type": e.type, "offset": e.offset, "length": e.length}
                for e in entities if e.type in {
                    "bold", "italic", "underline", "strikethrough", "code", "pre",
                    "blockquote", "expandable_blockquote", "spoiler",
                }
            ]
        if message.caption:
            metadata["caption"] = message.caption
        if message.has_protected_content:
            metadata["protected"] = True
        if message.reply_to_message:
            metadata["reply_to"] = message.reply_to_message.message_id
        attachment = getattr(message, message.content_type.value, None)
        for field in ("file_size", "file_name", "mime_type", "duration"):
            value = getattr(attachment, field, None)
            if value is not None:
                metadata[field] = value
        if current_bot.get():
            metadata["mirror_id"] = current_bot.get()
        data["message_data"] = metadata
        return data
