import unittest
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer

from app.database.models import SupportMessage, SupportReply, User
from app.panel import support_files
from app.panel.support import AUTH, MAX_ATTEMPTS, notify_one, setup_support


def ticket(**values):
    return SupportMessage(**dict(
        {"id": 17, "body": "Вопрос", "telegram_id": 200, "client_id": uuid4(),
         "notification_attempts": 0, "created_at": datetime.now(timezone.utc)}, **values,
    ))


def session_factory(session):
    @asynccontextmanager
    async def context():
        yield session
    return MagicMock(side_effect=context, begin=context)


class SupportRoutes(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session = MagicMock(scalar=AsyncMock(), scalars=AsyncMock(), flush=AsyncMock(), get=AsyncMock())
        self.session.scalars.return_value = MagicMock()
        self.session.execute = AsyncMock(return_value=MagicMock())
        db = patch("app.panel.support.async_session", session_factory(self.session))
        db.start()
        self.addCleanup(db.stop)
        self.profile = AsyncMock()

        def user_id(raw):
            if raw != "sender":
                raise web.HTTPUnauthorized()
            return 200

        def authorize(raw):
            if raw != "owner":
                raise web.HTTPForbidden()

        app = web.Application()
        setup_support(app, user_id, self.profile, authorize, worker=False)
        self.client = await TestClient(TestServer(app)).__aenter__()
        self.addAsyncCleanup(self.client.close)
        self.data = {"body": "  Вопрос  ", "client_id": str(uuid4())}

    async def test_submit_uses_authenticated_sender_and_persists(self):
        self.session.scalar.side_effect = [1, None, 0]
        self.session.add.side_effect = lambda row: setattr(row, "id", 17)
        self.session.flush.side_effect = lambda: setattr(
            self.session.add.call_args.args[0], "created_at", datetime.now(timezone.utc),
        )
        res = await self.client.post("/api/me/support", headers={AUTH: "sender"}, json=self.data)
        self.assertEqual(res.status, 201)
        self.assertEqual(res.headers["Cache-Control"], "private, no-store")
        self.profile.assert_awaited_once_with(self.session, 200)
        saved = self.session.add.call_args.args[0]
        self.assertEqual((saved.telegram_id, saved.body), (200, "Вопрос"))
        self.assertNotIn("notification", await res.json())

    def upload(self, *files):
        form = FormData()
        form.add_field("client_id", self.data["client_id"])
        for data in files:
            form.add_field("files", data, filename="../proof.exe", content_type="image/png")
        return form

    async def test_attachment_only_ticket_and_retry(self):
        self.session.scalar.side_effect = [1, None, 0, 0]
        self.session.add.side_effect = lambda row: setattr(row, "id", 17)
        self.session.flush.side_effect = lambda: setattr(
            self.session.add.call_args.args[0], "created_at", datetime.now(timezone.utc),
        )
        self.session.add_all.side_effect = lambda files: setattr(files[0], "id", 5)
        path = "/api/me/support"
        data = b"%PDF-1.4"
        response = await self.client.post(path, headers={AUTH: "sender"}, data=self.upload(data))
        self.assertEqual(response.status, 201)
        item = await response.json()
        self.assertEqual(item["body"], "")
        self.assertEqual(item["files"], [{"id": 5, "mime": "application/pdf", "size": len(data), "name": "proof.pdf"}])
        saved, = self.session.add_all.call_args.args[0]
        self.assertEqual((saved.ticket_id, saved.reply_id, saved.sender_id, saved.data), (17, None, 200, data))
        self.session.scalars.return_value.all.return_value = [saved]
        for payload, expected in [(data, 200), (data+b"changed", 409)]:
            self.session.scalar.side_effect = [1, ticket(body="")]
            retry = await self.client.post(path, headers={AUTH: "sender"}, data=self.upload(payload))
            self.assertEqual(retry.status, expected)
        self.session.add_all.assert_called_once()

    async def test_both_participants_can_reply_with_media(self):
        def assign():
            row = self.session.add.call_args.args[0]
            row.id = 19
            row.created_at = datetime.now(timezone.utc)

        self.session.flush.side_effect = assign
        for role, actor in [("admin", "owner"), ("me", "sender")]:
            admin = role == "admin"
            self.session.scalar.side_effect = [ticket(), None] if admin else [1, ticket(), None, 0, 0]
            form = self.upload(b"OggS", b"GIF89a")
            form.add_field("body", "Подпись")
            res = await self.client.post(f"/api/{role}/support/17", headers={AUTH: actor}, data=form)
            self.assertEqual(res.status, 201)
            item = await res.json()
            self.assertEqual((item["from_admin"], item["body"]), (admin, "Подпись"))
            self.assertEqual([f["mime"] for f in item["files"]], ["audio/ogg", "image/gif"])
            for file in self.session.add_all.call_args.args[0]:
                self.assertEqual((file.ticket_id, file.reply_id, file.sender_id), (17, 19, None if admin else 200))

    async def test_invalid_uploads_and_daily_quota(self):
        path = "/api/me/support"
        pdf = b"%PDF-1.4"
        for files, expected in [([b""], 415), ([b"<svg/>"], 415), ([pdf]*6, 413)]:
            res = await self.client.post(path, headers={AUTH: "sender"}, data=self.upload(*files))
            self.assertEqual(res.status, expected)
        with patch.object(support_files, "MAX_BYTES", len(pdf)):
            res = await self.client.post(path, headers={AUTH: "sender"}, data=self.upload(pdf, pdf))
            self.assertEqual(res.status, 413)
        self.session.scalar.side_effect = [1, None, 0, support_files.DAILY_BYTES]
        self.session.add.side_effect = lambda row: setattr(row, "created_at", datetime.now(timezone.utc))
        res = await self.client.post(path, headers={AUTH: "sender"}, data=self.upload(pdf))
        self.assertEqual(res.status, 429)
        self.assertEqual(await res.text(), "storage_limit")
        self.session.add_all.assert_not_called()

    async def test_private_attachment_download(self):
        user = "/api/me/support/17/files/5"
        admin = "/api/admin/support/17/files/5"
        self.assertEqual((await self.client.get(user)).status, 401)
        self.assertEqual((await self.client.get(admin, headers={AUTH: "sender"})).status, 403)
        self.session.scalar.return_value = None
        self.assertEqual((await self.client.get(user, headers={AUTH: "sender"})).status, 404)
        params = self.session.scalar.call_args.args[0].compile().params
        self.assertEqual(set(params.values()), {17, 5, 200})
        self.session.scalar.return_value = support_files.attachment("proof.pdf", b"%PDF-1.4")
        for path, actor in [(admin, "owner"), (user, "sender")]:
            res = await self.client.get(path, headers={AUTH: actor})
            self.assertEqual(await res.read(), b"%PDF-1.4")
            self.assertEqual(res.headers["Cache-Control"], "private, no-store")
            self.assertEqual(res.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(res.content_disposition.filename, "proof.pdf")

    async def test_repeated_request_does_not_insert_again(self):
        self.session.scalar.side_effect = [1, ticket()]
        res = await self.client.post("/api/me/support", headers={AUTH: "sender"}, json=self.data)
        self.assertEqual(res.status, 200)
        self.session.add.assert_not_called()

    async def test_rejected_inputs_do_not_insert(self):
        self.assertEqual((await self.client.post("/api/me/support", json=self.data)).status, 401)
        for payload in [
            {**self.data, "telegram_id": 500}, {**self.data, "body": " "},
            {**self.data, "body": "x" * 2001}, {**self.data, "client_id": "bad"},
        ]:
            res = await self.client.post("/api/me/support", headers={AUTH: "sender"}, json=payload)
            self.assertEqual(res.status, 400)
        self.session.add.assert_not_called()

    async def test_rate_limit(self):
        self.session.scalar.side_effect = [1, None, 5]
        res = await self.client.post("/api/me/support", headers={AUTH: "sender"}, json=self.data)
        self.assertEqual(res.status, 429)
        self.session.add.assert_not_called()

    async def test_history_is_scoped_and_admin_requires_owner(self):
        self.session.execute.return_value.all.return_value = [(ticket(), None, None)]
        self.assertEqual((await self.client.get("/api/admin/support", headers={AUTH: "sender"})).status, 403)
        self.assertEqual((await self.client.patch("/api/admin/support/17", headers={AUTH: "sender"},
                                                 json={"status": "closed"})).status, 403)
        own = await self.client.get("/api/me/support?before=100", headers={AUTH: "sender"})
        self.assertNotIn("telegram_id", (await own.json())["items"][0])
        compiled = self.session.execute.call_args.args[0].compile()
        self.assertEqual(compiled.params["telegram_id_1"], 200)
        self.assertIn(100, compiled.params.values())
        admin = await self.client.get("/api/admin/support?status=open", headers={AUTH: "owner"})
        self.assertEqual((await admin.json())["items"][0]["telegram_id"], "200")
        self.assertIn("closed_at IS NULL", str(self.session.execute.call_args.args[0]))

    async def test_closed_chat_is_read_only_on_both_sides(self):
        row = ticket()
        self.session.get.return_value = row
        path = "/api/admin/support/17"
        for _ in range(2):
            res = await self.client.patch(path, headers={AUTH: "owner"}, json={"status": "closed"})
            self.assertEqual((await res.json())["status"], "closed")
        self.session.get.assert_awaited_with(SupportMessage, 17, with_for_update=True)
        res = await self.client.patch(path, headers={AUTH: "owner"}, json={"status": "open"})
        self.assertEqual(res.status, 400)
        for endpoint, actor in (("admin", "owner"), ("me", "sender")):
            path = f"/api/{endpoint}/support/17"
            self.session.scalar.side_effect = [row, None, *([1] if actor == "sender" else []), row, None, row]
            res = await self.client.post(path, headers={AUTH: actor}, json=self.data)
            self.assertEqual(res.status, 409)
            self.assertIn("FOR UPDATE", str(self.session.scalar.await_args_list[-2].args[0]))
            res = await self.client.post(path, headers={AUTH: actor}, data=self.upload(b"%PDF-1.4"))
            self.assertEqual(res.status, 409)
            self.session.add_all.assert_not_called()
            res = await self.client.get(path+"?after=0", headers={AUTH: actor})
            self.assertEqual((await res.json())["closed_at"], row.closed_at.isoformat())
        self.session.add.assert_not_called()

    async def test_chat_authorization_and_scope(self):
        self.session.scalar.return_value = None
        for method in ("get", "post"):
            send = getattr(self.client, method)
            res = await send("/api/admin/support/17", headers={AUTH: "sender"}, json=self.data)
            self.assertEqual(res.status, 403)
            res = await send("/api/me/support/17", headers={AUTH: "sender"}, json=self.data)
            self.assertEqual(res.status, 404)
            self.assertIn(200, self.session.scalar.call_args.args[0].compile().params.values())
        self.profile.assert_awaited_with(self.session, 200)
        res = await self.client.post("/api/me/support/17", headers={AUTH: "sender"},
                                     json={**self.data, "from_admin": True})
        self.assertEqual(res.status, 400)
        self.session.add.assert_not_called()

    async def test_reply_identity_and_retry(self):
        row = ticket()
        for endpoint, actor in (("admin", "owner"), ("me", "sender")):
            def assign():
                reply = self.session.add.call_args.args[0]
                reply.id = 19
                reply.created_at = datetime.now(timezone.utc)

            self.session.flush.side_effect = assign
            self.session.scalar.side_effect = [row, None, 0]
            path = f"/api/{endpoint}/support/17"
            res = await self.client.post(path, headers={AUTH: actor}, json=self.data)
            self.assertEqual(res.status, 201)
            reply = self.session.add.call_args.args[0]
            self.assertEqual((reply.ticket_id, reply.from_admin, reply.body), (17, actor == "owner", "Вопрос"))
            for closed in (None, datetime.now(timezone.utc)):
                row.closed_at = closed
                self.session.scalar.side_effect = [row, reply]
                retry = await self.client.post(path, headers={AUTH: actor}, json=self.data)
                self.assertEqual(retry.status, 200)
                self.assertEqual(await res.json(), await retry.json())
            row.closed_at = None
        self.assertEqual(self.session.add.call_count, 2)

    async def test_history_includes_initial_request_and_incremental_replies(self):
        self.session.scalar.return_value = ticket()
        self.session.scalars.return_value.all.return_value = [
            SupportReply(id=25, from_admin=True, body="Ответ", created_at=datetime.now(timezone.utc))]
        path = "/api/me/support/17"
        res = await self.client.get(path, headers={AUTH: "sender"})
        data = await res.json()
        self.assertEqual(data["ticket"]["body"], "Вопрос")
        self.assertNotIn("telegram_id", data["ticket"])
        self.assertEqual(data["messages"][0]["body"], "Ответ")
        self.session.scalars.return_value.all.return_value = []
        res = await self.client.get(path+"?after=25", headers={AUTH: "sender"})
        self.assertEqual(await res.json(), {"closed_at": None, "more": False, "messages": []})
        res = await self.client.get(path+"?after=-1", headers={AUTH: "sender"})
        self.assertEqual(res.status, 400)


class SupportNotifications(unittest.IsolatedAsyncioTestCase):
    @patch("app.panel.support.settings.ADMIN_WEBAPP_URL", "https://example.test/admin")
    @patch("app.panel.support.settings.OWNER_ID", 123)
    async def test_notification_excludes_body_and_opens_admin(self):
        row = ticket(body="Приватный текст")
        session = MagicMock(execute=AsyncMock(), scalar=AsyncMock(side_effect=[row, User(first_name="Иван", username="ivan")]))
        bot = AsyncMock()
        with patch("app.panel.support.async_session", session_factory(session)):
            self.assertTrue(await notify_one(bot))
        chat, message = bot.send_message.call_args.args
        self.assertEqual(chat, 123)
        self.assertIn("№17", message)
        self.assertNotIn(row.body, message)
        for value in ("Иван", "@ivan", "200"):
            self.assertIn(value, message)
        keyboard = bot.send_message.call_args.kwargs["reply_markup"]
        self.assertEqual(keyboard.inline_keyboard[0][0].web_app.url, "https://example.test/admin?view=support&ticket=17")
        self.assertIsNotNone(session.execute.await_args.args[0].compile().params["notified_at"])

    @patch("app.panel.support.settings.ADMIN_WEBAPP_URL", "https://example.test/admin")
    async def test_reply_notification_opens_user_chat(self):
        row = SupportReply(ticket_id=17, from_admin=True, body="Ответ", notification_attempts=0)
        session = MagicMock(execute=AsyncMock(), scalar=AsyncMock(side_effect=[row, User(language_code="en")]),
                            get=AsyncMock(return_value=ticket()))
        bot = AsyncMock()
        with patch("app.panel.support.async_session", session_factory(session)):
            self.assertTrue(await notify_one(bot, replies_first=True))
        chat, message = bot.send_message.call_args.args
        self.assertEqual(chat, 200)
        self.assertIn("17", message)
        self.assertNotIn(row.body, message)
        button = bot.send_message.call_args.kwargs["reply_markup"].inline_keyboard[0][0]
        self.assertEqual(button.web_app.url, "https://example.test/app?view=support/17")

    async def test_notification_timeout_is_retried_without_losing_message(self):
        row = ticket(notification_attempts=MAX_ATTEMPTS - 2)
        session = MagicMock(execute=AsyncMock(), scalar=AsyncMock(side_effect=[row, User(first_name="Иван", username="ivan")]))
        bot = AsyncMock()
        bot.send_message.side_effect = TimeoutError
        with patch("app.panel.support.async_session", session_factory(session)):
            self.assertTrue(await notify_one(bot))
        self.assertEqual(row.notification_attempts, MAX_ATTEMPTS - 1)
        self.assertIsNone(row.notified_at)
        self.assertGreater(row.next_notification_at, datetime.now(timezone.utc))
        self.assertEqual(row.body, "Вопрос")
