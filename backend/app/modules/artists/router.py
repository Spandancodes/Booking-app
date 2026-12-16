from uuid import UUID, uuid4
from typing import Literal, Annotated
from fastapi import APIRouter, HTTPException, Request, Response, Query
from sqlalchemy import select, delete
from pydantic import Field
from starlette.concurrency import run_in_threadpool
from app.core.config import settings
from app.modules.events.router import DB, Actor, Admin
from app.modules.events.schemas import Count, Fields
from app.modules.events.service import require_host, audit
from app.modules.events.policy import slugify
from app.modules.events.media import parse_file, store, checksum
from .models import Artist, Genre, ArtistGenre

router = APIRouter(tags=["Artists"])
Name = Annotated[str, Field(min_length=2, max_length=120)]
Kind = Literal[
    "dj",
    "singer",
    "band",
    "producer",
    "dancer",
    "dance_group",
    "comedian",
    "theatre",
    "other",
]


class Genres(Fields):
    genre_ids: set[UUID] = Field(max_length=30)


class Profile(Genres):
    name: Name
    artist_type: Kind
    biography: str = Field(max_length=3000)


class Create(Profile):
    institution_id: UUID


class Edit(Profile):
    version: Count


class Tags(Genres):
    version: Count


class Review(Fields):
    version: Count
    status: Literal["verified", "rejected", "archived"]


class NewGenre(Fields):
    name: Name
    parent_genre_id: UUID | None = None


class UpdateGenre(Fields):
    name: Name
    active: bool
    version: Count


def available():
    if settings().app_env == "production":
        raise HTTPException(404, "Unavailable")


def current(a, v):
    if a.version != v or a.status == "archived":
        raise HTTPException(409, "Reload the current profile")


async def owned(db, user, id, v):
    a = await db.get(Artist, id, with_for_update=True)
    if not a or a.created_by != user.id:
        raise HTTPException(404, "Artist not found")
    await require_host(db, user, a.institution_id, "events.create")
    current(a, v)
    return a


@router.get("/genres")
async def genres(db: DB):
    return (
        await db.scalars(select(Genre).where(Genre.active).order_by(Genre.name))
    ).all()


@router.post("/genres", status_code=201)
async def add_genre(body: NewGenre, user: Admin, db: DB):
    if body.parent_genre_id and not await db.get(Genre, body.parent_genre_id):
        raise HTTPException(422, "Unknown parent")
    g = Genre(**body.model_dump(), slug=slugify(body.name), active=True, version=1)
    db.add(g)
    await db.flush()
    audit(db, user, "genre.created", g.id)
    return g


@router.patch("/genres/{id}")
async def update_genre(id: UUID, body: UpdateGenre, user: Admin, db: DB):
    g = await db.get(Genre, id, with_for_update=True)
    if not g:
        raise HTTPException(404, "Genre not found")
    if g.version != body.version:
        raise HTTPException(409, "Stale genre")
    g.name, g.active = body.name, body.active
    g.version += 1
    audit(db, user, "genre.updated", id)
    await db.flush()
    return g


async def project(db, rows, manage=False):
    tags = {}
    for id, g in await db.execute(
        select(ArtistGenre.artist_id, Genre)
        .join(Genre)
        .where(ArtistGenre.artist_id.in_([a.id for a in rows]), Genre.active)
        .order_by(Genre.name)
    ):
        tags.setdefault(id, []).append(dict(id=g.id, name=g.name))
    return [
        dict(
            id=a.id,
            name=a.name,
            slug=a.slug,
            artist_type=a.artist_type,
            biography=a.biography,
            genres=tags.get(a.id, []),
            image=bool(a.storage_key),
            **(dict(version=a.version, status=a.status) if manage else {}),
        )
        for a in rows
    ]


@router.get("/artists")
async def directory(
    db: DB,
    q: str = Query("", max_length=120),
    genre_id: UUID | None = None,
    artist_type: Kind | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
):
    available()
    stmt = select(Artist).where(
        Artist.status == "verified", Artist.name.icontains(q, autoescape=True)
    )
    if genre_id:
        stmt = (
            stmt.join(ArtistGenre).join(Genre).where(Genre.active, Genre.id == genre_id)
        )
    if artist_type:
        stmt = stmt.where(Artist.artist_type == artist_type)
    return await project(
        db,
        (
            await db.scalars(
                stmt.order_by(Artist.name, Artist.id).offset(offset).limit(limit)
            )
        ).all(),
    )


