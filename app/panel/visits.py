"""Last successful WebApp launch. Never retain raw user agents or Telegram init data."""
import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from ipaddress import ip_address

from aiogram.utils.web_app import WebAppInitData
from aiohttp import ClientError, ClientSession, ClientTimeout, web
from redis.exceptions import RedisError

from ..cache import redis
from ..core import settings

GEO_TTL = 86400
TTL = 30 * 86400
logger = logging.getLogger(__name__)


def public_ip(request: web.Request) -> str | None:
    raw = request.remote
    if settings.WEBAPP_TRUST_PROXY:
        # A single trusted proxy must overwrite XFF or append the real peer last.
        raw = request.headers.getall("X-Forwarded-For", [""])[-1].split(",")[-1].strip()
    return normalize_ip(raw)


def normalize_ip(raw: str | None) -> str | None:
    if not raw or "%" in raw:
        return None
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


def geo_fields(data: dict) -> dict:
    def label(source, name):
        value = source.get(name) if isinstance(source, dict) else None
        return value.strip()[:120] if isinstance(value, str) else None

    parts = [label(data, key) for key in ("city", "region", "country")]
    connection = data.get("connection")
    result = {
        "location": ", ".join(dict.fromkeys(filter(None, parts))),
        "isp": label(connection, "isp"),
        "organization": label(connection, "org"),
        "ip_timezone": label(data.get("timezone"), "id"),
    }
    if isinstance(connection, dict) and type(connection.get("asn")) is int:
        result["asn"] = f"AS{connection['asn']}"
    lat, lon = data.get("latitude"), data.get("longitude")
    if all(type(n) in (float, int) and abs(n) <= limit for n, limit in ((lat, 90), (lon, 180))):
        result["coordinates"] = f"{lat:.2f}, {lon:.2f}"
    return {key: value for key, value in result.items() if value}


async def fetch_geo(ip: str) -> dict:
    async with ClientSession(timeout=ClientTimeout(total=2), trust_env=True) as session:
        async with session.get(f"https://ipwho.is/{ip}", params={"lang": "ru"},
                               allow_redirects=False) as response:
            if response.status == 429:
                await redis.set("webapp:geo:pause", "1", ex=60)
            if response.status != 200:
                return {}
            data = await response.json()
    if not isinstance(data, dict) or data.get("success") is not True or data.get("ip") != ip:
        return {}
    return geo_fields(data)


async def location(raw: str | None) -> dict:
    ip = normalize_ip(raw)
    if not ip:
        return {}
    key = f"webapp:geo:{ip}"
    try:
        async with asyncio.timeout(2.5):
            cached = await redis.get(key)
            if cached:
                return json.loads(cached)
            if await redis.exists("webapp:geo:pause"):
                return {}
            # Reserve the lookup briefly so simultaneous card opens share the quota.
            if not await redis.set(key, "{}", ex=30, nx=True):
                return {}
            result = await fetch_geo(ip)
            if result:
                await redis.set(key, json.dumps(result), ex=GEO_TTL)
            return result
    except (ClientError, RedisError, TimeoutError, OSError, ValueError):
        logger.warning("WebApp IP lookup unavailable")
        return {}


def client_details(request: web.Request) -> dict:
    # All device values are optional and self-reported, never used for authorization.
    fields = {
        "screen": r"[1-9]\d{1,4}x[1-9]\d{1,4}",
        "scale": r"[0-9](?:\.\d{1,3})?",
        "theme": r"light|dark",
        "api": r"\d{1,3}\.\d{1,3}",
        "locale": r"[A-Za-z0-9-]{2,35}",
        "touch": r"yes|no",
    }
    details = {}
    for key, pattern in fields.items():
        value = request.headers.get("X-WebApp-" + key, "")
        if re.fullmatch(pattern, value):
            details[key] = value
    return details


async def remember_visit(request: web.Request, uid: int, launch: WebAppInitData) -> None:
    platform = request.headers.get("X-WebApp-Platform", "")
    zone = request.headers.get("X-WebApp-Timezone", "")
    visit = {
        **client_details(request),
        "telegram_language": launch.user.language_code,
        "telegram_premium": launch.user.is_premium,
        "allows_write": launch.user.allows_write_to_pm,
        "attachment_menu": launch.user.added_to_attachment_menu,
        "auth_date": launch.auth_date.isoformat(),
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
        visit.update(await location(visit["ip"]))
    return web.json_response(visit, headers={"Cache-Control": "private, no-store"})
