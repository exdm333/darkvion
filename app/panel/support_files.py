"""Private, size-limited support uploads. File contents stay out of chat history queries."""
import hashlib
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, unquote

from aiohttp import BodyPartReader, web
from sqlalchemy import func, or_, select
from sqlalchemy.orm import undefer

from ..database.models import SupportAttachment, SupportMessage

MAX_FILES = 5
MAX_BYTES = 20 * 1024 * 1024
DAILY_BYTES = 100 * 1024 * 1024


def file_type(raw, suffix):
    # Use the container header, not the browser-provided MIME type or extension.
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif", "gif"
    if raw.startswith(b"RIFF"):
        if raw[8:12] == b"WEBP":
            return "image/webp", "webp"
        if raw[8:12] == b"WAVE":
            return "audio/wav", "wav"
    if raw[4:8] == b"ftyp" and len(raw) >= 16:
        brand = raw[8:12]
        if brand in (b"avif", b"avis"):
            return "image/avif", "avif"
        if brand in (b"heic", b"heix", b"mif1"):
            return "image/heic", "heic"
        if brand == b"qt  ":
            return "video/quicktime", "mov"
        if brand == b"M4A " or suffix == "m4a":
            return "audio/mp4", "m4a"
        if brand.startswith((b"iso", b"mp4", b"avc", b"M4V", b"MSNV", b"dash")):
            return "video/mp4", "mp4"
    if raw.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in raw[:128]:
        return ("audio/webm" if suffix == "weba" else "video/webm"), "webm"
    if raw.startswith(b"OggS"):
        return "audio/ogg", "ogg"
    if raw.startswith(b"fLaC"):
        return "audio/flac", "flac"
    if raw.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
        return "audio/mpeg", "mp3"
    if raw.startswith(b"%PDF-"):
        return "application/pdf", "pdf"
    raise web.HTTPUnsupportedMediaType()


def attachment(filename, raw):
    name = unquote(filename).replace("\\", "/").rsplit("/", 1)[-1]
    stem, _, suffix = name.rpartition(".")
    mime, ext = file_type(raw, suffix.lower())
    stem = re.sub(r"[^\w .()-]", "_", stem or name)[:150].strip(" .") or "file"
    return SupportAttachment(name=f"{stem}.{ext}", mime=mime, size=len(raw),
                             digest=hashlib.sha256(raw).hexdigest(), data=raw)


async def multipart_message(request):
    if (request.content_length or 0) > MAX_BYTES + 65536:
        raise web.HTTPRequestEntityTooLarge(max_size=MAX_BYTES, actual_size=request.content_length)
    fields, files = {}, []
    total = 0
    try:
        reader = await request.multipart()
        async for part in reader:
            if not isinstance(part, BodyPartReader):
                raise web.HTTPBadRequest()
            is_file = part.name == "files" and bool(part.filename)
            if is_file:
                if len(files) >= MAX_FILES:
                    raise web.HTTPRequestEntityTooLarge(max_size=MAX_FILES, actual_size=len(files) + 1)
            elif part.name not in ("body", "client_id") or part.name in fields or part.filename:
                raise web.HTTPBadRequest()
            raw = bytearray()
            while chunk := await part.read_chunk(65536):
                if is_file:
                    total += len(chunk)
                    if total > MAX_BYTES:
                        raise web.HTTPRequestEntityTooLarge(max_size=MAX_BYTES, actual_size=total)
                elif len(raw) + len(chunk) > 8192:
                    raise web.HTTPBadRequest()
                raw.extend(chunk)
            if is_file:
                files.append(attachment(part.filename, bytes(raw)))
            else:
                fields[part.name] = raw.decode("utf-8")
    except (ValueError, AssertionError, LookupError):
        raise web.HTTPBadRequest() from None
    if not files or "client_id" not in fields:
        raise web.HTTPBadRequest()
    return fields, files


def metadata(file):
    return {"id": file.id, "name": file.name, "mime": file.mime, "size": file.size}


async def save_files(session, ticket_id, reply_id, sender, files):
    if not files:
        return []
    if sender is not None:
        # The caller holds the sender's row lock across the quota check and insert.
        used = await session.scalar(select(func.sum(SupportAttachment.size)).where(
            SupportAttachment.sender_id == sender,
            SupportAttachment.created_at >= datetime.now(timezone.utc) - timedelta(days=1),
        ))
        if (used or 0) + sum(file.size for file in files) > DAILY_BYTES:
            raise web.HTTPTooManyRequests(text="storage_limit")
    for file in files:
        file.ticket_id, file.reply_id, file.sender_id = ticket_id, reply_id, sender
    session.add_all(files)
    await session.flush()
    return [metadata(file) for file in files]


async def repeated_files(session, ticket_id, reply_id, files):
    saved = (await session.scalars(select(SupportAttachment).where(
        SupportAttachment.ticket_id == ticket_id, SupportAttachment.reply_id == reply_id,
    ).order_by(SupportAttachment.id))).all()
    if [(f.name, f.digest) for f in saved] != [(f.name, f.digest) for f in files]:
        raise web.HTTPConflict()
    return [metadata(file) for file in saved]


async def add_files(session, ticket_id, result):
    messages = {message["id"]: message for message in result["messages"]}
    condition = SupportAttachment.reply_id.in_(messages)
    if "ticket" in result:
        messages[None] = result["ticket"]
        condition = or_(condition, SupportAttachment.reply_id.is_(None))
    if not messages:
        return
    query = select(SupportAttachment).where(
        SupportAttachment.ticket_id == ticket_id, condition).order_by(SupportAttachment.id)
    for file in (await session.execute(query)).scalars():
        messages[file.reply_id].setdefault("files", []).append(metadata(file))


async def download(session, ticket_id, file_id, uid):
    query = select(SupportAttachment).options(undefer(SupportAttachment.data)).where(
        SupportAttachment.ticket_id == ticket_id, SupportAttachment.id == file_id)
    if uid is not None:
        query = query.join(SupportMessage).where(SupportMessage.telegram_id == uid)
    file = await session.scalar(query)
    if not file:
        raise web.HTTPNotFound()
    return web.Response(body=file.data, content_type=file.mime, headers={
        "Cache-Control": "private, no-store",
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(file.name),
        "Content-Security-Policy": "default-src 'none'; sandbox",
        "X-Content-Type-Options": "nosniff",
    })
