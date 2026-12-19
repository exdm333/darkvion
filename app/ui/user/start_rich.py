from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ...callbacks import (
    NavigationAction, NavigationCD,
    StartAction, StartCD
)

from html import escape


def cmd_start_rich(
    i18n: I18nContext,
    bot_name: str
) -> InputRichMessage:
    next_btn = NavigationCD(
        action=NavigationAction.CONNECT,
    ).pack()
    help_btn = StartCD(
        action=StartAction.HELP,
    ).pack()
    profile_btn = StartCD(
        action=StartAction.PROFILE,
    ).pack()
    about_btn = StartCD(
        action=StartAction.ABOUT,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            {i18n('start-title')}
        </td>
    </tr>
</table>

<hr>

<table>
    <tr>
        <td align="center">
            {i18n('start-description')}
        </td>
    </tr>
</table>

{i18n('start-next', bot_name=bot_name)}

<tg-button-row>
    <tg-button type="callback_data" style="success" data="{next_btn}">
        {i18n('btn-next')}
    </tg-button>
</tg-button-row>

<tg-button-row>
    <tg-button type="callback_data" data="{profile_btn}">
        {i18n('start-btn-profile')}
    </tg-button>

    <tg-button type="callback_data" data="{help_btn}">
            {i18n('start-btn-help')}
    </tg-button>

    <tg-button type="callback_data" data="{about_btn}">
        {i18n('start-btn-about')}
    </tg-button>
</tg-button-row>
'''
    return InputRichMessage(html=text)