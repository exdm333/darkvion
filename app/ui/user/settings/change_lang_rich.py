from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    SettingsAction, SettingsCD
)

from html import escape


def cmd_change_lang_rich(
    i18n: I18nContext,
    lang: str,
) -> InputRichMessage:
    lang_ru_btn = SettingsCD(
        action=SettingsAction.LANGUAGE, language='ru'
    ).pack()
    lang_en_btn = SettingsCD(
        action=SettingsAction.LANGUAGE, language='en'
    ).pack()
    back_btn = NavigationCD(
        action=NavigationAction.SETTINGS,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            <b>ЯЗЫК ИНТЕРФЕЙСА</b>
        </td>
    </tr>
</table>

<hr>

<tg-button-row>
    <tg-button type="callback_data" style="{'success' if lang == 'ru' else ''}" data="{escape(lang_ru_btn)}">
        <b>Русский</b>
    </tg-button>

    <tg-button type="callback_data" style="{'success' if lang == 'en' else ''}" data="{escape(lang_en_btn)}">
        <b>English</b>
    </tg-button>
</tg-button-row>

<tg-button-row>
    <tg-button type="callback_data" style="primary" data="{escape(back_btn)}">
        {escape(i18n('btn-back'))}
    </tg-button>
<tg-button-row>
'''
    return InputRichMessage(html=text)