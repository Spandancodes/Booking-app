import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from test_constraints import rejected

from app.db.models import Category, Event, EventCategory, User, Venue
from app.db.session import Session


async def test_event_constraints(client, tenants):
    here, other = tenants["schools"]
    start = datetime.now(UTC)
    async with Session.begin() as db:
        creator = await db.scalar(
            select(User.id).where(User.email == "organizer@example.org")
        )
        category = await db.scalar(select(Category.id))
        venue = Venue(name="Remote", institution_id=other)
        db.add(venue)
    base = {
        "institution_id": here,
        "created_by": creator,
        "title": "Fest",
        "slug": "fest",
        "start_at": start,
        "end_at": start + timedelta(days=1),
    }
    await rejected(Event(**(base | {"end_at": start})), "23514")
    await rejected(Event(**base, venue_id=venue.id), "23503")
    await rejected(Event(**base, minimum_age=18, maximum_age=12), "23514")
    await rejected(Event(**base, registration_mode="team"), "23514")
    await rejected(Event(**base, registration_opens_at=start), "23514")
    await rejected(Event(**base, status="other"), "23514")
    async with Session.begin() as db:
        event = Event(**base)
        db.add(event)
        await db.flush()
        db.add(EventCategory(event_id=event.id, category_id=category))
    await rejected(Event(**base), "23505")
    await rejected(EventCategory(event_id=event.id, category_id=category), "23505")
    await rejected(EventCategory(event_id=event.id, category_id=uuid.uuid4()), "23503")


async def test_event_tree_constraints(client, tenants):
    import pytest
    from sqlalchemy.exc import IntegrityError

    here, other = tenants["schools"]
    start = datetime.now(UTC)
    async with Session.begin() as db:
        creator = await db.scalar(
            select(User.id).where(User.email == "organizer@example.org")
        )
        base = {
            "institution_id": here,
            "created_by": creator,
            "title": "Festival",
            "start_at": start,
            "end_at": start + timedelta(days=1),
        }
        root = Event(**base, slug="root")
        db.add(root)
        await db.flush()
        child = Event(**base, slug="child", parent_event_id=root.id)
        db.add(child)
    await rejected(
        Event(
            **(base | {"institution_id": other}),
            slug="foreign",
            parent_event_id=root.id,
        ),
        "23503",
    )
    await rejected(
        Event(
            **(base | {"start_at": start - timedelta(days=1)}),
            slug="early",
            parent_event_id=root.id,
        ),
        "23514",
    )
    for field, value in [
        ("parent_event_id", root.id),
        ("parent_event_id", child.id),
        ("end_at", start + timedelta(hours=1)),
    ]:
        with pytest.raises(IntegrityError) as error:
            async with Session.begin() as db:
                setattr(await db.get(Event, root.id), field, value)
        assert error.value.orig.sqlstate == "23514"
