from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ...callbacks import (
    NavigationAction, NavigationCD
)

from html import escape


def cmd_connect_rich(
    i18n: I18nContext,
    bot_name: str,
    bot_username: str
) -> InputRichMessage:
    bot_username = escape('@' + bot_username)
    connect_link = 'tg://settings/edit'
    back_btn = NavigationCD(
        action=NavigationAction.START,
    ).pack()
    next_btn = NavigationCD(
            action=NavigationAction.PREMIUM,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            {i18n('connect-title')}
        </td>
    </tr>
</table>

<hr>

<table bordered striped compact>
    <tr>
        <th>{i18n('connect-table-head-step')}</th>
        <th>{i18n('connect-table-head-action')}</th>
    </tr>
    <tr>
        <td align="center" vAlign="center">
            <b>01</b>
        </td>
        <td>
            {i18n('connect-table-step-one', bot_username=bot_username)}
        </td>
    </tr>
    <tr>
        <td align="center" vAlign="center">
            <b>02</b>
        </td>
        <td>
            {i18n('connect-table-step-two')}
        </td>
    </tr>
    <tr>
        <td align="center" vAlign="center">
            <b>03</b>
        </td>
        <td>
            {i18n('connect-table-step-three')}
        </td>
    </tr>
</table>

{i18n('connect-next')}

<tg-button-row>
    <tg-button type="copy_text" text="{bot_username}">
        {i18n("connect-btn-copy-username", bot_username=bot_username)}
    </tg-button>
</tg-button-row>

<tg-button-row>
    <tg-button type="url" url="{connect_link}">
        {i18n('connect-btn-to-settings')}
    </tg-button>
</tg-button-row>

<tg-button-row>
    <tg-button type="callback_data" style="primary" data="{back_btn}">
        {i18n("btn-back")}
    </tg-button>

    <tg-button type="callback_data" style="success" data="{next_btn}">
        {i18n("btn-next")}
    </tg-button>
</tg-button-row>
'''
    return InputRichMessage(html=text)