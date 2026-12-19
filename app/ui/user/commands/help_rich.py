from aiogram.types import InputRichMessage

from aiogram_i18n import I18nContext

from html import escape
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ....commands.base import BaseCommand
    from ....commands.flag import Flag


def _flag_item(
    i18n: I18nContext,
    flag: 'Flag'
) -> str:
    return (
        f'<li><code>{escape(flag.short)}</code>, <code>{escape(flag.long)}</code> — '
        f'<i>{i18n(flag.description)}</i></li>'
    )


def cmd_help_rich(
    i18n: I18nContext,
    prefix: str,
    commands: list['BaseCommand'],
    global_flags: tuple['Flag', ...]
) -> InputRichMessage:
    command_items = []
    for command in commands:
        usage = escape(prefix + (command.usage or command.name))
        local_flags = ''.join(_flag_item(i18n, flag) for flag in command.flags)
        command_items.append(
            f'<li><code>{usage}</code> — <i>{escape(i18n(command.description))}</i>'
            f'{f"<ul>{local_flags}</ul>" if local_flags else ""}</li>'
        )
    global_items = ''.join(_flag_item(i18n, flag) for flag in global_flags)
    text = f'''
<table>
    <tr>
        <td align="center">
            <b>{i18n('cmd-help-title', count=str(len(commands)))}</b>
        </td>
    </tr>
</table>

<hr>

<ul>
    {''.join(command_items)}
</ul>

<details>
    <summary><b>{i18n('cmd-help-global-flags')}</b></summary>
    <ul>
        {global_items}
    </ul>
</details>
'''
    return InputRichMessage(html=text)