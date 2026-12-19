from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

from aiogram_i18n import I18nContext

from ...callbacks import SettingsAction, SettingsCD
from ...database.repositories import UserRepository
from ...ui.user.settings.settings_rich import cmd_settings_rich


notifications_router = Router(name='notifications')

@notifications_router.callback_query(SettingsCD.filter(F.action == SettingsAction.TOGGLE_NOTIFICATIONS))
async def cmd_toggle_notification(
    event: CallbackQuery,
    callback_data: SettingsCD,
    user_repo: UserRepository,
    i18n: I18nContext
) -> None:
    user = event.from_user
    if not isinstance(event.message, Message):
        await event.answer()
        return
    if callback_data.notification is None:
        await event.answer()
        return
    result = await user_repo.toggle_notification(
        telegram_id=user.id,
        notification=callback_data.notification
    )
    if result is None:
        await event.answer('Пользователь не найден', show_alert=True)
        return
    notify_on_delete, notify_on_edit, lang, prefix = result
    rich_message = cmd_settings_rich(
        i18n,
        lang=lang,
        command_prefix=prefix,
        notify_on_delete=notify_on_delete,
        notify_on_edit=notify_on_edit
    )
    await event.answer()
    await event.message.edit_text(
        rich_message=rich_message
    )