"""The event is the write boundary. One artist row serializes bookings across hosts."""

from uuid import UUID
from typing import Literal, Annotated
from fastapi import APIRouter, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import Field, model_validator
from sqlalchemy import select, or_
from app.db.models import Event, Venue, Schedule
from app.core.security import now
from app.modules.events.public import visible_ids
from app.modules.events.agenda import DB, Actor, change, nested, Paging
from app.modules.events.service import locked_draft, get_event
from app.modules.events.schemas import Fields, Count
from .models import Artist, Billing, Stage, Performance
from .router import Name, project, public

router = APIRouter(tags=["Program"])
Order = Annotated[int, Field(ge=0, le=10000)]


class Command(Fields):
    version: Count


class Bill(Command):
    billing_role: Literal[
        "headliner", "support", "opening", "guest", "resident", "host", "emcee", "other"
    ]
    billing_order: Order
    announcement_status: Literal["draft", "confirmed", "announced", "withdrawn"]


class Add(Bill):
    artist_id: UUID


class Room(Command):
    name: Name
    venue_id: UUID
    capacity: Count | None = None
    display_order: Order = 0


class SetTime(Command):
    event_artist_id: UUID
    schedule_id: UUID
    stage_id: UUID | None = None
    performance_type: Literal[
        "dj_set", "live", "opening", "guest", "collaboration", "other"
    ]


# Display labels are also the allowlist. Unknown attributes cannot sneak through a generic update.
FIELDS = {
    "general": [],
    "entertainment": ["Show format", "Entry requirements"],
    "mun": ["Committees", "Agenda", "Rules of procedure"],
    "hackathon": ["Tracks", "Submission format", "Judging criteria"],
    "sports": ["Discipline", "Match format", "Equipment"],
    "marathon": ["Distance (km)", "Route", "Cutoff (minutes)"],
    "academic": ["Subject", "Assessment format", "Permitted materials"],
    "excursion": [
        "Destination",
        "Transport",
        "Supervision plan",
        "Return arrangements",
    ],
}


class Details(Command):
    kind: str
    audience: Literal[
        "standard", "all_ages", "age_restricted", "supervised", "adult_only"
    ]
    details: dict[str, Annotated[str, Field(min_length=1, max_length=500)]]

    @model_validator(mode="after")
    def validate_keys(self):
        if self.kind not in FIELDS or set(self.details) != set(FIELDS[self.kind]):
            raise ValueError("Incomplete program")
        if self.kind == "marathon":
            if (
                not 0 < float(self.details["Distance (km)"]) <= 1000
                or not 0 < int(self.details["Cutoff (minutes)"]) <= 10080
            ):
                raise ValueError("Invalid course")
        return self


def audience_policy(event, policy):
    if (
        (policy == "all_ages" and (event.minimum_age or event.maximum_age is not None))
        or (policy == "age_restricted" and not event.minimum_age)
        or (
            policy == "adult_only"
            and event.maximum_age is not None
            and event.maximum_age < 18
        )
    ):
        raise HTTPException(422, "Check age limits in the event editor")


@router.put("/events/{id}/program")
async def configure(id: UUID, body: Details, db: DB, user: Actor):
    e = await locked_draft(db, user, id, body.version)
    audience_policy(e, body.audience)
    e.program_config = body.model_dump(exclude={"version"})
    await change(db, user, e, "program")
    return dict(version=e.version)


async def rows(db, model, id):
    return (
        await db.scalars(select(model).where(model.event_id == id).order_by(model.id))
    ).all()


def expose(obj):
    return jsonable_encoder(
        {
            c.name: getattr(obj, c.name)
            for c in obj.__table__.columns
            if c.name not in {"created_at", "updated_at", "assigned_by"}
        }
    )


async def material(db, e, validate):
    result = {}
    if e.program_config:
        if validate:
            audience_policy(e, e.program_config["audience"])
        result["config"] = e.program_config
    for model, key in [
        (Billing, "artists"),
        (Stage, "stages"),
        (Performance, "performances"),
    ]:
        items = await rows(db, model, e.id)
        if items:
            result[key] = [expose(i) for i in items]
        if validate and model == Billing:
            ids = {i.artist_id for i in items if i.announcement_status != "withdrawn"}
            if ids and ids != set(
                await db.scalars(
                    select(Artist.id)
                    .where(Artist.id.in_(ids), Artist.status == "verified")
                    .order_by(Artist.id)
                    .with_for_update(read=True)
                )
            ):
                raise HTTPException(409, "Remove or withdraw unverified artists")
    return result


