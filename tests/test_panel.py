import hmac
import json
import time
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import urlencode

from aiohttp import web
from pydantic import Secret

from app.panel.__main__ import authorize


def signed(uid=42, age=0):
    fields = {
        "auth_date": str(int(time.time()) - age),
        "user": json.dumps({"id": uid, "first_name": "Test"}),
    }
    key = hmac.digest(b"WebAppData", b"test-token", "sha256")
    body = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    fields["hash"] = hmac.digest(key, body.encode(), "sha256").hex()
    return urlencode(fields)


@patch("app.panel.__main__.settings", OWNER_ID=42, BOT_TOKEN=Secret("test-token"))
class PanelAccess(unittest.TestCase):
    def test_owner(self, settings):
        authorize(signed())

    def test_non_owner(self, settings):
        with self.assertRaises(web.HTTPForbidden):
            authorize(signed(uid=43))

    def test_invalid(self, settings):
        for raw in ("", signed() + "a", signed(age=1900), signed(age=-120)):
            with self.subTest(raw=raw), self.assertRaises(web.HTTPUnauthorized):
                authorize(raw)


@patch("app.panel.__main__.settings", OWNER_ID=42, BOT_TOKEN=Secret("test-token"))
class PanelRoutes(unittest.IsolatedAsyncioTestCase):
    async def test_access_and_validation(self, settings):
        from aiohttp.test_utils import TestClient, TestServer
        from app.panel.__main__ import create_app

        async with TestClient(TestServer(create_app(support_worker=False))) as client:
            owner = {"X-Telegram-Init-Data": signed()}
            other = {"X-Telegram-Init-Data": signed(uid=43)}
            self.assertEqual((await client.get("/api/stats")).status, 401)
            self.assertEqual((await client.get("/api/stats", headers=other)).status, 403)
            self.assertEqual((await client.get("/api/stats?days=0", headers=owner)).status, 400)
            self.assertEqual((await client.get("/api/users/43/avatar")).status, 401)
            self.assertEqual((await client.get("/api/users/43/avatar", headers=other)).status, 403)
            self.assertEqual((await client.get("/api/stats?date=2026-02-31", headers=owner)).status, 400)
            self.assertEqual((await client.get("/api/settings")).status, 401)
            self.assertEqual((await client.patch("/api/settings", headers=other)).status, 403)
            for payload in [{}, {"maintenance_mode": 1}, {"maintenance_mode": False, "extra": 0}]:
                response = await client.patch("/api/settings", json=payload, headers=owner)
                self.assertEqual(response.status, 400)
            file_path = "/api/users/43/chats/44/1/file"
            self.assertEqual((await client.get(file_path)).status, 401)
            self.assertEqual((await client.get(file_path, headers=other)).status, 403)
            for path in ("/api/users/43/chats", "/api/users/43/chats/44"):
                self.assertEqual((await client.get(path)).status, 401)
                self.assertEqual((await client.get(path, headers=other)).status, 403)
                self.assertEqual((await client.get(path+"?before=-1", headers=owner)).status, 400)
            for uid, headers, payload, expected in [
                (43, owner, {"username": "bad name"}, 400),
                (43, owner, {"first_name": "a" * 129}, 400),
                (43, owner, {"last_name": 123}, 400),
                (42, owner, {"is_blocked": True}, 403),
                (43, other, {"role": "admin"}, 403),
                (43, owner, {"role": "owner"}, 400),
                (43, owner, {"telegram_id": 45}, 400),
                (43, owner, {"notify_on_edit": 1}, 400),
            ]:
                response = await client.patch(f"/api/users/{uid}", json=payload, headers=headers)
                self.assertEqual(response.status, expected)


