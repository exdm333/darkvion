import hmac
import json
import time
import unittest
from unittest.mock import patch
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

        async with TestClient(TestServer(create_app())) as client:
            owner = {"X-Telegram-Init-Data": signed()}
            other = {"X-Telegram-Init-Data": signed(uid=43)}
            self.assertEqual((await client.get("/api/stats")).status, 401)
            self.assertEqual((await client.get("/api/stats", headers=other)).status, 403)
            self.assertEqual((await client.get("/api/stats?days=0", headers=owner)).status, 400)
            self.assertEqual((await client.get("/api/users/43/avatar")).status, 401)
            self.assertEqual((await client.get("/api/users/43/avatar", headers=other)).status, 403)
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
            return repo._extract_message_data(32, "A", None, None, message)["message_data"]

        photo = dict(file_id="file", file_unique_id="unique", width=100, height=100)
        self.assertEqual(extract(photo=[photo], caption="x"*900)["caption"], "x"*900)
        self.assertEqual(extract(new_chat_title="Title")["details"], "Title")

        entity = dict(type="bold", offset=2, length=3)
        data = extract(text="🌙тест", entities=[entity])
        self.assertEqual(data["formatting"], [entity])
        self.assertEqual(data["sent_at"], "1970-01-01T03:25:45+00:00")
        self.assertEqual(extract(photo=[photo], caption="🌙тест", caption_entities=[entity])["formatting"], [entity])
