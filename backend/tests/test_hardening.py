"""Exercise service boundaries via the same authenticated HTTP dependency graph."""
from uuid import UUID

from sqlalchemy import select
from test_configuration import make, publish, login, post, transition, hall, slot
from test_access_rules import issued
from app.db.models import Event, Invitation, User, AuditLog, Schedule
from app.db.session import Session
from app.main import app


async def test_smtp_rollback_and_retry(client, tenants):
    key, _ = await make(client, tenants, visibility="invitation_only")
    await publish(client, key)
    url = f"/events/{key}/invitations"
    app.state.test_smtp.side_effect = OSError("private transport detail")
    r = await post(client, url, dict(email="student@example.org"))
    assert r.status_code == 503 and "private" not in r.text
    async with Session() as db:
        assert not await db.scalar(select(Invitation.id))
        assert not await db.scalar(select(AuditLog.id).where(AuditLog.action=="event.invited"))
    app.state.test_smtp.side_effect = None
    assert (await post(client, url, dict(email="student@example.org"))).status_code == 201


async def test_suspended_session_cannot_redeem(client, tenants):
    _, item, body = await issued(client, tenants)
    await login(client, "student")
    async with Session.begin() as db:
        (await db.scalar(select(User).where(User.email=="student@example.org"))).status="suspended"
    assert (await post(client,"/invitations/accept",body)).status_code == 401
    async with Session() as db:
        assert not (await db.get(Invitation,UUID(item))).accepted_at


async def test_parent_withdrawal_blocks_valid_invitation(client, tenants):
    parent, data = await make(client, tenants)
    child = (await post(client,f"/events/{parent}/sub-events",data | dict(title="Final",visibility="invitation_only"))).json()["id"]
    await publish(client, parent)
    await publish(client, child)
    assert (await post(client,f"/events/{child}/invitations",dict(email="student@example.org"))).status_code==201
    secret=app.state.test_smtp.call_args.args[0].get_content().split("#token=")[1].split()[0]
    await transition(client,parent,"revise",4)
    await login(client,"student")
    assert (await post(client,"/invitations/accept",dict(token=secret))).status_code==404
    async with Session() as db:
        assert not (await db.scalar(select(Invitation))).accepted_at


async def test_venue_change_cannot_shrink_active_session(client, tenants):
    from test_event_security import csrf
    key, data = await make(client,tenants)
    venue=await hall(tenants)
    assert (await post(client,f"/events/{key}/schedules",slot(data,venue)|dict(capacity=20))).status_code==201
    await login(client,"admin")
    url=f"/api/v1/institutions/{tenants['schools'][0]}/venues/{venue}"
    assert (await client.put(url,headers=csrf(client),json=dict(name="Hall",capacity=10))).status_code==409
    async with Session() as db:
        assert (await db.scalar(select(Schedule))).capacity==20
        assert (await db.get(Event, UUID(key))).version==2
