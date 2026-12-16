"""Verified event managers and narrow, revocable per-event capabilities."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, Field, HttpUrl, model_validator
from sqlalchemy import select

from app.core.security import now
from app.db.models import Event, Institution, Membership, User, Venue

from . import lifecycle, repository, service
from .configuration import Assignment, Schedule
from .router import DB, Actor
from .schemas import Count, EventInput, EventView, Fields, Page

router = APIRouter(prefix="/events/{event_id}", tags=["Configuration"])
Paging = Annotated[Page, Query()]
ROLES = {
    "media": {"media"},
    "schedule": {"schedules"},
    "coordinator": {"schedules", "media"},
    "lead": {"schedules", "media", "eligibility"},
}


def delegated_rights(role):
    # Never fall back to general organizer rights for an unknown role.
    return ROLES.get(role, set())


async def delegation(db, user, row, *, lock=True):
    query = (
        select(Assignment.organizer_role)
        .join(Membership)
        .where(
            Assignment.event_id == row.id,
            Assignment.revoked_at.is_(None),
            Membership.user_id == user.id,
            Membership.status == "active",
            Membership.institution_id == row.institution_id,
        )
    )
    return await db.scalar(
        query.with_for_update(read=True, of=Membership) if lock else query
    )


async def access(db, user, event_id, operation=None, write=False, version=None):
    # Serialize with revocation BEFORE evaluating the current grant.
    row = await db.scalar(
        select(Event)
        .execution_options(populate_existing=True)
        .join(Institution)
        .where(Event.id == event_id, Institution.verification_status == "approved")
        .with_for_update(of=Event, read=not write)
    )
    if not row:
        raise HTTPException(404, "Event not found")
    owner = await repository.managed_event(db, user, event_id)
    if not owner:
        role = await delegation(db, user, row)
        if not role or (operation and operation not in delegated_rights(role)):
            raise HTTPException(404, "Event not found")
    elif operation == "assign":
        await service.require_host(db, user, row.institution_id, "events.assign")
    if version is not None and (row.status != "draft" or version != row.version):
        raise HTTPException(
            409, "Only the current draft can change. Reload or revise first."
        )
    return row


async def change(db, user, row, action, material=True):
    if material:
        row.version += 1
    service.audit(db, user, "event." + action, row.id)
    await db.flush()


async def nested(db, model, event_id, item):
    obj = await db.get(model, item)
    if not obj or obj.event_id != event_id:
        raise HTTPException(404, "Item not found")
    return obj


@router.get("/sub-events", response_model=list[EventView])
async def children(event_id: UUID, db: DB, user: Actor, page: Paging):
    await service.get_event(db, user, event_id)
    q = (
        (await repository.managed_query(db, user))
        .where(Event.parent_event_id == event_id)
        .order_by(Event.start_at, Event.id)
    )
    return await repository.views(
        db, list(await db.scalars(q.offset(page.offset).limit(page.limit)))
    )


@router.post("/sub-events", response_model=EventView, status_code=201)
async def create_child(event_id: UUID, body: EventInput, db: DB, user: Actor):
    parent = await service.get_event(db, user, event_id, lock=True)
    if (
        parent.status in ("cancelled", "completed")
        or not parent.start_at <= body.start_at < body.end_at <= parent.end_at
    ):
        raise HTTPException(422, "Choose dates within an open parent event")
    return await service.create_event(db, user, parent.institution_id, body, parent.id)


class RoleInput(Fields):
    organizer_role: Literal["lead", "coordinator", "schedule", "media"]


class Assign(RoleInput):
    membership_id: UUID


class Assigned(Assign):
    id: UUID
    revoked_at: AwareDatetime | None


@router.get("/candidates")
async def candidates(
    event_id: UUID, user: Actor, db: DB, q: str = Query(min_length=2, max_length=60)
):
    row = await access(db, user, event_id, "assign")
    return [
        dict(id=m, name=name)
        for m, name in await db.execute(
            select(Membership.id, User.first_name + " " + User.last_name)
            .join(User)
            .where(
                Membership.institution_id == row.institution_id,
                Membership.status == "active",
                User.status == "active",
                User.email_verified_at.is_not(None),
                User.id.notin_([user.id, row.created_by]),
                (User.first_name + " " + User.last_name).icontains(q, autoescape=True),
            )
            .order_by(Membership.id)
            .limit(25)
        )
    ]


@router.get("/organizers", response_model=list[Assigned])
async def organizers(event_id: UUID, user: Actor, db: DB, page: Paging):
    await service.get_event(db, user, event_id)
    return list(
        await db.scalars(
            select(Assignment)
            .where(Assignment.event_id == event_id)
            .order_by(Assignment.created_at.desc())
            .offset(page.offset)
            .limit(page.limit)
        )
    )


async def assign(db, user, event_id, body, item=None):
    row = await access(db, user, event_id, "assign", True)
    if item:
        a = await nested(db, Assignment, event_id, item)
        if a.revoked_at:
            raise HTTPException(409, "Already revoked")
    else:
        a = Assignment(
            event_id=row.id, assigned_by=user.id, membership_id=body.membership_id
        )
        db.add(a)
    if body:
        with db.no_autoflush:
            valid = await db.scalar(
                select(Membership.id)
                .join(User)
                .where(
                    Membership.id == a.membership_id,
                    Membership.institution_id == row.institution_id,
                    Membership.status == "active",
                    User.status == "active",
                    User.email_verified_at.is_not(None),
                    User.id.notin_([user.id, row.created_by]),
                )
                .with_for_update(read=True)
            )
        if not valid:
            raise HTTPException(422, "Choose another active member")
        a.organizer_role = body.organizer_role
    else:
        a.revoked_at = now()
    await change(db, user, row, "assigned" if body else "revoked", False)
    return a


@router.post("/organizers", response_model=Assigned, status_code=201)
async def add(event_id: UUID, body: Assign, user: Actor, db: DB):
    return await assign(db, user, event_id, body)


@router.patch("/organizers/{item}", response_model=Assigned)
async def edit(event_id: UUID, item: UUID, body: RoleInput, user: Actor, db: DB):
    return await assign(db, user, event_id, body, item)


@router.delete("/organizers/{item}", response_model=Assigned)
async def revoke(event_id: UUID, item: UUID, user: Actor, db: DB):
    return await assign(db, user, event_id, None, item)


class SessionFields(Fields):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(None, max_length=2000)
    schedule_type: Literal["physical", "hybrid", "online"] = "physical"
    venue_id: UUID | None = None
    meeting_url: HttpUrl | None = None
    start_at: AwareDatetime
    end_at: AwareDatetime
    display_order: int = Field(0, ge=0, le=100000)
    capacity: Count | None = None
    exclusive_venue_use: bool = False
    status: Literal["active", "cancelled"] = "active"

    @model_validator(mode="after")
    def check(self):
        if (
            self.start_at >= self.end_at
            or (self.schedule_type == "online") != (self.venue_id is None)
            or (self.exclusive_venue_use and not self.venue_id)
        ):
            raise ValueError("Invalid schedule")
        if self.meeting_url and (
            self.meeting_url.scheme != "https"
            or self.schedule_type == "physical"
            or self.meeting_url.username
        ):
            raise ValueError("Unsafe link")
        return self


class Slot(SessionFields):
    version: Count


class SessionView(SessionFields):
    id: UUID


@router.get("/schedules", response_model=list[SessionView])
async def agenda(event_id: UUID, user: Actor, db: DB, page: Paging):
    await access(db, user, event_id, "schedules")
    return list(
        await db.scalars(
            select(Schedule)
            .where(Schedule.event_id == event_id)
            .order_by(Schedule.start_at, Schedule.display_order, Schedule.id)
            .offset(page.offset)
            .limit(page.limit)
        )
    )


async def save_slot(db, user, event_id, body, item=None):
    row = await access(db, user, event_id, "schedules", True, body.version)
    if not row.start_at <= body.start_at < body.end_at <= row.end_at:
        raise HTTPException(422, "Session outside event dates")
    if body.venue_id:
        venue = await db.get(Venue, body.venue_id, with_for_update={"read": True})
        if (
            not venue
            or venue.institution_id != row.institution_id
            or (venue.capacity and (body.capacity or 0) > venue.capacity)
        ):
            raise HTTPException(422, "Invalid venue or capacity")
    from app.modules.artists.models import Performance

    if item and await db.scalar(
        select(Performance.id).where(
            Performance.event_id == event_id, Performance.schedule_id == item
        )
    ):
        raise HTTPException(409, "Unlink performances before changing this session")
    s = (
        await nested(db, Schedule, event_id, item)
        if item
        else Schedule(event_id=row.id)
    )
    for k, v in body.model_dump(exclude={"version"}).items():
        setattr(s, k, v)
    s.meeting_url = str(body.meeting_url) if body.meeting_url else None
    db.add(s)
    await change(db, user, row, "session_saved")
    return s


@router.post("/schedules", response_model=SessionView, status_code=201)
async def create_slot(event_id: UUID, body: Slot, user: Actor, db: DB):
    return await save_slot(db, user, event_id, body)


@router.patch("/schedules/{item}", response_model=SessionView)
async def update_slot(event_id: UUID, item: UUID, body: Slot, user: Actor, db: DB):
    return await save_slot(db, user, event_id, body, item)


@router.delete("/schedules/{item}")
async def delete_slot(
    event_id: UUID,
    item: UUID,
    version: Annotated[int, Query(ge=1)],
    user: Actor,
    db: DB,
):
    row = await access(db, user, event_id, "schedules", True, version)
    from app.modules.artists.models import Performance

    if item and await db.scalar(
        select(Performance.id).where(
            Performance.event_id == event_id, Performance.schedule_id == item
        )
    ):
        raise HTTPException(409, "Unlink performances before changing this session")
    await db.delete(await nested(db, Schedule, event_id, item))
    await change(db, user, row, "session_deleted")
    return {"version": row.version}


@router.get("/configuration")
async def capabilities(event_id: UUID, user: Actor, db: DB):
    row = await access(db, user, event_id)
    manager = bool(await repository.managed_event(db, user, event_id))
    grants = await lifecycle.grants(db, user, row.institution_id)
    rights = (
        {"schedules", "eligibility", "media", "children", "invitations"}
        if manager
        else set(delegated_rights(await delegation(db, user, row)))
    )
    from app.dependencies.auth import is_platform

    if manager and ("events.assign" in grants or await is_platform(db, user)):
        rights.add("assign")
    venues = (
        [
            dict(id=v.id, name=v.name)
            for v in await db.scalars(
                select(Venue)
                .where(Venue.institution_id == row.institution_id)
                .order_by(Venue.name)
            )
        ]
        if "schedules" in rights
        else []
    )
    return dict(
        id=row.id,
        title=row.title,
        start_at=row.start_at,
        end_at=row.end_at,
        status=row.status,
        visibility=row.visibility,
        version=row.version,
        rights=sorted(rights),
        venues=venues,
        parent=row.parent_event_id,
    )


delegated = APIRouter()


@delegated.get("/users/me/assigned-events")
async def assignments(user: Actor, db: DB, page: Paging):
    q = (
        select(Event.id, Event.title, Assignment.organizer_role)
        .select_from(Event)
        .join(Assignment)
        .join(Membership)
        .join(Institution, Institution.id == Event.institution_id)
        .where(
            Assignment.revoked_at.is_(None),
            Membership.user_id == user.id,
            Membership.status == "active",
            Membership.institution_id == Event.institution_id,
            Institution.verification_status == "approved",
        )
        .order_by(Event.start_at, Event.id)
    )
    return [
        dict(id=id, title=t, role=r)
        for id, t, r in await db.execute(q.offset(page.offset).limit(page.limit))
    ]
