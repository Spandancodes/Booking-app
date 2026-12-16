from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import Field
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool
from starlette.formparsers import MultiPartException, MultiPartParser

from app.core.config import settings

from .agenda import DB, Actor, Paging, access, change, nested
from .configuration import Media
from .participation import lineage
from .schemas import Count, Fields
from .storage import LIMIT, Local, checksum, validate

router = APIRouter(tags=["Event media"])
store = Local("/var/lib/campus-media")


class Sort(Fields):
    version: Count
    display_order: int = Field(ge=0, le=100000)


class View(Fields):
    id: UUID
    media_type: str
    display_order: int
    size_bytes: int
    content_type: str


async def catalog(db, id, offset=0, limit=None):
    items = await db.scalars(
        select(Media)
        .where(Media.event_id == id)
        .order_by(Media.display_order, Media.id)
        .offset(offset)
        .limit(limit)
    )
    return [View.model_validate(m) for m in items]


@router.get("/events/{event_id}/media")
async def listing(event_id: UUID, user: Actor, db: DB, page: Paging):
    await access(db, user, event_id, "media")
    return await catalog(db, event_id, page.offset, page.limit)


async def bounded(request):
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > LIMIT + 16384:
            raise MultiPartException("Too large")
        yield chunk


@router.post("/events/{event_id}/media", response_model=View, status_code=201)
async def upload(
    event_id: UUID,
    kind: Literal["poster", "banner", "gallery", "brochure"],
    version: Annotated[int, Query(ge=1)],
    request: Request,
    user: Actor,
    db: DB,
    replace: UUID | None = None,
):
    if settings().app_env == "production":
        raise HTTPException(403, "Moderation required")
    # Do not upgrade shared row locks concurrently. Recheck under an
    # exclusive lock after parsing, without holding locks during upload.
    from app.db.models import Event

    from . import repository
    from .agenda import delegated_rights, delegation

    initial = await db.get(Event, event_id)
    if not initial or not (
        await repository.managed_event(db, user, event_id)
        or "media" in delegated_rights(await delegation(db, user, initial, lock=False))
    ):
        raise HTTPException(404, "Event not found")
    data, mime = await parse_file(request, kind)
    row = await access(db, user, event_id, "media", True, version)
    if replace:
        item = await nested(db, Media, event_id, replace)
        db.info.setdefault("retire", []).append((store, item.storage_key))
    else:
        if (
            await db.scalar(
                select(func.count())
                .select_from(Media)
                .where(Media.event_id == event_id)
            )
            >= 20
        ):
            raise HTTPException(409, "Media quota reached")
        item = Media(event_id=event_id, display_order=0)
    try:
        key = await run_in_threadpool(store.save, data)
    except OSError:
        raise HTTPException(503, "Storage unavailable") from None
    db.info.setdefault("staged", []).append((store, key))
    item.storage_key = key
    item.uploaded_by = user.id
    item.content_type = mime
    item.size_bytes = len(data)
    item.media_type = kind
    item.checksum = checksum(data)
    db.add(item)
    await change(db, user, row, "media_saved")
    return item


@router.patch("/events/{event_id}/media/{item}", response_model=View)
async def reorder(event_id: UUID, item: UUID, body: Sort, user: Actor, db: DB):
    e = await access(db, user, event_id, "media", True, body.version)
    m = await nested(db, Media, event_id, item)
    m.display_order = body.display_order
    await change(db, user, e, "media_order")
    return m


@router.delete("/events/{event_id}/media/{item}")
async def remove(
    event_id: UUID,
    item: UUID,
    version: Annotated[int, Query(ge=1)],
    user: Actor,
    db: DB,
):
    e = await access(db, user, event_id, "media", True, version)
    m = await nested(db, Media, event_id, item)
    db.info.setdefault("retire", []).append((store, m.storage_key))
    await db.delete(m)
    await change(db, user, e, "media_removed")
    return dict(version=e.version)


async def serve(db, event_id, item):
    m = await nested(db, Media, event_id, item)
    try:
        data = await run_in_threadpool(store.read, m.storage_key, m.checksum)
    except OSError:
        raise HTTPException(503, "File unavailable") from None
    disposition = (
        'attachment; filename="brochure.pdf"'
        if m.media_type == "brochure"
        else "inline"
    )
    return Response(
        data,
        media_type=m.content_type,
        headers={
            "Content-Disposition": disposition,
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.get("/events/{event_id}/media/{item}")
async def private_file(event_id: UUID, item: UUID, user: Actor, db: DB):
    await access(db, user, event_id, "media")
    return await serve(db, event_id, item)


@router.get("/public/events/{event_id}/media/{item}")
async def public_file(event_id: UUID, item: UUID, db: DB):
    await lineage(db, event_id)
    return await serve(db, event_id, item)


@router.get("/events/{event_id}/audience/media/{item}")
async def audience_file(event_id: UUID, item: UUID, user: Actor, db: DB):
    await lineage(db, event_id, user)
    return await serve(db, event_id, item)


async def parse_file(request, kind):
    try:
        form = await MultiPartParser(
            request.headers, bounded(request), max_files=1, max_fields=0
        ).parse()
        try:
            file = form.get("file")
            if not file:
                raise ValueError()
            data = await run_in_threadpool(
                validate,
                await file.read(LIMIT + 1),
                kind,
                file.content_type,
                file.filename,
            )
        finally:
            await form.close()
    except (MultiPartException, ValueError):
        raise HTTPException(
            422, "Use a valid PNG, JPEG or static PDF up to 5 MiB"
        ) from None
    return data, file.content_type
