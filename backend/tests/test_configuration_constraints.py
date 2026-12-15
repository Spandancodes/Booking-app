from datetime import datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from test_configuration import hall, make, slot

from app.db.session import Session
from app.modules.events.configuration import Assignment, Schedule


async def test_assignment_and_session_constraints(client, tenants):
    id, body = await make(client, tenants)

    async def check(row, code):
        with pytest.raises(IntegrityError) as err:
            async with Session.begin() as db:
                db.add(row)
        assert err.value.orig.sqlstate == code

    a = dict(
        event_id=UUID(id),
        assigned_by=None,
        membership_id=tenants["student"],
        organizer_role="lead",
    )
    from app.db.models import Event

    async with Session() as db:
        a["assigned_by"] = (await db.get(Event, UUID(id))).created_by
    for key in ("membership_id", "event_id"):
        await check(Assignment(**(a | {key: uuid4()})), "23503")
    async with Session.begin() as db:
        db.add(Assignment(**a))
    await check(Assignment(**a), "23505")
    v = await hall(tenants)
    s = slot(body, v)
    args = dict(
        event_id=UUID(id),
        venue_id=UUID(v),
        start_at=datetime.fromisoformat(s["start_at"]),
        end_at=datetime.fromisoformat(s["end_at"]),
        schedule_type="physical",
        exclusive_venue_use=True,
        display_order=0,
        title="Talk",
        status="active",
    )
    await check(Schedule(**(args | dict(end_at=args["start_at"]))), "23514")
    async with Session.begin() as db:
        db.add(Schedule(**args))
    await check(Schedule(**args), "23P01")


async def test_allowed_and_invitation_constraints(client, tenants):
    from datetime import timedelta

    from app.core.security import now
    from app.db.models import Allowed, Event, Invitation

    id, _ = await make(client, tenants)
    async with Session.begin() as db:
        e = await db.get(Event, UUID(id))
        db.add(Allowed(event_id=e.id, institution_id=e.institution_id))
    with pytest.raises(IntegrityError) as err:
        async with Session.begin() as db:
            db.add(Allowed(event_id=e.id, institution_id=e.institution_id))
    assert err.value.orig.sqlstate == "23505"
    with pytest.raises(IntegrityError) as err:
        async with Session.begin() as db:
            db.add(
                Invitation(
                    event_id=e.id,
                    invited_by=e.created_by,
                    invited_user_id=e.created_by,
                    token_hash="f" * 64,
                    expires_at=now() - timedelta(days=1),
                )
            )
    assert err.value.orig.sqlstate == "23514"
