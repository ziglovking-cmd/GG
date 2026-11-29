"""Unit-тесты аудита теневого бана (без реального Telegram)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from telethon.errors import UsernameNotOccupiedError
from telethon.tl.functions.contacts import ResolveUsernameRequest, SearchRequest
from telethon.tl.types import Channel, User


class ShadowbanLogicTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from app import db

        self.tmp = tempfile.TemporaryDirectory()
        if db._conn is not None:
            db._conn.close()
        db._conn = None
        db.DB_PATH = Path(self.tmp.name) / "test.db"
        db.connect()
        self.db = db

    def tearDown(self):
        from app import db

        if db._conn is not None:
            db._conn.close()
        db._conn = None
        self.tmp.cleanup()

    def test_worst_prefers_shadowban_over_clean(self):
        from app.shadowban import _worst

        status, detail = _worst(
            [("clean", "ok"), ("shadowban", "не резолвится"), ("unknown", "?")]
        )
        self.assertEqual(status, "shadowban")
        self.assertIn("не резолвится", detail)

    def test_store_account_and_chat_fields(self):
        from app import shadowban

        account_id = self.db.ex(
            """INSERT INTO accounts (label,phone,session_name,status,created_at)
               VALUES ('a','+700','s1','authorized',0)"""
        )
        shadowban._store_account(
            account_id,
            {"status": "shadowban", "detail": "acc", "signals": [{"check": "x"}]},
        )
        row = self.db.q1("SELECT * FROM accounts WHERE id=?", (account_id,))
        self.assertEqual(row["shadowban_status"], "shadowban")
        self.assertEqual(row["shadowban_detail"], "acc")
        self.assertTrue(row["shadowban_checked_at"])

        self.db.ex(
            "INSERT INTO chats (id,title,username,kind) VALUES (111,'T','demo','channel')"
        )
        shadowban._store_chat(
            111,
            {"status": "clean", "detail": "ok", "signals": []},
        )
        chat = self.db.q1("SELECT * FROM chats WHERE id=111")
        self.assertEqual(chat["shadowban_status"], "clean")
        self.assertEqual(chat["shadowban_detail"], "ok")

    async def test_username_cross_check_shadowban_on_not_occupied(self):
        from app import shadowban

        client = MagicMock()

        async def boom(req):
            self.assertIsInstance(req, ResolveUsernameRequest)
            raise UsernameNotOccupiedError(request=req)

        client.side_effect = boom
        with patch("app.accounts.get_client", AsyncMock(return_value=client)):
            status, detail, signal = await shadowban._username_cross_check(
                "hiddenuser", 2, 1001
            )
        self.assertEqual(status, "shadowban")
        self.assertIn("теневой", detail.lower())
        self.assertEqual(signal["error"], "UsernameNotOccupiedError")

    async def test_username_cross_check_clean_when_resolved(self):
        from app import shadowban

        user = User(id=1001, access_hash=1, first_name="A", username="visible")
        resolved = MagicMock()
        resolved.users = [user]
        resolved.peer = MagicMock()
        client = MagicMock()

        async def ok(req):
            self.assertIsInstance(req, ResolveUsernameRequest)
            return resolved

        client.side_effect = ok
        with patch("app.accounts.get_client", AsyncMock(return_value=client)):
            status, detail, signal = await shadowban._username_cross_check(
                "visible", 2, 1001
            )
        self.assertEqual(status, "clean")
        self.assertTrue(signal["resolved"])

    async def test_channel_username_visibility_search_miss(self):
        from app import shadowban

        channel = Channel(
            id=777,
            title="Demo",
            photo=MagicMock(),
            date=MagicMock(),
            username="demochan",
        )
        resolved = MagicMock()
        resolved.chats = [channel]
        search = MagicMock()
        search.chats = []
        client = MagicMock()

        async def router(req):
            if isinstance(req, ResolveUsernameRequest):
                return resolved
            self.assertIsInstance(req, SearchRequest)
            return search

        client.side_effect = router
        status, detail, signal = await shadowban._channel_username_visibility(
            client, "demochan", 777
        )
        self.assertEqual(status, "shadowban")
        self.assertFalse(signal.get("search_hit", True))
        self.assertIn("поиске", detail.lower())

    async def test_user_flags_restricted(self):
        from app import shadowban

        me = MagicMock()
        me.id = 5
        me.username = "u"
        me.restricted = True
        me.scam = False
        me.fake = False
        me.deleted = False
        client = MagicMock()
        client.get_me = AsyncMock(return_value=me)
        full = MagicMock()
        full.full_user = MagicMock(restriction_reason=[])

        async def call_full(_req):
            return full

        client.side_effect = call_full
        status, detail, signal = await shadowban._user_flags(client, {})
        self.assertEqual(status, "restricted")
        self.assertTrue(signal["restricted"])


if __name__ == "__main__":
    unittest.main()
