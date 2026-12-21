"""Opt-in PostgreSQL regressions. Use a disposable database, never the application's DSN."""
import asyncio
import json
import os
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from aiogram.types import BusinessConnection
from aiohttp.test_utils import make_mocked_request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from app.database import Base
from app.database.models import Automation, Message, Payment, SupportMessage, User
from app.database.repositories import UserRepository
from app.handlers.bc_events.bot_connect import record_connection
from app.panel import __main__ as panel, support
from app.premium import activate, order

TEST_URL = os.getenv("DARKVION_TEST_DATABASE_URL")


@unittest.skipUnless(TEST_URL, "Set DARKVION_TEST_DATABASE_URL to use a separate test database")
class PostgresTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        schema = "test_" + uuid4().hex
        engine = create_async_engine(TEST_URL, connect_args={"server_settings": {"search_path": schema}})
        self.addAsyncCleanup(engine.dispose)
        async with engine.begin() as conn:
            await conn.execute(CreateSchema(schema))
            await conn.run_sync(Base.metadata.create_all)

        async def cleanup():
            async with engine.begin() as conn:
                await conn.execute(DropSchema(schema, cascade=True))

        self.addAsyncCleanup(cleanup)
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)
        self.enterContext(patch.object(panel, "async_session", self.sessions))
        self.enterContext(patch.object(support, "async_session", self.sessions))

    async def register(self, name="Original"):
        async with self.sessions.begin() as session:
            await UserRepository(session).create_user(100, name, None, None, "ru")

    async def test_parallel_registration_and_purchases(self):
        await asyncio.gather(*(self.register() for _ in range(10)))
        await self.register("Changed")

        async def pay():
            async with self.sessions.begin() as session:
                item = order(100, "Ultra", "XTR")
                await activate(session, item, str(uuid4()))
                session.add(item)

        await asyncio.gather(*(pay() for _ in range(5)))
        async with self.sessions() as session:
            self.assertEqual(list(await session.scalars(select(User.first_name))), ["Original"])
            periods = list(await session.scalars(select(Payment).order_by(Payment.starts_at)))
            self.assertEqual(len(periods), 5)
            for previous, following in zip(periods, periods[1:]):
                self.assertEqual(previous.ends_at, following.starts_at)

    async def test_connection_transitions_ignore_duplicates_and_late_disconnects(self):
        event = BusinessConnection.model_validate({
            "id": "a", "date": 12345, "user_chat_id": 100, "is_enabled": True,
            "user": {"id": 100, "first_name": "Test", "is_bot": False},
        })
        disconnected = event.model_copy(update={"is_enabled": False})
        newer = event.model_copy(update={"id": "b", "date": event.date.replace(year=2025)})
        async with self.sessions.begin() as session:
            for update, expected in [(event, True), (event, False), (disconnected, True),
                                     (newer, True), (disconnected, False)]:
                self.assertEqual(await record_connection(session, update, 123), expected)
            row = await session.scalar(select(Automation))
            self.assertTrue(row.enabled)
            self.assertEqual(row.connection_id, "b")
            self.assertIsNone(row.disconnected_at)

    async def test_support_claim_releases_lock_before_sending(self):
        await self.register()
        async with self.sessions.begin() as session:
            session.add(SupportMessage(telegram_id=100, body="question", client_id=uuid4()))

        async def send(*args, **kwargs):
            async with self.sessions.begin() as session:
                row = await session.scalar(select(SupportMessage).with_for_update(nowait=True))
                self.assertEqual(row.notification_attempts, 1)
            self.assertFalse(await support.notify_one(bot))

        bot = AsyncMock()
        bot.send_message.side_effect = send
        self.assertTrue(await support.notify_one(bot))
        async with self.sessions() as session:
            self.assertIsNotNone(await session.scalar(select(SupportMessage.notified_at)))
        bot.send_message.assert_awaited_once()

    @patch.object(panel, "authorize", return_value=None)
    async def test_conversations_count_all_messages_but_page_by_latest(self, authorize):
        await self.register()
        async with self.sessions.begin() as session:
            for peer in range(1, 33):
                session.add(Message(telegram_id=100, telegram_message_id=peer,
                                    sender_data={"telegram_id": peer}, recipient_data={"telegram_id": 100}))
            await session.flush()
            session.add(Message(telegram_id=100, telegram_message_id=42,
                                sender_data={"telegram_id": 100}, recipient_data={"telegram_id": 1, "first_name": "A"}))

        async def page(query):
            request = make_mocked_request("GET", "/api/users/100/chats" + query, match_info={"uid": "100"})
            return json.loads((await panel.conversations(request)).text)

        first = await page("")
        second = await page("?before=" + str(first["items"][-1]["id"]))
        self.assertTrue(first["more"])
        self.assertFalse(second["more"])
        self.assertEqual(first["items"][0]["name"], "A")
        self.assertEqual(first["items"][0]["count"], 2)
        peers = [item["peer"] for item in first["items"] + second["items"]]
        self.assertEqual(peers, ["1", *map(str, range(32, 1, -1))])
