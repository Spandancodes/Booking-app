"""Public reads have an independent projection and never consume management filters."""

from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import settings
from app.db.models import (
    ApprovalRequest,
    Category,
    Event,
    EventCategory,
    Institution,
    Venue,
)

from .schemas import PublicEvent


def visible_ids():
    # Start from visible roots. No descendant can enter through a hidden ancestor.
    published = (
        select(Event.id, Event.parent_event_id)
        .join(ApprovalRequest)
        .join(Institution, Institution.id == Event.institution_id)
        .where(
            Event.visibility == "public",
            Event.program_config["audience"].astext.is_distinct_from("adult_only"),
            Event.status == "published",
            Event.published_at.is_not(None),
            Institution.verification_status == "approved",
            ApprovalRequest.status == "approved",
            ApprovalRequest.event_version == Event.version - 2,
        )
        .cte()
    )
    tree = (
        select(published.c.id)
        .where(published.c.parent_event_id.is_(None))
        .cte(recursive=True)
    )
    return select(
        tree.union(
            select(published.c.id).join(tree, published.c.parent_event_id == tree.c.id)
        ).c.id
    )


async def discovery(db, filters, key=None, parent=None):
    # Keep the production launch closed until safeguarding and consent gates are implemented.
    if settings().app_env == "production":
        return []

    query = (
        select(Event, Institution.name, Venue.name)
        .join(Institution, Institution.id == Event.institution_id)
        .outerjoin(Venue, Venue.id == Event.venue_id)
        .join(ApprovalRequest, ApprovalRequest.event_id == Event.id)
        .where(
            Event.visibility == "public",
            Event.status == "published",
            Event.id.in_(visible_ids()),
            Event.published_at.is_not(None),
            Institution.verification_status == "approved",
            ApprovalRequest.status == "approved",
            ApprovalRequest.event_version == Event.version - 2,
        )
    )
    if parent:
        query = query.where(Event.parent_event_id == parent)
    if key:
        from uuid import UUID

        try:
            identifier = UUID(key[-36:])
        except ValueError:
            raise HTTPException(404, "Event not found") from None
        query = query.where(Event.id == identifier, Event.slug == key[:-37])
        if key[-37:] != "-" + str(identifier):
            return []
    if filters.institution_id:
        query = query.where(Event.institution_id == filters.institution_id)
    if filters.starts_from:
        query = query.where(Event.start_at >= filters.starts_from)
    if filters.starts_before:
        query = query.where(Event.start_at < filters.starts_before)
    if filters.category_id:
        query = query.where(
            Event.id.in_(
                select(EventCategory.event_id).where(
                    EventCategory.category_id == filters.category_id
                )
            )
        )
    rows = (
        await db.execute(
            query.order_by(Event.start_at, Event.id)
            .offset(filters.offset)
            .limit(filters.limit)
        )
    ).all()
    groups = {event.id: [] for event, _, _ in rows}
    if groups:
        for event_id, name in await db.execute(
            select(EventCategory.event_id, Category.name)
            .join(Category)
            .where(EventCategory.event_id.in_(list(groups)))
            .order_by(Category.name)
        ):
            groups[event_id].append(name)
    return [
        PublicEvent(
            key=f"{e.slug}-{e.id}",
            title=e.title,
            institution=host,
            venue=venue,
            categories=groups[e.id],
            event_format=e.event_format,
            start_at=e.start_at,
            end_at=e.end_at,
            short_description=e.short_description,
            description=e.description,
            rules=e.rules,
        )
        for e, host, venue in rows
    ]
