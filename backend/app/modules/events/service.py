"""All writes share the caller's transaction, including audit and junction rows."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AuditLog,
    Category,
    Event,
    EventCategory,
    Institution,
    User,
    Venue,
)
from app.dependencies.auth import authorize, is_platform

from . import repository as repo
from .policy import can_edit, slugify
from .schemas import CategoryInput, EventInput, EventReplace, VenueInput


def audit(db: AsyncSession, user: User, action: str, resource_id: UUID):
    db.add(AuditLog(actor_id=user.id, action=action, resource_id=resource_id))


async def require_host(db, user, host, permission):
    await authorize(db, user, host, permission)
    approved = await db.scalar(
        select(Institution.id).where(
            Institution.id == host, Institution.verification_status == "approved"
        )
    )
    if not approved:
        raise HTTPException(404, "Institution not found")


async def event_values(db, host, body: EventInput, existing=None):
    if body.venue_id:
        venue = await db.scalar(
            select(Venue)
            .where(Venue.id == body.venue_id, Venue.institution_id == host)
            .with_for_update(read=True)
        )
        if not venue:
            raise HTTPException(422, "Invalid venue")
        if venue.capacity and body.capacity and body.capacity > venue.capacity:
            raise HTTPException(422, "Event exceeds venue capacity")
    if body.category_ids:
        found = set(
            await db.scalars(
                select(Category.id).where(Category.id.in_(body.category_ids))
            )
        )
        if found != set(body.category_ids):
            raise HTTPException(422, "Invalid categories")
    values = body.model_dump(exclude={"category_ids", "version"})
    values["slug"] = body.slug or (existing.slug if existing else slugify(body.title))
    return values


async def create_event(db, user, host: UUID, body: EventInput, parent=None):
    await require_host(db, user, host, "events.create")
    values = await event_values(db, host, body)
    row = Event(
        institution_id=host, parent_event_id=parent, created_by=user.id, **values
    )
    db.add(row)
    await db.flush()
    await repo.replace_categories(db, row.id, body.category_ids)
    audit(db, user, "event.created", row.id)
    return (await repo.views(db, [row]))[0]


async def get_event(db, user, event_id, *, lock=False):
    row = await repo.managed_event(db, user, event_id, lock=lock)
    if row is None:
        raise HTTPException(404, "Event not found")
    return row


async def locked_draft(db, user, event_id, version):
    row = await get_event(db, user, event_id, lock=True)
    owner = row.created_by == user.id
    manager = not owner and (
        await is_platform(db, user)
        or await db.scalar(
            select(
                Institution.id.in_(repo.permitted_hosts(user.id, "institution.manage"))
            ).where(Institution.id == row.institution_id)
        )
    )
    if not can_edit(row.status, owner=owner, manager=manager):
        raise HTTPException(409, "Only drafts can be modified")
    if row.version != version:
        raise HTTPException(409, "Event changed. Reload before editing.")
    return row


async def replace_event(db, user, event_id: UUID, body: EventReplace):
    row = await locked_draft(db, user, event_id, body.version)
    from .configuration import Schedule

    if await db.scalar(
        select(Schedule.id).where(
            Schedule.event_id == row.id,
            (Schedule.start_at < body.start_at) | (Schedule.end_at > body.end_at),
        )
    ):
        raise HTTPException(409, "Move sessions inside the proposed dates first")
    for key, value in (await event_values(db, row.institution_id, body, row)).items():
        setattr(row, key, value)
    row.version += 1
    await repo.replace_categories(db, row.id, body.category_ids)
    audit(db, user, "event.updated", row.id)
    await db.flush()
    await db.refresh(row)
    return (await repo.views(db, [row]))[0]


async def delete_event(db, user, event_id, version):
    row = await locked_draft(db, user, event_id, version)
    audit(db, user, "event.deleted", row.id)
    await db.delete(row)
    await db.flush()


async def change_category(db, user, body: CategoryInput | None, category_id=None):
    if not await repo.category_manager(db, user):
        raise HTTPException(403, "Permission denied")
    if category_id:
        row = await db.get(Category, category_id, with_for_update=True)
        if not row:
            raise HTTPException(404, "Category not found")
    else:
        row = Category()
        db.add(row)
    if body is None:
        await db.delete(row)
        audit(db, user, "category.deleted", row.id)
        await db.flush()
        return
    if category_id and await db.scalar(
        select(Event.id)
        .join(EventCategory)
        .where(
            EventCategory.category_id == row.id,
            Event.status.in_(["pending_approval", "approved", "published"]),
        )
        .limit(1)
    ):
        raise HTTPException(409, "Revise affected events before changing this category")
    row.name = body.name
    row.slug = body.slug or row.slug or slugify(body.name)
    row.parent_id = body.parent_id
    await db.flush()
    audit(db, user, "category.updated" if category_id else "category.created", row.id)
    return row


async def change_venue(db, user, host, body: VenueInput | None, venue_id=None):
    await require_host(db, user, host, "venues.manage")
    if venue_id:
        row = await db.scalar(
            select(Venue)
            .where(Venue.institution_id == host, Venue.id == venue_id)
            .with_for_update()
        )
        if not row:
            raise HTTPException(404, "Venue not found")
    else:
        row = Venue(institution_id=host)
        db.add(row)
    if body is None:
        await db.delete(row)
        audit(db, user, "venue.deleted", row.id)
        await db.flush()
        return
    from .configuration import Schedule

    from app.modules.artists.models import Stage

    if venue_id and await db.scalar(select(Stage.id).where(Stage.venue_id == venue_id)):
        raise HTTPException(409, "Remove affected stages before changing the venue")
    if venue_id and await db.scalar(
        select(Schedule.id)
        .join(Event)
        .where(
            Schedule.venue_id == venue_id,
            (Event.status.in_(["pending_approval", "approved", "published"]))
            | (Schedule.capacity > (body.capacity or 2147483647)),
        )
    ):
        raise HTTPException(409, "Venue used by a protected or larger session")
    if venue_id and await db.scalar(
        select(Event.id)
        .where(
            Event.venue_id == venue_id,
            Event.status.in_(["pending_approval", "approved", "published"]),
        )
        .limit(1)
    ):
        raise HTTPException(409, "Revise affected events before changing this venue")
    if (
        venue_id
        and body.capacity
        and await db.scalar(
            select(Event.id)
            .where(Event.venue_id == venue_id, Event.capacity > body.capacity)
            .limit(1)
        )
    ):
        raise HTTPException(409, "Existing event exceeds proposed capacity")
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    await db.flush()
    audit(db, user, "venue.updated" if venue_id else "venue.created", row.id)
    return row
