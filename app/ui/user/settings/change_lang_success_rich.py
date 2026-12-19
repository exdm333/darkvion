from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from ....callbacks import (
    NavigationAction, NavigationCD,
    SettingsAction, SettingsCD
)

from html import escape


def cmd_change_lang_success_rich(
    i18n: I18nContext,
) -> InputRichMessage:
    back_btn = NavigationCD(
        action=NavigationAction.CHANGE_LANGUAGE,
    ).pack()
    text = f'''
<table>
    <tr>
        <td align="center">
            <b>{escape(i18n('settings-language-success'))}</b>
        </td>
    </tr>
</table>

<tg-button-row>
    <tg-button type="callback_data" style="primary" data="{escape(back_btn)}">
        {escape(i18n('btn-back'))}
    </tg-button>
<tg-button-row>
'''
    return InputRichMessage(html=text)