@router.get("/events/{id}/program")
async def workspace(id: UUID, user: Actor, db: DB):
    e = await get_event(db, user, id)
    return dict(
        version=e.version,
        status=e.status,
        fields=FIELDS,
        **await material(db, e, False),
    )


Resource = Literal["artists", "performances", "stages"]
models = {"artists": Billing, "performances": Performance, "stages": Stage}


@router.get("/events/{id}/artists")
async def artists(id: UUID, user: Actor, db: DB, page: Paging):
    await get_event(db, user, id)
    return [
        expose(a)
        for a in await db.scalars(
            select(Billing)
            .where(Billing.event_id == id)
            .order_by(Billing.billing_order, Billing.id)
            .offset(page.offset)
            .limit(page.limit)
        )
    ]


@router.get("/events/{id}/stages")
async def stages(id: UUID, user: Actor, db: DB, page: Paging):
    await get_event(db, user, id)
    return [
        expose(a)
        for a in await db.scalars(
            select(Stage)
            .where(Stage.event_id == id)
            .order_by(Stage.display_order, Stage.id)
            .offset(page.offset)
            .limit(page.limit)
        )
    ]


@router.get("/events/{id}/performances")
async def performances(id: UUID, user: Actor, db: DB, page: Paging):
    await get_event(db, user, id)
    return [
        expose(a)
        for a in await db.scalars(
            select(Performance)
            .join(Schedule, Schedule.id == Performance.schedule_id)
            .where(Performance.event_id == id)
            .order_by(Schedule.start_at, Performance.id)
            .offset(page.offset)
            .limit(page.limit)
        )
    ]


async def persist(db, user, e, obj, body):
    for k, v in body.model_dump(exclude={"version"}).items():
        setattr(obj, k, v)
    db.add(obj)
    await change(db, user, e, obj.__tablename__ + ".saved")
    return expose(obj)


@router.post("/events/{id}/artists", status_code=201)
async def book(id: UUID, body: Add, user: Actor, db: DB):
    e = await locked_draft(db, user, id, body.version)
    artist = await db.get(Artist, body.artist_id, with_for_update={"read": True})
    if not artist or artist.status != "verified":
        raise HTTPException(422, "Choose a verified performer")
    tags = (await project(db, [artist]))[0]["genres"]
    snapshot = dict(
        name=artist.name, slug=artist.slug, genres=[g["name"] for g in tags]
    )
    return await persist(
        db, user, e, Billing(event_id=id, assigned_by=user.id, snapshot=snapshot), body
    )


@router.patch("/events/{id}/artists/{item}")
async def bill(id: UUID, item: UUID, body: Bill, user: Actor, db: DB):
    e = await locked_draft(db, user, id, body.version)
    b = await nested(db, Billing, id, item)
    if body.announcement_status in ("withdrawn", "draft") and await db.scalar(
        select(Performance.id).where(Performance.event_artist_id == item)
    ):
        raise HTTPException(409, "Remove performance links first")
    return await persist(db, user, e, b, body)


async def save_stage(id, body, user, db, item=None):
    e = await locked_draft(db, user, id, body.version)
    stage = await nested(db, Stage, id, item) if item else Stage(event_id=id)
    v = await db.get(Venue, body.venue_id, with_for_update={"read": True})
    if (
        not v
        or v.institution_id != e.institution_id
        or (v.capacity and (body.capacity or 0) > v.capacity)
    ):
        raise HTTPException(422, "Invalid venue or stage capacity")
    if (
        item
        and (stage.venue_id != v.id or stage.capacity != body.capacity)
        and await db.scalar(select(Performance.id).where(Performance.stage_id == item))
    ):
        raise HTTPException(409, "Unlink scheduled sets first")
    return await persist(db, user, e, stage, body)


@router.post("/events/{id}/stages", status_code=201)
async def stage(id: UUID, body: Room, db: DB, user: Actor):
    return await save_stage(id, body, user, db)


@router.patch("/events/{id}/stages/{item}")
async def move(id: UUID, item: UUID, body: Room, db: DB, user: Actor):
    return await save_stage(id, body, user, db, item)


