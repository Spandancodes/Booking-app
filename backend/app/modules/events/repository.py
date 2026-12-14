"""Bounded queries. Apply scope before pagination so hidden rows never occupy a page."""

from uuid import UUID

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Event,
    EventCategory,
    Institution,
    Membership,
    MembershipRole,
    Permission,
    PlatformUserRole,
    RolePermission,
    User,
)
from app.dependencies.auth import is_platform

from .schemas import EventView


def permitted_hosts(user_id: UUID, permission: str):
    return (
        select(Membership.institution_id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .join(RolePermission, RolePermission.role_id == MembershipRole.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(
            Membership.user_id == user_id,
            Membership.status == "active",
            Permission.name == permission,
        )
    )


async def category_manager(db: AsyncSession, user: User) -> bool:
    return bool(
        await db.scalar(
            select(PlatformUserRole.user_id)
            .join(RolePermission, RolePermission.role_id == PlatformUserRole.role_id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                PlatformUserRole.user_id == user.id,
                Permission.name == "categories.manage",
            )
        )
    )


async def managed_query(db: AsyncSession, user: User):
    query = (
        select(Event)
        .join(Institution, Institution.id == Event.institution_id)
        .where(Institution.verification_status == "approved")
    )
    if await is_platform(db, user):
        return query
    return query.where(
        Event.institution_id.in_(permitted_hosts(user.id, "events.edit")),
        or_(
            Event.created_by == user.id,
            Event.institution_id.in_(permitted_hosts(user.id, "institution.manage")),
        ),
    )


async def managed_event(db: AsyncSession, user: User, event_id: UUID, *, lock=False):
    query = (await managed_query(db, user)).where(Event.id == event_id)
    if lock:
        query = query.with_for_update(of=Event)
    return await db.scalar(query)


async def list_events(db: AsyncSession, user: User, filters, *, mine=False):
    query = await managed_query(db, user)
    if mine:
        query = query.where(Event.created_by == user.id)
    if filters.institution_id:
        query = query.where(Event.institution_id == filters.institution_id)
    if filters.category_id:
        query = query.where(
            Event.id.in_(
                select(EventCategory.event_id).where(
                    EventCategory.category_id == filters.category_id
                )
            )
        )
    if filters.status:
        query = query.where(Event.status == filters.status)
    if filters.visibility:
        query = query.where(Event.visibility == filters.visibility)
    if filters.starts_from:
        query = query.where(Event.start_at >= filters.starts_from)
    if filters.starts_before:
        query = query.where(Event.start_at < filters.starts_before)
    rows = (
        await db.scalars(
            query.order_by(Event.start_at, Event.id)
            .offset(filters.offset)
            .limit(filters.limit)
        )
    ).all()
    return await views(db, rows)


async def views(db: AsyncSession, rows):
    if not rows:
        return []
    grouped = {row.id: [] for row in rows}
    pairs = await db.execute(
        select(EventCategory.event_id, EventCategory.category_id)
        .where(EventCategory.event_id.in_(list(grouped)))
        .order_by(EventCategory.category_id)
    )
    for event_id, category_id in pairs:
        grouped[event_id].append(category_id)
    return [
        EventView.model_validate(row).model_copy(
            update={"category_ids": grouped[row.id]}
        )
        for row in rows
    ]


async def replace_categories(
    db: AsyncSession, event_id: UUID, category_ids: list[UUID]
):
    await db.execute(delete(EventCategory).where(EventCategory.event_id == event_id))
    db.add_all(
        EventCategory(event_id=event_id, category_id=value) for value in category_ids
    )
