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
    from .configuration import Assignment

    independent = (
        not await db.scalar(
            select(Assignment.id)
            .join(Membership)
            .where(Assignment.event_id == row.id, Membership.user_id == user.id)
        )
        and row.created_by != user.id
        and review is not None
        and review.requested_by != user.id
    )
    return allowed_actions(
        row.status,
        await grants(db, user, row.institution_id),
        independent,
        row.end_at <= now(),
    )


def canonical_hash(data):
    # Keep the original JSON separators to preserve accepted 0003 reviews.
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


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

    data = EventInput.model_validate(row).model_dump(mode="json")
    from .configuration import Schedule

    if row.parent_event_id:
        data["parent"] = str(row.parent_event_id)
    slots = list(
        await db.scalars(
            select(Schedule).where(Schedule.event_id == row.id).order_by(Schedule.id)
        )
    )
    if slots:
        data["sessions"] = [
            {
                c.name: (
                    None if getattr(s, c.name) is None else str(getattr(s, c.name))
                )
                for c in Schedule.__table__.columns
                if c.name not in ("created_at", "updated_at")
            }
            for s in slots
        ]
        data["rooms"] = [
            (str(v.id), v.name, v.address, v.latitude, v.longitude, v.capacity)
            for v in await db.scalars(
                select(Venue)
                .where(Venue.id.in_([s.venue_id for s in slots]))
                .order_by(Venue.id)
                .with_for_update(read=True)
            )
        ]
    from .participation import policy

    rules = await policy(db, row.id)
    if rules:
        data["eligibility"] = rules
    from .configuration import Media

    assets = list(
        await db.scalars(
            select(Media).where(Media.event_id == row.id).order_by(Media.id)
        )
    )
    if assets:
        if validate:
            # Row locks serialize replacements. A matching metadata hash alone
            # cannot prove that a reviewed file is still available.
            from starlette.concurrency import run_in_threadpool
            from . import media

            try:
                for asset in assets:
                    await run_in_threadpool(
                        media.store.read, asset.storage_key, asset.checksum
                    )
            except OSError:
                raise HTTPException(503, "Reviewed media unavailable") from None
        data["media"] = [
            (str(m.id), m.media_type, m.content_type, m.checksum, m.display_order)
            for m in assets
        ]
    data["categories"] = [(str(c.id), c.name, c.slug) for c in categories]
    data["venue"] = (
        [venue.name, venue.address, venue.latitude, venue.longitude, venue.capacity]
        if venue
        else None
    )
    from app.modules.artists.program import material

    extra = await material(db, row, validate)
    if extra:
        data["program"] = extra
    return canonical_hash(data)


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