async def allocate(id, body, user, db, item=None):
    e = await locked_draft(db, user, id, body.version)
    p = await nested(db, Performance, id, item) if item else Performance(event_id=id)
    s = await nested(db, Schedule, id, body.schedule_id)
    b = await nested(db, Billing, id, body.event_artist_id)
    stage = await nested(db, Stage, id, body.stage_id) if body.stage_id else None
    if s.status != "active" or b.announcement_status not in ("announced", "confirmed"):
        raise HTTPException(422, "Choose an active session and confirmed artist")
    if stage and (
        stage.venue_id != s.venue_id
        or (stage.capacity and (s.capacity or 0) > stage.capacity)
    ):
        raise HTTPException(422, "Stage and session venue or capacity mismatch")
    # READ COMMITTED takes a fresh snapshot for the conflict query after the artist lock.
    artist = await db.get(Artist, b.artist_id, with_for_update=True)
    if artist.status != "verified":
        raise HTTPException(409, "Artist unavailable")
    q = (
        select(Performance.id)
        .join(Schedule, Schedule.id == Performance.schedule_id)
        .join(Billing, Billing.id == Performance.event_artist_id)
        .where(Performance.id != item, Schedule.status == "active")
    )
    if await db.scalar(
        q.where(
            Schedule.id == s.id, Performance.stage_id.is_distinct_from(body.stage_id)
        )
    ):
        raise HTTPException(409, "Collaborators must share a stage")
    resource = Billing.artist_id == artist.id
    if stage:
        resource = or_(resource, Performance.stage_id == stage.id)
    if await db.scalar(
        q.where(
            Schedule.id != s.id,
            Schedule.start_at < s.end_at,
            Schedule.end_at > s.start_at,
            resource,
        )
    ):
        raise HTTPException(409, "Artist or stage already scheduled")
    return await persist(db, user, e, p, body)


@router.post("/events/{id}/performances", status_code=201)
async def perform(id: UUID, body: SetTime, user: Actor, db: DB):
    return await allocate(id, body, user, db)


@router.patch("/events/{id}/performances/{item}")
async def reschedule(id: UUID, item: UUID, body: SetTime, user: Actor, db: DB):
    return await allocate(id, body, user, db, item)


@router.delete("/events/{id}/{resource}/{item}")
async def remove(
    id: UUID, resource: Resource, item: UUID, version: int, user: Actor, db: DB
):
    e = await locked_draft(db, user, id, version)
    obj = await nested(db, models[resource], id, item)
    if resource == "artists" and await db.scalar(
        select(Performance.id).where(Performance.event_artist_id == item)
    ):
        raise HTTPException(409, "Unlink performances first")
    await db.delete(obj)
    await change(db, user, e, resource + ".removed")
    return dict(version=e.version)


async def audience(db, e):
    config = e.program_config
    if config.get("kind") == "excursion":
        # Approval of an itinerary does not authorize publishing transport or supervision details.
        config = {**config, "details": {}}
    data = dict(config=config, lineup=[], sets=[])
    links = {}
    for b in await db.scalars(
        select(Billing)
        .join(Artist)
        .where(
            Billing.event_id == e.id,
            Artist.status == "verified",
            Billing.announcement_status == "announced",
        )
        .order_by(Billing.billing_order, Billing.id)
    ):
        links[b.id] = b.snapshot["name"]
        data["lineup"].append(dict(**b.snapshot, role=b.billing_role))
    for p, s, name in await db.execute(
        select(Performance, Schedule, Stage.name)
        .join(Schedule, Schedule.id == Performance.schedule_id)
        .outerjoin(Stage, Stage.id == Performance.stage_id)
        .where(Performance.event_id == e.id, Schedule.status == "active")
        .order_by(Schedule.start_at, Stage.display_order, Performance.id)
    ):
        if p.event_artist_id in links:
            data["sets"].append(
                dict(
                    artist=links[p.event_artist_id],
                    stage=name,
                    start_at=s.start_at,
                    end_at=s.end_at,
                    kind=p.performance_type,
                )
            )
    return data


@router.get("/artists/{id}/events")
@router.get("/artists/{id}/performances")
async def upcoming(id: UUID, db: DB, page: Paging):
    await public(db, Artist.id == id)
    q = (
        select(Event, Schedule, Stage.name)
        .select_from(Billing)
        .join(Event, Event.id == Billing.event_id)
        .outerjoin(Performance, Performance.event_artist_id == Billing.id)
        .outerjoin(Schedule, Schedule.id == Performance.schedule_id)
        .outerjoin(Stage, Stage.id == Performance.stage_id)
        .where(
            Event.id.in_(visible_ids()),
            Event.end_at > now(),
            Billing.announcement_status == "announced",
            Billing.artist_id == id,
            or_(
                Schedule.id.is_(None),
                (Schedule.status == "active") & (Schedule.end_at > now()),
            ),
        )
        .order_by(Event.start_at, Event.id, Schedule.start_at, Performance.id)
        .offset(page.offset)
        .limit(page.limit)
    )
    return [
        dict(
            title=e.title,
            key=e.slug + "-" + str(e.id),
            start_at=s.start_at if s else e.start_at,
            stage=name,
        )
        for e, s, name in await db.execute(q)
    ]