@router.get("/users/me/artists")
async def mine(db: DB, user: Actor, institution_id: UUID, offset: int = Query(0, ge=0)):
    await require_host(db, user, institution_id, "events.create")
    return await project(
        db,
        (
            await db.scalars(
                select(Artist)
                .where(
                    Artist.created_by == user.id,
                    Artist.institution_id == institution_id,
                )
                .order_by(Artist.created_at.desc())
                .offset(offset)
                .limit(100)
            )
        ).all(),
        True,
    )


@router.get("/admin/artists")
async def reviews(db: DB, user: Admin, offset: int = Query(0, ge=0)):
    return await project(
        db,
        (
            await db.scalars(
                select(Artist)
                .order_by(Artist.status != "pending", Artist.updated_at.desc())
                .offset(offset)
                .limit(100)
            )
        ).all(),
        True,
    )


async def public(db, condition):
    available()
    a = await db.scalar(select(Artist).where(condition, Artist.status == "verified"))
    if not a:
        raise HTTPException(404, "Artist not found")
    return a


@router.get("/artists/by-slug/{slug}")
async def by_slug(slug: str, db: DB):
    return (await project(db, [await public(db, Artist.slug == slug)]))[0]


@router.get("/artists/{id}")
async def detail(id: UUID, db: DB):
    return (await project(db, [await public(db, Artist.id == id)]))[0]


async def save(db, user, a, body):
    ids = set(
        await db.scalars(
            select(Genre.id).where(Genre.id.in_(body.genre_ids), Genre.active)
        )
    )
    if ids != body.genre_ids:
        raise HTTPException(422, "Unknown genre")
    if isinstance(body, Profile):
        a.name, a.artist_type, a.biography = body.name, body.artist_type, body.biography
    a.status = "pending"
    a.version += 1
    db.add(a)
    await db.flush()
    await db.execute(delete(ArtistGenre).where(ArtistGenre.artist_id == a.id))
    db.add_all(ArtistGenre(artist_id=a.id, genre_id=g) for g in ids)
    audit(db, user, "artist.saved", a.id)
    await db.flush()
    return (await project(db, [a], True))[0]


@router.post("/artists", status_code=201)
async def create(body: Create, user: Actor, db: DB):
    await require_host(db, user, body.institution_id, "events.create")
    return await save(
        db,
        user,
        Artist(
            institution_id=body.institution_id,
            created_by=user.id,
            version=0,
            slug=slugify(body.name) + "-" + uuid4().hex[:12],
        ),
        body,
    )


@router.patch("/artists/{id}")
async def edit(id: UUID, body: Edit, user: Actor, db: DB):
    return await save(db, user, await owned(db, user, id, body.version), body)


@router.put("/artists/{id}/genres")
async def tags(id: UUID, body: Tags, user: Actor, db: DB):
    return await save(db, user, await owned(db, user, id, body.version), body)


@router.post("/artists/{id}/review")
async def review(id: UUID, body: Review, user: Admin, db: DB):
    a = await db.get(Artist, id, with_for_update=True)
    if not a or a.created_by == user.id:
        raise HTTPException(403, "Independent review required")
    current(a, body.version)
    a.status = body.status
    a.version += 1
    audit(db, user, "artist." + a.status, id)
    return dict(version=a.version)


@router.post("/artists/{id}/image")
async def upload(id: UUID, version: int, db: DB, user: Actor, request: Request):
    available()
    if not await db.scalar(
        select(Artist.id).where(Artist.id == id, Artist.created_by == user.id)
    ):
        raise HTTPException(404, "Artist not found")
    data, mime = await parse_file(request, "poster")
    a = await owned(db, user, id, version)
    try:
        key = await run_in_threadpool(store.save, data)
    except OSError:
        raise HTTPException(503, "Storage unavailable") from None
    db.info.setdefault("staged", []).append((store, key))
    if a.storage_key:
        db.info.setdefault("retire", []).append((store, a.storage_key))
    a.storage_key, a.checksum, a.content_type = key, checksum(data), mime
    a.status = "pending"
    a.version += 1
    audit(db, user, "artist.image", id)
    return dict(version=a.version)


async def image(a):
    if not a or not a.storage_key:
        raise HTTPException(404, "Image unavailable")
    try:
        data = await run_in_threadpool(store.read, a.storage_key, a.checksum)
    except OSError:
        raise HTTPException(503, "Storage unavailable") from None
    return Response(
        data,
        media_type=a.content_type,
        headers={"Content-Security-Policy": "default-src 'none'; sandbox"},
    )


@router.get("/admin/artists/{id}/image")
async def preview(id: UUID, user: Admin, db: DB):
    return await image(await db.get(Artist, id))


@router.get("/artists/{id}/image")
async def photo(id: UUID, db: DB):
    return await image(await public(db, Artist.id == id))
