from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    SettingsAction, SettingsCD, NotificationType
)

from html import escape


def cmd_settings_rich(
    i18n: I18nContext,
    lang: str,
    command_prefix: str | None,
    notify_on_delete: bool,
    notify_on_edit: bool
) -> InputRichMessage:
    LANGUAGES: dict[str, str] = {
        'ru': 'Русский',
        'en': 'English'
    }
    NOTIFICATIONS: tuple[bool, bool] = (
        notify_on_delete,
        notify_on_edit
    )
    language_name = LANGUAGES.get(lang, lang.upper())
    language_btn = SettingsCD(
        action=SettingsAction.CHANGE_LANGUAGE,
    ).pack()
    delete_btn = SettingsCD(
        action=SettingsAction.TOGGLE_NOTIFICATIONS,
        notification=NotificationType.DELETE
    ).pack()
    edit_btn = SettingsCD(
        action=SettingsAction.TOGGLE_NOTIFICATIONS,
        notification=NotificationType.EDIT
    ).pack()
    enabled_notifications = sum(NOTIFICATIONS)
    total_notifications = len(NOTIFICATIONS)
    back_btn = NavigationCD(
        action=NavigationAction.PROFILE,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            <b>НАСТРОЙКИ</b>
        </td>
    </tr>
</table>

<hr>

<table>
    <tr>
        <td align="left">
            <b>Язык интерфейса</b>
        </td>
        <td align="right">
            <b>{language_name}</b>
        </td>
    </tr>
</table>

<tg-button-row>
    <tg-button type="callback_data" data="{escape(language_btn)}">
        {escape(i18n('settings-btn-language'))}
    </tg-button>
</tg-button-row>

<table>
    <tr>
        <td align="left">
            <b>Уведомления</b>
        </td>
        <td align="right">
            <b>{enabled_notifications} / {total_notifications}</b>
        </td>
    </tr>
</table>

<tg-button-row>
    <tg-button type="callback_data" style="{'success' if notify_on_delete is True else 'danger'}" data="{escape(delete_btn)}">
        <b>Удаление</b>
    </tg-button>

    <tg-button type="callback_data" style="{'success' if notify_on_edit is True else 'danger'}" data="{escape(edit_btn)}">
        <b>Редактирование</b>
    </tg-button>
</tg-button-row>

<hr>

<b>{i18n('prefix-label')}</b> <code>{escape(command_prefix or '. / !')}</code>
{i18n('prefix-help')}

<tg-button-row>
    <tg-button type="callback_data" style="primary" data="{escape(back_btn)}">
        {escape(i18n('btn-back'))}
    </tg-button>
</tg-button-row>
'''
    return InputRichMessage(html=text)