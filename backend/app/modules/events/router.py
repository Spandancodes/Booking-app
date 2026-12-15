from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ApprovalRequest,
    Category,
    Event,
    EventCategory,
    Institution,
    User,
    Venue,
)
from app.db.session import session
from app.dependencies.auth import is_platform, platform, verified

from . import lifecycle, public, repository, service
from .schemas import (
    Cancel,
    CategoryInput,
    CategoryView,
    Command,
    Decision,
    EventFilters,
    EventInput,
    EventReplace,
    EventView,
    HostView,
    Page,
    PublicEvent,
    PublicFilters,
    Reject,
    ReviewView,
    VenueInput,
    VenueView,
    WorkspaceView,
)

router = APIRouter(tags=["Events"])
DB = Annotated[AsyncSession, Depends(session, scope="function")]
Actor = Annotated[User, Depends(verified)]
Admin = Annotated[User, Depends(platform)]


@router.get("/categories", response_model=list[CategoryView])
async def categories(db: DB, page: Annotated[Page, Query()]):
    return (
        await db.scalars(
            select(Category)
            .order_by(Category.name, Category.id)
            .offset(page.offset)
            .limit(page.limit)
        )
    ).all()


@router.post("/categories", response_model=CategoryView, status_code=201)
async def create_category(body: CategoryInput, user: Admin, db: DB):
    return await service.change_category(db, user, body)


@router.put("/categories/{category_id}", response_model=CategoryView)
async def replace_category(category_id: UUID, body: CategoryInput, user: Admin, db: DB):
    return await service.change_category(db, user, body, category_id)


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(category_id: UUID, user: Admin, db: DB):
    await service.change_category(db, user, None, category_id)
    return Response(status_code=204)


@router.get("/institutions/{institution_id}/venues", response_model=list[VenueView])
async def venues(
    institution_id: UUID, page: Annotated[Page, Query()], user: Actor, db: DB
):
    await service.require_host(db, user, institution_id, "events.create")
    return (
        await db.scalars(
            select(Venue)
            .where(Venue.institution_id == institution_id)
            .order_by(Venue.name, Venue.id)
            .offset(page.offset)
            .limit(page.limit)
        )
    ).all()


@router.post(
    "/institutions/{institution_id}/venues", response_model=VenueView, status_code=201
)
async def create_venue(institution_id: UUID, body: VenueInput, user: Actor, db: DB):
    return await service.change_venue(db, user, institution_id, body)


@router.put(
    "/institutions/{institution_id}/venues/{venue_id}", response_model=VenueView
)
async def replace_venue(
    institution_id: UUID, venue_id: UUID, body: VenueInput, user: Actor, db: DB
):
    return await service.change_venue(db, user, institution_id, body, venue_id)


@router.delete("/institutions/{institution_id}/venues/{venue_id}", status_code=204)
async def delete_venue(institution_id: UUID, venue_id: UUID, user: Actor, db: DB):
    await service.change_venue(db, user, institution_id, None, venue_id)
    return Response(status_code=204)


@router.post(
    "/institutions/{institution_id}/events", response_model=EventView, status_code=201
)
async def create_event(institution_id: UUID, body: EventInput, user: Actor, db: DB):
    return await service.create_event(db, user, institution_id, body)


@router.get("/events", response_model=list[EventView])
async def management_events(
    filters: Annotated[EventFilters, Query()], user: Actor, db: DB
):
    return await repository.list_events(db, user, filters)


@router.get("/users/me/organized-events", response_model=list[EventView])
@router.get("/events/mine", response_model=list[EventView])
async def my_events(filters: Annotated[EventFilters, Query()], user: Actor, db: DB):
    return await repository.list_events(db, user, filters, mine=True)


@router.get("/events/{event_id}", response_model=EventView)
async def event_detail(event_id: UUID, user: Actor, db: DB):
    row = await service.get_event(db, user, event_id)
    return (await repository.views(db, [row]))[0]


@router.put("/events/{event_id}", response_model=EventView)
async def replace_event(event_id: UUID, body: EventReplace, user: Actor, db: DB):
    return await service.replace_event(db, user, event_id, body)


@router.delete("/events/{event_id}", status_code=204)
async def delete_event(
    event_id: UUID, version: Annotated[int, Query(ge=1)], user: Actor, db: DB
):
    await service.delete_event(db, user, event_id, version)
    return Response(status_code=204)


@router.post("/events/{event_id}/submit", response_model=EventView)
async def submit(event_id: UUID, body: Command, user: Actor, db: DB):
    row = await lifecycle.transition(db, user, event_id, "submit", body)
    return (await repository.views(db, [row]))[0]


