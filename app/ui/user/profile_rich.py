from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ...callbacks import (
    NavigationAction, NavigationCD,
    ProfileAction, ProfileCD
)

from html import escape


def cmd_profile_rich(
    i18n: I18nContext,
    bot_name: str,
    telegram_id: str,
    full_name: str,
    username: str | None,
    created_at: str
) -> InputRichMessage:
    settings_btn = ProfileCD(
        action=ProfileAction.SETTINGS,
    ).pack()
    back_btn = NavigationCD(
        action=NavigationAction.START,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            {i18n('profile-title')}
        </td>
    </tr>
</table>

<hr>

<table compact>
    <tr>
        <td align="left">
            {i18n('profile-id-text')}
        </td>
        <td align="right">
            <tg-button type="copy_text" text="{telegram_id}">
                {telegram_id}
            </tg-button>
        </td>
    </tr>

    <tr>
        <td align="left">
            {i18n('profile-name-text')}
        </td>
        <td align="right">
            <tg-button type="copy_text" text="{full_name}">
                {escape(full_name)}
            </tg-button>
        </td>
    </tr>

    <tr>
        <td align="left">
            {i18n('profile-username-text')}
        </td>
        <td align="right">
            {
                f'<tg-button type="copy_text" text="{'@' + username}">'
                f'{escape('@' + username)}'
                '</tg-button>'
                if username is not None
                else '<b>-</b>'
            }
        </td>
    </tr>

    <tr>
        <td align="left">
            {i18n('profile-created-at-text')}
        </td>
        <td align="right">
            <i>{created_at}</i>
        </td>
</table>

<tg-button-row>
    <tg-button type="callback_data" data="{settings_btn}">
        {i18n('profile-btn-settings')}
    </tg-button>
</tg-button-row>

<tg-button-row>
    <tg-button type="callback_data" style="primary" data="{back_btn}">
        {i18n('btn-back')}
    </tg-button>
</tg-button-row>
'''
    return InputRichMessage(html=text)