from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ...callbacks import (
    NavigationAction, NavigationCD,
    StartAction, StartCD
)

from html import escape


def cmd_access_rich(
    i18n: I18nContext,
    bot_name: str
) -> InputRichMessage:
    back_btn = NavigationCD(
        action=NavigationAction.CONNECT,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            <b>{escape(bot_name)} PREMIUM</b>
        </td>
    </tr>
</table>

<hr>

<table>
    <tr>
        <td align="center">
            <i>Бот, который поможет в самых неожиданных моментах.</i>
        </td>
    </tr>
</table>

<details>
    <summary><b>Что мы умеем?</b></summary>
    <ul>
        <li><i><b>Уведомляем Вас</b>, когда собеседник <b>удаляет</b> или <b>редактирует</b> сообщения.</i></li>
        <li><i>Сохраняем сгорающие фото, голосовые и видео.</i></li>
        <li><i>Найдем информацию о любом пользователе</i></li>
    </ul>
</details>

<b>Жми кнопку ниже чтобы узнать, как подключить {escape(bot_name)} ➜</b>

<tg-button-row>
    <tg-button type="callback_data" style="success" data="{escape(back_btn)}">
        {escape(i18n("btn-back"))}
    </tg-button>
</tg-button-row>
'''
    return InputRichMessage(html=text)