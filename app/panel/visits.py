"""Last successful WebApp launch. Never retain raw user agents or Telegram init data."""
import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from ipaddress import ip_address
from pathlib import Path

import maxminddb
from aiohttp import web
from redis.exceptions import RedisError

from ..cache import redis
from ..core import settings

GEO_DB = Path("geoip/city.mmdb")
TTL = 30 * 86400
logger = logging.getLogger(__name__)


def public_ip(request: web.Request) -> str | None:
    raw = request.remote
    if settings.WEBAPP_TRUST_PROXY:
        # A single trusted proxy must overwrite XFF or append the real peer last.
        raw = request.headers.getall("X-Forwarded-For", [""])[-1].split(",")[-1].strip()
    try:
        address = ip_address(raw)
    except ValueError:
        return None
    if address.is_global and not address.is_multicast:
        return str(address)
    return None


def device_info(agent: str) -> str | None:
    for pattern, label in (
        (r"Android[ /]([\d.]+)", "Android"),
        (r"iPhone OS ([\d_]+)", "iPhone · iOS"),
        (r"CPU OS ([\d_]+)", "iPad · iPadOS"),
        (r"Windows NT [\d.]+", "Windows"),
        (r"Mac OS X [\d_]+", "macOS"),
        (r"Linux", "Linux"),
    ):
        match = re.search(pattern, agent)
        if match:
            return label + (" " + match[1].replace("_", ".")[:16] if match.groups() else "")
    return None


def location(ip: str | None) -> str | None:
    if not ip or not GEO_DB.is_file():
        return None
    try:
        with maxminddb.open_database(str(GEO_DB)) as reader:
            record = reader.get(ip) or {}
        parts = []
        for field in ("city", "country"):
            names = record.get(field, {}).get("names", {})
            name = names.get("ru") or names.get("en")
            if name:
                parts.append(name)
        return ", ".join(parts) or None
    except (OSError, ValueError, maxminddb.InvalidDatabaseError):
        logger.warning("Cannot read WebApp GeoIP database")
        return None


async def remember_visit(request: web.Request, uid: int) -> None:
    platform = request.headers.get("X-WebApp-Platform", "")
    zone = request.headers.get("X-WebApp-Timezone", "")
    visit = {
        "at": datetime.now(timezone.utc).isoformat(),
        "ip": public_ip(request),
        "device": device_info(request.headers.get("User-Agent", "")),
        "platform": platform if platform in {"android", "android_x", "ios", "macos", "tdesktop",
                                            "weba", "webk", "web", "unigram"} else None,
        "timezone": zone if re.fullmatch(r"[A-Za-z0-9_+/-]{1,64}", zone) else None,
    }
    try:
        async with asyncio.timeout(.35):
            await redis.set(f"webapp:visit:{uid}", json.dumps(visit), ex=TTL)
    except (RedisError, TimeoutError, OSError):
        logger.warning("WebApp visit cache unavailable")


async def last_visit(uid: int) -> web.Response:
    try:
        async with asyncio.timeout(1):
            raw = await redis.get(f"webapp:visit:{uid}")
    except (RedisError, TimeoutError, OSError):
        raise web.HTTPServiceUnavailable() from None
    visit = json.loads(raw) if raw else None
    if visit:
        visit["location"] = await asyncio.to_thread(location, visit["ip"])
    return web.json_response(visit, headers={"Cache-Control": "private, no-store"})
