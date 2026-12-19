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