@router.post("/events/{event_id}/approve", response_model=EventView)
async def approve(event_id: UUID, body: Decision, user: Actor, db: DB):
    row = await lifecycle.transition(db, user, event_id, "approve", body)
    return (await repository.views(db, [row]))[0]


@router.post("/events/{event_id}/reject", response_model=EventView)
async def reject(event_id: UUID, body: Reject, user: Actor, db: DB):
    row = await lifecycle.transition(db, user, event_id, "reject", body)
    return (await repository.views(db, [row]))[0]


@router.post("/events/{event_id}/publish", response_model=EventView)
async def publish(event_id: UUID, body: Command, user: Actor, db: DB):
    row = await lifecycle.transition(db, user, event_id, "publish", body)
    return (await repository.views(db, [row]))[0]


@router.post("/events/{event_id}/revise", response_model=EventView)
async def revise(event_id: UUID, body: Command, user: Actor, db: DB):
    row = await lifecycle.transition(db, user, event_id, "revise", body)
    return (await repository.views(db, [row]))[0]


@router.post("/events/{event_id}/cancel", response_model=EventView)
async def cancel(event_id: UUID, body: Cancel, user: Actor, db: DB):
    row = await lifecycle.transition(db, user, event_id, "cancel", body)
    return (await repository.views(db, [row]))[0]


@router.post("/events/{event_id}/complete", response_model=EventView)
async def complete(event_id: UUID, body: Command, user: Actor, db: DB):
    row = await lifecycle.transition(db, user, event_id, "complete", body)
    return (await repository.views(db, [row]))[0]


@router.get("/events/{event_id}/approval-history", response_model=list[ReviewView])
async def history(event_id: UUID, page: Annotated[Page, Query()], user: Actor, db: DB):
    await service.get_event(db, user, event_id)
    return (
        await db.scalars(
            select(ApprovalRequest)
            .where(ApprovalRequest.event_id == event_id)
            .order_by(ApprovalRequest.event_version.desc())
            .offset(page.offset)
            .limit(page.limit)
        )
    ).all()


@router.get("/events/{event_id}/workspace", response_model=WorkspaceView)
async def workspace(event_id: UUID, user: Actor, db: DB):
    row = await service.get_event(db, user, event_id)
    review = await lifecycle.latest(db, event_id)
    host = await db.get(Institution, row.institution_id)
    venue = await db.get(Venue, row.venue_id) if row.venue_id else None
    names = list(
        await db.scalars(
            select(Category.name)
            .join(EventCategory)
            .where(EventCategory.event_id == row.id)
            .order_by(Category.name)
        )
    )
    return {
        "event": (await repository.views(db, [row]))[0],
        "actions": await lifecycle.actions(db, user, row, review),
        "institution": host.name,
        "categories": names,
        "venue": VenueView.model_validate(venue) if venue else None,
    }


@router.get("/users/me/event-hosts", response_model=list[HostView])
async def event_hosts(user: Actor, db: DB, review: bool = False):
    query = select(Institution).where(Institution.verification_status == "approved")
    if not await is_platform(db, user):
        query = query.where(
            Institution.id.in_(
                repository.permitted_hosts(
                    user.id, "events.approve" if review else "events.create"
                )
            )
        )
    return [
        {"id": row.id, "name": row.name}
        for row in await db.scalars(query.order_by(Institution.name, Institution.id))
    ]


@router.get(
    "/institutions/{institution_id}/event-approvals", response_model=list[EventView]
)
async def queue(
    institution_id: UUID, page: Annotated[Page, Query()], user: Actor, db: DB
):
    await service.require_host(db, user, institution_id, "events.approve")
    query = (
        select(Event)
        .join(ApprovalRequest)
        .where(
            Event.institution_id == institution_id,
            Event.status == "pending_approval",
            ApprovalRequest.status == "pending",
            ApprovalRequest.event_version == Event.version,
        )
        .order_by(ApprovalRequest.submitted_at, Event.id)
    )
    return await repository.views(
        db, (await db.scalars(query.offset(page.offset).limit(page.limit))).all()
    )


@router.get("/public/events", response_model=list[PublicEvent])
async def public_events(filters: Annotated[PublicFilters, Query()], db: DB):
    return await public.discovery(db, filters)


@router.get("/public/events/{key}", response_model=PublicEvent)
async def public_detail(key: str, db: DB):
    rows = await public.discovery(db, PublicFilters(), key)
    if not rows:
        raise HTTPException(404, "Event not found")
    return rows[0]
