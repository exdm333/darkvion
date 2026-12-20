from aiohttp import web
from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import undefer

from ..database.models import Notification
from ..database.session import async_session
from .messages import FORMATS, describe, download_file

PRIVATE = {'Cache-Control': 'private, no-store'}


def public_event(
    event: Notification, detail: bool = False, version_count: int = 0, message_type: str | None = None
) -> dict:
    item = {
        'id': event.id, 'kind': event.kind, 'sender': event.sender,
        'created_at': event.created_at.isoformat(),
        'message_type': event.versions[-1]['type'] if detail and event.versions else message_type,
    }
    if event.kind == 'edited':
        item['edit_count'] = (len(event.versions) if detail else version_count) - 1
        item['updated_at'] = event.updated_at.isoformat()
    if detail:
        versions = []
        for version in event.versions:
            kind, data = version['type'], version['data']
            info = describe(kind, data)
            if event.kind == 'saved':
                info['mime'] = FORMATS[kind]
            versions.append({
                'type': kind, 'text': version['text'] or data.get('caption'),
                'sent_at': data.get('sent_at'), 'edited_at': version.get('edited_at'), 'info': info,
            })
        item['versions'] = versions
    return item


def setup_notifications(app, telegram_user_id, profile_user, avatar_response):
    async def author_avatar(request: web.Request) -> web.Response:
        uid = telegram_user_id(request.headers.get('X-Telegram-Init-Data', ''))
        event_id = int(request.match_info['event'])
        if event_id > 2147483647:
            raise web.HTTPNotFound()
        async with async_session() as session:
            await profile_user(session, uid)
            sender = await session.scalar(select(Notification.sender).where(
                Notification.telegram_id == uid, Notification.id == event_id
            ))
        if sender is None:
            raise web.HTTPNotFound()
        author_id = sender.get('telegram_id')
        if type(author_id) is not int or not 0 < author_id < 2**63:
            return web.Response(status=204, headers=PRIVATE)
        return await avatar_response(request, author_id)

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
                    timestamp = select(Notification.updated_at).where(
                        Notification.telegram_id == uid, Notification.id == int(before)
                    ).correlate(None).scalar_subquery()
                    stmt = stmt.where(tuple_(Notification.updated_at, Notification.id) <
                                      tuple_(timestamp, int(before)))
                # Only project the latest type, keeping the full JSON history deferred.
                stmt = stmt.add_columns(
                    func.jsonb_array_length(Notification.versions),
                    func.jsonb_extract_path_text(Notification.versions, '-1', 'type'),
                ).order_by(
                    Notification.updated_at.desc(), Notification.id.desc()
                ).limit(21)
                rows = (await session.execute(stmt)).all()
                items = [public_event(row, version_count=count, message_type=kind)
                         for row, count, kind in rows[:20]]
                return web.json_response({'items': items, 'more': len(rows) > 20}, headers=PRIVATE)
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
    app.router.add_get(detail + '/avatar', author_avatar)
    app.router.add_get(detail + '/file/{part:[0-9]{1,10}}', notifications)
