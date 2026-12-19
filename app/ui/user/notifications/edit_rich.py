from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    StartAction, StartCD
)

from html import escape


def cmd_edit_rich(
    i18n: I18nContext,
    telegram_id: str,
    full_name: str,
    username: str,
    old_text: str,
    new_text: str,
    date: str
) -> InputRichMessage:
    back_btn = NavigationCD(
        action=NavigationAction.CONNECT,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            {escape(i18n('message-edit-title'))}
        </td>
    </tr>
</table>

<hr>

<table>
    <tr>
        <td align="center">
            {escape(i18n('message-edit-author-title'))}
        </td>
    </tr>
</table>

<table>
    <tr>
        <td align="left">
            {escape(i18n('message-edit-id-text'))}
        </td>
        <td align="right">
            <tg-button type="copy_text" text="{telegram_id}">
                {telegram_id}
            </tg-button>
        </td>
    </tr>

    <tr>
        <td align="left">
            {escape(i18n('message-edit-fullname-text'))}
        </td>
        <td align="right">
            <tg-button type="copy_text" text="{full_name}">
                {escape(full_name)}
            </tg-button>
        </td>
    </tr>

    <tr>
        <td align="left">
            {escape(i18n('message-edit-username-text'))}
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
</table>

<table bordered compact>
    <tr>
        <th align="center">{escape(i18n('message-edit-old-text'))}</th>
        <th align="center">{escape(i18n('message-edit-new-text'))}</th>
    </tr>
    <tr>
        <td align="center" valign="top">{escape(old_text)}</td>
        <td align="center" valign="top">{escape(new_text)}</td>
    </tr>
</table>

<table>
    <tr>
        <td align="center">
            <i>{date}</i>
        </td>
    </tr>
</table>
'''
    return InputRichMessage(html=text)