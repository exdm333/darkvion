from aiohttp import web
from sqlalchemy import select
from sqlalchemy.orm import undefer

from ..database.models import Notification
from ..database.session import async_session
from .messages import FORMATS, describe, download_file

PRIVATE = {'Cache-Control': 'private, no-store'}


def public_event(event: Notification, detail: bool = False) -> dict:
    item = {
        'id': event.id, 'kind': event.kind, 'sender': event.sender,
        'created_at': event.created_at.isoformat(),
    }
    if detail:
        versions = []
        for version in event.versions:
            kind, data = version['type'], version['data']
            info = describe(kind, data)
            if event.kind == 'saved':
                info['mime'] = FORMATS[kind]
            versions.append({
                'type': kind, 'text': version['text'] or data.get('caption'),
                'sent_at': data.get('sent_at'), 'info': info,
            })
        item['versions'] = versions
    return item


def setup_notifications(app, telegram_user_id, profile_user):
    async def notifications(request: web.Request) -> web.Response:
        uid = telegram_user_id(request.headers.get('X-Telegram-Init-Data', ''))
        event_id = request.match_info.get('event')
        part = request.match_info.get('part')
        stmt = select(Notification).where(Notification.telegram_id == uid)
        async with async_session() as session:
            await profile_user(session, uid)
            if not event_id:
                before = request.query.get('before')
                if before is not None:
                    if not before.isdecimal() or len(before) > 10 or int(before) > 2147483647:
                        raise web.HTTPBadRequest()
                    stmt = stmt.where(Notification.id < int(before))
                rows = list(await session.scalars(stmt.order_by(Notification.id.desc()).limit(21)))
                return web.json_response({'items': [public_event(row) for row in rows[:20]],
                                          'more': len(rows) > 20}, headers=PRIVATE)
            if int(event_id) > 2147483647:
                raise web.HTTPNotFound()
            stmt = stmt.where(Notification.id == int(event_id)).options(undefer(Notification.versions))
            if part is not None:
                stmt = stmt.options(undefer(Notification.media))
            event = await session.scalar(stmt)
            if not event:
                raise web.HTTPNotFound()
            if part is None:
                return web.json_response(public_event(event, True), headers=PRIVATE)
            if int(part) >= len(event.versions):
                raise web.HTTPNotFound()
            version = event.versions[int(part)]
            if event.kind == 'saved':
                if not event.media:
                    raise web.HTTPNotFound()
                return web.Response(body=event.media, content_type=FORMATS[version['type']], headers={
                    **PRIVATE, 'Content-Disposition': 'attachment', 'X-Content-Type-Options': 'nosniff',
                    'Content-Security-Policy': "default-src 'none'",
                })
        return await download_file(version['type'], version['data'], False)

    root = '/api/me/notifications'
    detail = root + '/{event:[0-9]{1,10}}'
    app.router.add_get(root, notifications)
    app.router.add_get(detail, notifications)
    app.router.add_get(detail + '/file/{part:[01]}', notifications)
