"""A transition owns no commit. The request transaction includes the audit and review."""

import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select

from app.core.security import now
from app.db.models import (
    ApprovalRequest,
    Category,
    EventCategory,
    Membership,
    MembershipRole,
    Permission,
    RolePermission,
    Venue,
)
from app.dependencies.auth import is_platform

from . import service
from .policy import (
    COMMANDS,
    allowed_actions,
    can_transition,
    matches_approval,
    missing_fields,
)
from .schemas import EventInput


async def grants(db, user, host):
    if await is_platform(db, user):
        return {permission for _, permission in COMMANDS.values()}
    return set(
        await db.scalars(
            select(Permission.name)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(MembershipRole, MembershipRole.role_id == RolePermission.role_id)
            .join(Membership, Membership.id == MembershipRole.membership_id)
            .where(
                Membership.user_id == user.id,
                Membership.status == "active",
                Membership.institution_id == host,
            )
        )
    )


async def latest(db, event_id, lock=False):
    query = (
        select(ApprovalRequest)
        .where(ApprovalRequest.event_id == event_id)
        .order_by(ApprovalRequest.event_version.desc())
        .limit(1)
    )
    return await db.scalar(query.with_for_update() if lock else query)


async def actions(db, user, row, review):
    independent = (
        row.created_by != user.id
        and review is not None
        and review.requested_by != user.id
    )
    return allowed_actions(
        row.status,
        await grants(db, user, row.institution_id),
        independent,
        row.end_at <= now(),
    )


async def fingerprint(db, row, *, validate):
    # The review covers material fields, taxonomy names and venue details. Lock
    # referenced rows so they cannot change between comparison and commit.
    categories = (
        await db.scalars(
            select(Category)
            .join(EventCategory)
            .where(EventCategory.event_id == row.id)
            .order_by(Category.id)
            .with_for_update(read=True, of=Category)
        )
    ).all()
    venue = (
        await db.get(Venue, row.venue_id, with_for_update={"read": True})
        if row.venue_id
        else None
    )
    if validate:
        missing = missing_fields(row, categories, now())
        if missing:
            raise HTTPException(422, "Required for review: " + ", ".join(missing))
        if row.parent_event_id:
            raise HTTPException(409, "Sub-events are not open for publication")
    data = EventInput.model_validate(row).model_dump(mode="json")
    data["categories"] = [(str(c.id), c.name, c.slug) for c in categories]
    data["venue"] = (
        [venue.name, venue.address, venue.latitude, venue.longitude, venue.capacity]
        if venue
        else None
    )
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


async def transition(db, user, event_id, command, body):
    row = await service.get_event(db, user, event_id, lock=True)
    target, permission = COMMANDS[command]
    if row.version != body.version:
        raise HTTPException(409, "Version conflict. Reload before continuing.")
    if not can_transition(row.status, target):
        raise HTTPException(409, "Action unavailable in the current state")
    review = await latest(db, row.id, lock=True)
    if command not in await actions(db, user, row, review):
        if command == "complete" and permission in await grants(
            db, user, row.institution_id
        ):
            raise HTTPException(409, "The event has not ended")
        raise HTTPException(403, "Permission denied")
    if command == "submit":
        digest = await fingerprint(db, row, validate=True)
        db.add(
            ApprovalRequest(
                event_id=row.id,
                requested_by=user.id,
                event_version=row.version + 1,
                content_hash=digest,
            )
        )
    elif command in {"approve", "reject"}:
        if (
            not review
            or review.status != "pending"
            or review.event_version != row.version
            or review.content_hash != await fingerprint(db, row, validate=False)
        ):
            raise HTTPException(409, "Submitted version has changed")
        review.reviewed_by = user.id
        review.reviewed_at = now()
        review.status = target
        review.remarks = body.remarks
        if command == "reject":
            review.rejection_reason = body.rejection_reason
    elif command == "publish":
        if not matches_approval(
            review, row.version, await fingerprint(db, row, validate=True)
        ):
            raise HTTPException(409, "Approval does not cover this version")
        row.published_at = now()
    elif command == "revise":
        row.published_at = None
    elif command == "cancel":
        row.cancelled_at = now()
        row.cancellation_reason = body.cancellation_reason
    row.status = target
    row.version += 1
    service.audit(db, user, "event." + command, row.id)
    await db.flush()
    await db.refresh(row)
    return row
