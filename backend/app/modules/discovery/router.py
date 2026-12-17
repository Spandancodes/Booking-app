from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.db.models import Artist, Category, Event, Institution, User
from app.modules.events.public import visible_ids
from app.modules.events.router import DB, Actor

from . import models
from .filters import Filters
from .search import search


def available():
    if settings().app_env == "production":
        raise HTTPException(404, "Unavailable")


router = APIRouter(
    prefix="/discovery", dependencies=[Depends(available)], tags=["Discovery"]
)
Params = Annotated[Filters, Query()]


@router.get("/search")
async def browse(db: DB, f: Params):
    if f.sort == "saved":
        raise HTTPException(401, "Sign in to see saved events")
    return await search(db, f)


@router.get("/suggestions")
async def suggest(db: DB, f: Params):
    if not f.q:
        return []
    result = await browse(db, f.model_copy(update={"offset": 0, "limit": 6}))
    return [{"title": x["title"], "key": x["key"]} for x in result["items"]]


@router.get("/me/search")
async def personalized(db: DB, user: Actor, f: Params):
    return await search(db, f, user.id)


@router.post("/nearby")
async def nearby(db: DB, f: Filters):
    if f.lat is None:
        raise HTTPException(422, "Location required")
    return await browse(db, f)


@router.post("/me/nearby")
async def my_nearby(db: DB, user: Actor, f: Filters):
    if f.lat is None:
        raise HTTPException(422, "Location required")
    return await search(db, f, user.id)


hosts = select(Institution.id, Institution.name, Institution.city).where(
    Institution.verification_status == "approved"
)
artists = select(Artist.id, Artist.name, Artist.slug).where(Artist.status == "verified")


@router.get("/institutions")
async def institutions(
    db: DB,
    q: str = Query("", max_length=100),
    id: UUID | None = None,
    offset: int = Query(0, ge=0, le=5000),
):
    stmt = hosts.where(Institution.name.icontains(q, autoescape=True))
    if id:
        stmt = stmt.where(Institution.id == id)
    return (
        (
            await db.execute(
                stmt.order_by(Institution.name, Institution.id)
                .limit(100)
                .offset(offset)
            )
        )
        .mappings()
        .all()
    )


@router.get("/me")
async def preferences(db: DB, user: Actor):
    result = {}
    for key, table, stmt, model in [
        ("artists", models.artists, artists, Artist),
        ("institutions", models.hosts, hosts, Institution),
        ("interests", models.interests, select(Category.id, Category.name), Category),
    ]:
        result[key] = (
            (
                await db.execute(
                    stmt.join(table, model.id == table.c.target_id)
                    .where(table.c.user_id == user.id)
                    .order_by(model.name, model.id)
                    .limit(500)
                )
            )
            .mappings()
            .all()
        )
    t = models.interests.c
    result["topics"] = list(
        await db.scalars(
            select(t.topic)
            .where(t.user_id == user.id, t.topic.is_not(None))
            .order_by(t.topic)
        )
    )
    return result


class Interests(BaseModel):
    topics: list[
        Literal[
            "Robotics",
            "Football",
            "Cricket",
            "Basketball",
            "Innovation",
            "EDM",
            "Techno",
        ]
    ] = Field(default_factory=list, max_length=7)
    categories: list[UUID] = Field(max_length=50)


async def serialize(db, user):
    await db.scalar(select(User.id).where(User.id == user.id).with_for_update())


@router.put("/me/interests")
async def replace(db: DB, user: Actor, body: Interests):
    await serialize(db, user)
    ids = set(body.categories)
    if ids != set(await db.scalars(select(Category.id).where(Category.id.in_(ids)))):
        raise HTTPException(422, "Unknown category")
    table = models.interests
    await db.execute(delete(table).where(table.c.user_id == user.id))
    if body.topics:
        await db.execute(
            insert(table),
            [{"user_id": user.id, "topic": name} for name in set(body.topics)],
        )
    if ids:
        await db.execute(
            insert(table), [{"user_id": user.id, "target_id": id} for id in ids]
        )
    return {"ok": True}


@router.delete("/me/preferences")
async def reset(db: DB, user: Actor):
    await serialize(db, user)
    for table in (models.artists, models.hosts, models.interests):
        await db.execute(delete(table).where(table.c.user_id == user.id))
    return {"ok": True}


Kind = Literal["saved", "artists", "institutions"]
edges = {"saved": models.saved, "artists": models.artists, "institutions": models.hosts}


@router.put("/me/{kind}/{id}")
async def add(kind: Kind, id: UUID, db: DB, user: Actor):
    await serialize(db, user)
    stmt = {
        "artists": artists.where(Artist.id == id),
        "institutions": hosts.where(Institution.id == id),
        "saved": select(Event.id).where(Event.id == id, Event.id.in_(visible_ids())),
    }[kind]
    if not await db.scalar(stmt.with_for_update(read=True)):
        raise HTTPException(404, "Unavailable")
    await db.execute(
        insert(edges[kind])
        .values(user_id=user.id, target_id=id)
        .on_conflict_do_nothing()
    )
    return {"ok": True}


@router.delete("/me/{kind}/{id}")
async def remove(kind: Kind, id: UUID, db: DB, user: Actor):
    await serialize(db, user)
    t = edges[kind]
    await db.execute(delete(t).where(t.c.user_id == user.id, t.c.target_id == id))
    return {"ok": True}