class AvatarTests(unittest.IsolatedAsyncioTestCase):
    async def test_simultaneous_requests_share_one_download(self):
        import asyncio
        from app.panel.__main__ import AvatarCache

        cache = AvatarCache()

        async def download(uid):
            await asyncio.sleep(0)
            return b"photo"

        with patch.object(cache, "download", side_effect=download) as fetch:
            self.assertEqual(await asyncio.gather(*(cache.get(7) for _ in range(6))), [b"photo"] * 6)
            fetch.assert_awaited_once_with(7)

    async def test_thumbnail_and_fallback_are_cached(self):
        from io import BytesIO
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from app.panel.__main__ import AvatarCache

        cache = AvatarCache()
        with patch("app.panel.__main__.Bot") as factory:
            bot = factory.return_value.__aenter__.return_value
            photos = [[SimpleNamespace(width=w, file_size=20, file_id=str(w)) for w in (640, 160)]]
            bot.get_user_profile_photos = AsyncMock(side_effect=[
                SimpleNamespace(photos=photos), SimpleNamespace(photos=[]), TimeoutError()
            ])
            bot.download = AsyncMock(return_value=BytesIO(b"thumbnail"))
            for _ in range(2):
                self.assertEqual(await cache.get(1), b"thumbnail")
                self.assertIsNone(await cache.get(2))
                self.assertIsNone(await cache.get(3))
            self.assertEqual(bot.get_user_profile_photos.await_count, 3)
            bot.download.assert_awaited_once_with("160")


class SavedMessages(unittest.TestCase):
    def test_all_aiogram_types_have_titles(self):
        from aiogram.enums import ContentType
        from app.panel.messages import LABELS
        self.assertFalse(set(ContentType) - LABELS.keys())

    def test_photo_metadata_and_protection(self):
        from app.panel.messages import describe, file_info
        data = {"file_ids": ["small", "large"], "raw_data": "incomplete", "caption": "Test"}
        self.assertEqual(file_info("photo", data, True), ("small", "image/jpeg"))
        self.assertEqual(file_info("photo", data), ("large", "image/jpeg"))
        self.assertEqual(describe("photo", data), {"mime": "image/jpeg", "preview": True})
        data["protected"] = True
        self.assertEqual(file_info("photo", data), (None, None))
        self.assertNotIn("mime", describe("photo", data))

    def test_legacy_record_only_displays_safe_fields(self):
        from app.panel.messages import describe
        raw = json.dumps({"invoice": {"title": "Order", "payload": "private"}})
        self.assertEqual(describe("invoice", {"raw_data": raw}), {"details": "Order"})

    def test_saved_caption_and_service_message(self):
        from aiogram.types import Message
        from app.database.repositories.message_repository import MessageRepository
        repo = MessageRepository(None)

        def extract(**fields):
            message = Message.model_validate(dict(
                message_id=1, date=12345, chat={"id": 88, "type": "private"},
                from_user={"id": 32, "is_bot": False, "first_name": "A"}, **fields
            ))
            return repo.extract_message_data(32, "A", None, None, message)["message_data"]

        photo = dict(file_id="file", file_unique_id="unique", width=100, height=100)
        self.assertEqual(extract(photo=[photo], caption="x"*900)["caption"], "x"*900)
        self.assertEqual(extract(new_chat_title="Title")["details"], "Title")

        entity = dict(type="bold", offset=2, length=3)
        data = extract(text="🌙тест", entities=[entity])
        self.assertEqual(data["formatting"], [entity])
        self.assertEqual(data["sent_at"], "1970-01-01T03:25:45+00:00")
        self.assertEqual(extract(photo=[photo], caption="🌙тест", caption_entities=[entity])["formatting"], [entity])


class StatsWindowTests(unittest.TestCase):
    def test_calendar_and_rolling_windows(self):
        from datetime import datetime, timezone, timedelta
        from app.panel.__main__ import stats_window

        now = datetime(2026, 3, 5, 11, 30, tzinfo=timezone.utc)
        self.assertEqual(stats_window("7", "2024-02-29", now),
                         (datetime(2024, 2, 29, tzinfo=timezone.utc), 24, 60))
        self.assertEqual(stats_window("3h", None, now), (now - timedelta(hours=3), 12, 15))
        self.assertEqual(stats_window("7", None, now),
                         (datetime(2026, 2, 27, tzinfo=timezone.utc), 7, 0))
        with self.assertRaises(web.HTTPBadRequest):
            stats_window("7", "2026-03-06", now)


class MaintenanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_owner_bypass_and_private_notice(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, MagicMock
        from app.middlewares.di import DIMiddleware, settings

        pool = MagicMock()
        session = pool.return_value.__aenter__.return_value
        session.execute = AsyncMock(return_value=MagicMock())
        session.execute.return_value.one.return_value = (None, True)
        handler = AsyncMock()
        message = SimpleNamespace(chat=SimpleNamespace(type="private"), answer=AsyncMock())
        event = SimpleNamespace(message=message, callback_query=None, business_message=None,
                                edited_business_message=None, deleted_business_messages=None)
        middleware = DIMiddleware(pool)
        user = {"event_from_user": SimpleNamespace(id=settings.OWNER_ID + 1)}
        await middleware(handler, event, user)
        message.answer.assert_awaited_once()
        handler.assert_not_awaited()
        event.callback_query = SimpleNamespace(answer=AsyncMock())
        await middleware(handler, event, user)
        event.callback_query.answer.assert_awaited_once()
        handler.assert_not_awaited()
        await middleware(handler, event, {"event_from_user": SimpleNamespace(id=settings.OWNER_ID)})
        handler.assert_awaited_once()


@patch("app.panel.__main__.settings", OWNER_ID=42, BOT_TOKEN=Secret("test-token"))
class UserAppTests(unittest.IsolatedAsyncioTestCase):
    async def test_launch_and_access(self, settings):
        from aiohttp.test_utils import TestClient, TestServer
        from app.panel.__main__ import create_app

        async with TestClient(TestServer(create_app(support_worker=False))) as client:
            for path, script in (("/app", "app.js"), ("/app/", "app.js"), ("/admin", "panel.js"), ("/", "panel.js")):
                page = await (await client.get(path)).text()
                self.assertIn("/static/" + script, page)
                if path.startswith("/app"):
                    self.assertIn("user-scalable=no", page)
                    self.assertNotIn("/static/icons.svg#", page)
                    for name in ("message-circle", "bell-ring", "pencil", "send", "link-2", "pin", "crown"):
                        self.assertIn(f'<symbol id="{name}"', page)
            for token in ("", signed(43, 1900), signed(43) + "x"):
                headers = {"X-Telegram-Init-Data": token}
                self.assertEqual((await client.get("/api/me", headers=headers)).status, 401)
                self.assertEqual((await client.get("/api/me/avatar", headers=headers)).status, 401)
                self.assertEqual((await client.patch("/api/me", headers=headers)).status, 401)
            headers = {"X-Telegram-Init-Data": signed(43)}
            for payload in ({"role": "admin"}, {"telegram_id": 42}, {"is_blocked": False},
                            {"command_prefix": ".."}, {"command_prefix": " "},
                            {"command_prefix": "Я"}, {"command_prefix": "1"}, {"language_code": "other"}, {"notify_on_edit": 1}, {}):
                self.assertEqual((await client.patch("/api/me", headers=headers, json=payload)).status, 400)

    async def test_registration_required_for_signed_visitor(self, settings):
        from unittest.mock import AsyncMock
        from aiohttp.test_utils import TestClient, TestServer
        from app.panel.__main__ import BotIdentity, create_app

        with patch("app.panel.__main__.async_session") as sessions, \
                patch.object(BotIdentity, "get", AsyncMock(return_value="example_bot")):
            session = sessions.begin.return_value.__aenter__.return_value
            session.execute = AsyncMock(return_value=MagicMock())
            session.execute.return_value.one_or_none.return_value = None
            async with TestClient(TestServer(create_app(support_worker=False))) as client:
                headers = {"X-Telegram-Init-Data": signed(43)}
                response = await client.get("/api/me?telegram_id=42&bot_username=fake", headers=headers)
                self.assertEqual(response.status, 404)
                self.assertEqual(await response.json(), {
                    "registration_required": True, "bot_username": "example_bot",
                })
                self.assertIn("no-store", response.headers["Cache-Control"])
                self.assertIn(43, session.execute.await_args.args[0].compile().params.values())
                session.add.assert_not_called()

    async def test_own_preferences(self, settings):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from aiohttp.test_utils import TestClient, TestServer
        from app.panel.__main__ import BotIdentity, create_app

        user = SimpleNamespace(telegram_id=43, first_name="A", last_name=None, username=None, command_prefix=None,
                               language_code="ru", created_at=datetime.now(timezone.utc), role="user",
                               last_activity=datetime.now(timezone.utc),
                               is_blocked=False, notify_on_delete=True, notify_on_edit=True)
        headers = {"X-Telegram-Init-Data": signed(43)}
        with patch("app.panel.__main__.async_session") as sessions, \
                patch.object(BotIdentity, "get", AsyncMock(return_value="test_bot")):
            session = sessions.begin.return_value.__aenter__.return_value
            session.execute = AsyncMock(return_value=MagicMock())
            session.execute.return_value.one_or_none.side_effect = [(user, False), (user, False),
                                                                   (user, True), (user, True)]
            async with TestClient(TestServer(create_app(support_worker=False))) as client:
                with patch("app.panel.visits.redis.set", new_callable=AsyncMock) as save:
                    data = await (await client.get("/api/me?telegram_id=42", headers=headers)).json()
                    self.assertEqual(save.await_args.args[0], "webapp:visit:43")
                    self.assertEqual(save.await_args.kwargs["ex"], 30 * 86400)
                self.assertEqual(data["telegram_id"], 43)
                self.assertNotIn("message_count", data)
                self.assertNotIn("role", data)
                self.assertEqual(data["bot_username"], "test_bot")
                changes = {"notify_on_edit": False, "language_code": "en", "command_prefix": "#"}
                response = await client.patch("/api/me", headers=headers, json=changes)
                self.assertEqual(response.status, 200)
                self.assertNotIn("message_count", await response.json())
                self.assertEqual(user.command_prefix, "#")
                self.assertFalse(user.notify_on_edit)
                self.assertTrue(user.notify_on_delete)
                self.assertEqual(user.language_code, "en")
                self.assertEqual((await client.get("/api/me", headers=headers)).status, 503)
                user.is_blocked = True
                self.assertEqual((await client.get("/api/me", headers=headers)).status, 403)

    async def test_avatar_is_bound_to_signed_account(self, settings):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        from aiohttp.test_utils import TestClient, TestServer
        from app.panel.__main__ import AvatarCache, create_app

        user = SimpleNamespace(is_blocked=False)
        headers = {"X-Telegram-Init-Data": signed(43)}
        with patch("app.panel.__main__.async_session") as sessions, \
                patch.object(AvatarCache, "get", AsyncMock(side_effect=[b"photo", None])) as download:
            session = sessions.return_value.__aenter__.return_value
            session.execute = AsyncMock(return_value=MagicMock())
            session.execute.return_value.one_or_none.side_effect = [(user, False), (user, False),
                                                                   (user, True), (user, True)]
            async with TestClient(TestServer(create_app(support_worker=False))) as client:
                response = await client.get("/api/me/avatar?uid=42", headers=headers)
                self.assertEqual(await response.read(), b"photo")
                download.assert_awaited_once_with(43)
                self.assertEqual((await client.get("/api/me/avatar", headers=headers)).status, 204)
                self.assertEqual((await client.get("/api/me/avatar", headers=headers)).status, 503)
                user.is_blocked = True
                self.assertEqual((await client.get("/api/me/avatar", headers=headers)).status, 403)
                self.assertEqual(download.await_count, 2)

    async def test_private_command_filters(self, settings):
        from aiogram.types import Message
        from app.handlers.user.start import start_router
        from app.handlers.unknown_event import unknown_event_router

        base = Message.model_validate(dict(message_id=7, date=12345, chat=dict(id=43, type="private")))
        start = start_router.message.handlers[0]
        fallback = unknown_event_router.message.handlers[0]
        for name in ("app", "prefix", "language", "id", "notifications", "paysupport",
                     "premium", "pin", "connect", "settings", "profile", "start", "help"):
            with self.subTest(name=name):
                event = base.model_copy(update={"text": "/" + name})
                self.assertEqual((await start.check(event, bot=None))[0], name in ("start", "help"))
                self.assertFalse((await fallback.check(event))[0])

    async def test_private_launch_buttons(self, settings):
        from unittest.mock import AsyncMock, MagicMock
        from aiogram.types import Message
        from app.handlers.user.start import cmd_start

        event = MagicMock(spec=Message)
        event.chat = MagicMock(type="private")
        event.from_user = MagicMock(id=43)
        event.bot.me = AsyncMock()
        event.bot.me.return_value.full_name = "Darkvion"
        event.answer_rich = AsyncMock()
        event.answer = AsyncMock()
        repo = AsyncMock()
        with patch("app.core.settings.ADMIN_WEBAPP_URL", "https://example.org/admin"):
            event.text = "/start"
            await cmd_start(event, str, repo)
            self.assertEqual(event.answer.await_args.args, ("start-welcome",))
            rows = event.answer.await_args.kwargs["reply_markup"].inline_keyboard
            self.assertEqual([[btn.web_app.url.removeprefix("https://example.org/app") for btn in row]
                              for row in rows], [[""], ["?view=profile", "?view=commands", "?view=support"]])
            for command in ("/start commands", "/help"):
                event.text = command
                await cmd_start(event, str, repo)
                markup = event.answer.await_args.kwargs["reply_markup"]
                self.assertEqual(markup.inline_keyboard[0][0].web_app.url, "https://example.org/app?view=commands")
            event.answer_rich.assert_not_awaited()


class WebAppVisits(unittest.IsolatedAsyncioTestCase):
    def test_proxy_and_device(self):
        from aiohttp.test_utils import make_mocked_request
        from app.panel.visits import public_ip, device_info

        request = make_mocked_request("GET", "/", headers={
            "X-Forwarded-For": "1.1.1.1, 8.8.8.8"
        }).clone(remote="172.18.0.1")
        with patch("app.panel.visits.settings") as config:
            config.WEBAPP_TRUST_PROXY = False
            self.assertIsNone(public_ip(request))
            config.WEBAPP_TRUST_PROXY = True
            self.assertEqual(public_ip(request), "8.8.8.8")
            self.assertIsNone(public_ip(request.clone(headers={"X-Forwarded-For": "invalid"})))
        self.assertEqual(device_info("Mozilla (iPhone; CPU iPhone OS 18_2 like Mac OS X)"), "iPhone · iOS 18.2")
        self.assertEqual(device_info("Mozilla (Linux; Android 15; Pixel)"), "Android 15")

    @patch("app.panel.__main__.settings", OWNER_ID=42, BOT_TOKEN=Secret("test-token"))
    async def test_owner_only(self, settings):
        from unittest.mock import AsyncMock
        from aiohttp.test_utils import TestClient, TestServer
        from app.panel.__main__ import create_app

        async with TestClient(TestServer(create_app(support_worker=False))) as client:
            path = "/api/users/43/visit"
            with patch("app.panel.visits.redis.get", new_callable=AsyncMock) as read:
                read.return_value = '{"ip":null,"device":"Linux"}'
                self.assertEqual((await client.get(path)).status, 401)
                self.assertEqual((await client.get(path, headers={"X-Telegram-Init-Data": signed(43)})).status, 403)
                read.assert_not_awaited()
                response = await client.get(path, headers={"X-Telegram-Init-Data": signed()})
                self.assertEqual((await response.json())["device"], "Linux")
                self.assertIn("no-store", response.headers["Cache-Control"])
                read.assert_awaited_once_with("webapp:visit:43")

    async def test_geo_cache(self):
        from unittest.mock import AsyncMock
        from app.panel.visits import geo_fields, location

        result = geo_fields({
            "city": "Москва", "region": "Москва", "country": "Россия",
            "latitude": 55.7558, "longitude": 37.6173,
            "connection": {"isp": "ISP", "org": "Company"}, "timezone": {"id": "Europe/Moscow"},
        })
        self.assertEqual(result["location"], "Москва, Россия")
        self.assertEqual(result["coordinates"], "55.76, 37.62")
        self.assertEqual(result["isp"], "ISP")
        self.assertEqual(geo_fields({"connection": None, "latitude": 91, "longitude": 1}), {})
        with patch("app.panel.visits.redis", new_callable=AsyncMock) as cache, \
                patch("app.panel.visits.fetch_geo", return_value=result) as lookup:
            cache.get.side_effect = [None, json.dumps(result)]
            cache.exists.return_value = False
            cache.set.return_value = True
            for ip in (None, "127.0.0.1", "::1", "10.0.0.1", "invalid"):
                self.assertEqual(await location(ip), {})
            cache.get.assert_not_awaited()
            self.assertEqual(await location("8.8.8.8"), result)
            cache.set.assert_awaited_with("webapp:geo:8.8.8.8", json.dumps(result), ex=86400)
            self.assertEqual(await location("8.8.8.8"), result)
            lookup.assert_awaited_once_with("8.8.8.8")

    async def test_geo_timeout_keeps_visit(self):
        from unittest.mock import AsyncMock
        from app.panel.visits import last_visit

        visit = {"ip": "8.8.8.8", "device": "Android"}
        with patch("app.panel.visits.redis", new_callable=AsyncMock) as cache, \
                patch("app.panel.visits.fetch_geo", side_effect=TimeoutError), \
                self.assertLogs("app.panel.visits", level="WARNING"):
            cache.get.side_effect = [json.dumps(visit), None]
            cache.exists.return_value = False
            cache.set.return_value = True
            response = await last_visit(43)
            self.assertEqual(json.loads(response.text), visit)

    def test_device_fields_are_optional_and_bounded(self):
        from aiohttp.test_utils import make_mocked_request
        from app.panel.visits import client_details

        request = make_mocked_request("GET", "/", headers={
            "X-WebApp-Screen": "393x852", "X-WebApp-Scale": "3", "X-WebApp-Api": "8.0",
            "X-WebApp-Locale": "ru-RU", "X-WebApp-Touch": "maybe", "X-WebApp-Theme": "bad",
            "X-WebApp-Premium": "true",
        })
        self.assertEqual(client_details(request), {
            "screen": "393x852", "scale": "3", "api": "8.0", "locale": "ru-RU"
        })

    @patch("app.panel.__main__.settings", OWNER_ID=42, BOT_TOKEN=Secret("test-token"))
    async def test_owner_summary(self, settings):
        from datetime import datetime, timedelta, timezone
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, MagicMock
        from aiohttp.test_utils import TestClient, TestServer
        from app.panel.__main__ import create_app

        now = datetime.now(timezone.utc)
        account, messages, events = MagicMock(), MagicMock(), MagicMock()
        account.one_or_none.return_value = SimpleNamespace(id=3, command_prefix="#", text_modes=["bold"])
        messages.one.return_value = SimpleNamespace(peers=2, sent=1, received=3, first_at=now, last_at=now)
        events.all.return_value = [("edited", 3)]
        payment = SimpleNamespace(starts_at=now, ends_at=now+timedelta(days=1), plan="Pro",
                                  amount=199, currency="XTR", charge="private")
        with patch("app.panel.__main__.async_session") as sessions:
            session = sessions.return_value.__aenter__.return_value
            connection = SimpleNamespace(bot_id=45, username="mirror", enabled=False,
                                         connected_at=now, disconnected_at=now+timedelta(seconds=30))
            session.execute = AsyncMock(side_effect=[account, [connection], messages, [("photo", 4)], events, [payment]])
            async with TestClient(TestServer(create_app(support_worker=False))) as client:
                path = "/api/users/43/summary"
                self.assertEqual((await client.get(path)).status, 401)
                self.assertEqual((await client.get(path, headers={"X-Telegram-Init-Data": signed(43)})).status, 403)
                session.execute.assert_not_awaited()
                response = await client.get(path, headers={"X-Telegram-Init-Data": signed()})
                data = await response.json()
                self.assertFalse(data["automation"][0]["enabled"])
                self.assertEqual(data["automation"][0]["disconnected_at"], connection.disconnected_at.isoformat())
                self.assertEqual(data["types"], [["Фото", 4]])
                self.assertEqual(data["events"], {"edited": 3})
                self.assertTrue(data["plans"][0]["active"])
                self.assertEqual(data["totals"], {"XTR": 199})
                self.assertNotIn("charge", data["plans"][0])
                self.assertIn("no-store", response.headers["Cache-Control"])
