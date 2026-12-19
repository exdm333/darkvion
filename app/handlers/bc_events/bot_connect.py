from aiogram import Bot, Router, F
from aiogram.types import BusinessConnection

from ...utils.bc_cache import set_bc_owner, invalidate_bc_owner


bot_connect_router = Router(name='bot_connect_router')


@bot_connect_router.business_connection()
async def cmd_business_connection(
    event: BusinessConnection,
    bot: Bot
) -> None:
    bc_owner = event.user.id
    if event.is_enabled:
        await set_bc_owner(event.id, {
            'id': event.user.id,
            'first_name': event.user.first_name,
            'last_name': event.user.last_name,
            'username': event.user.username,
            'language_code': event.user.language_code
        })
        await bot.send_message(
            chat_id=bc_owner,
            text='✅'
        )
    else:
        await invalidate_bc_owner(event.id)
        await bot.send_message(
            chat_id=bc_owner,
            text='❌'
        )