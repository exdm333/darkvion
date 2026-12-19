from datetime import datetime, timezone

from aiogram_i18n import I18nContext


def format_datetime(
    value: datetime,
    i18n: I18nContext,
    *,
    show_date: bool = True,
    show_time: bool = True,
    show_relative: bool = True
) -> str:
    if not any((show_date, show_time, show_relative)):
        return ''

    if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
    
    now = datetime.now(timezone.utc)
    delta = now - value
    parts = []

    if show_date:
        parts.append(value.strftime('%d.%m.%Y'))
    if show_time:
        parts.append(value.strftime('%H:%M:%S'))
    result = ' '.join(parts)
    if show_relative:
        seconds = max(0, int(delta.total_seconds()))

        if seconds >= 86400:
            relative = i18n(
                'datetime-days',
                value=seconds // 86400
            )
        elif seconds >= 3600:
            relative = i18n(
                'datetime-hours',
                value=seconds // 3600
            )
        elif seconds >= 60:
            relative = i18n(
                'datetime-minutes',
                value=seconds // 60
            )
        elif seconds > 0:
            relative = i18n(
                'datetime-seconds',
                value=seconds
            )
        else:
            relative = i18n('datetime-just-now')
        result = f'{result} ({relative})'.strip()
    return result