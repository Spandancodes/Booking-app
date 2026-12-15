import asyncio
import re
from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from test_configuration import act, csrf, login, make, post, publish, transition

from app.core.security import digest, now
from app.db.models import Event, Invitation
from app.db.session import Session
from app.main import app


async def issued(client, tenants):
    id, _ = await make(client, tenants, visibility="invitation_only")
    await publish(client, id)
    url = f"/events/{id}/invitations"
    r = await post(client, url, dict(email="student@example.org"))
    assert r.status_code == 201
    token = re.search(
        r"#token=(\S+)", app.state.test_smtp.call_args.args[0].get_content()
    )[1]
    assert token not in r.text and "token_hash" not in r.text
    async with Session() as db:
        assert (await db.scalar(select(Invitation))).token_hash == digest(token)
    return id, r.json()["id"], dict(token=token)


async def test_concurrent_invitation_acceptance(client, tenants):
    id, item, body = await issued(client, tenants)
    accept = "/invitations/accept"
    await login(client, "other_student")
    assert (await post(client, accept, body)).status_code == 404
    await login(client, "student")
    path = "/api/v1/events/" + id + "/audience"
    assert (await client.get(path)).status_code == 404
    assert sorted(
        r.status_code
        for r in await asyncio.gather(
            post(client, accept, body), post(client, accept, body)
        )
    ) == [200, 404]
    assert (await client.get(path)).status_code == 200
    assert (await post(client, accept, body)).status_code == 404
    assert (
        await post(client, f"/events/{id}/invitations", dict(email="admin@example.org"))
    ).status_code == 404
    await login(client, "organizer")
    assert (
        await post(client, f"/events/{id}/invitations/{item}/revoke")
    ).status_code == 200
    await login(client, "student")
    assert (await client.get(path)).status_code == 404
    async with Session() as db:
        i = await db.get(Invitation, UUID(item))
        assert i.revoked_at and i.accepted_at


async def test_expired_invite(client, tenants):
    id, item, body = await issued(client, tenants)
    async with Session.begin() as db:
        i = await db.get(Invitation, UUID(item))
        i.created_at = now() - timedelta(days=2)
        i.expires_at = now() - timedelta(days=1)
    await login(client, "student")
    assert (await post(client, "/invitations/accept", body)).status_code == 404
    async with Session() as db:
        assert not (await db.get(Invitation, UUID(item))).accepted_at


async def test_eligibility_inheritance(client, tenants):
    id, body = await make(client, tenants, minimum_age=14)
    c = (
        await post(
            client,
            f"/events/{id}/sub-events",
            body | dict(title="Final", minimum_age=None),
        )
    ).json()["id"]
    url = f"/api/v1/events/{id}/allowed-institutions"
    assert (
        await client.put(
            url,
            json=dict(version=1, restricted=True, institutions=[]),
            headers=csrf(client),
        )
    ).status_code == 200
    await publish(client, id, 2)
    await publish(client, c)
    await login(client, "student")
    result = (await client.get(f"/api/v1/events/{c}/eligibility/me")).json()
    assert (
        result["outcome"] == "ineligible"
        and "institution" in result["reasons"]
        and "age_unknown" in result["reasons"]
    )
    assert set(result) == {"outcome", "reasons"}


async def test_concurrent_eligibility_publication(client, tenants):
    id, _ = await make(client, tenants)
    await transition(client, id, "submit", 1)
    await login(client, "admin")
    await transition(client, id, "approve", 2)
    a, b = await asyncio.gather(
        act(client, id, "publish", 3),
        client.put(
            "/api/v1/events/" + id + "/eligibility",
            json=dict(version=3, grades=["8"]),
            headers=csrf(client),
        ),
    )
    assert (a.status_code, b.status_code) == (200, 409)
    async with Session() as db:
        from app.db.models import Eligibility

        assert not await db.get(Eligibility, UUID(id))
        assert (await db.get(Event, UUID(id))).status == "published"


async def test_stale_agenda_digest(client, tenants):
    from test_configuration import hall, slot

    from app.db.models import Schedule

    id, body = await make(client, tenants)
    assert (
        await post(client, f"/events/{id}/schedules", slot(body, await hall(tenants)))
    ).status_code == 201
    await transition(client, id, "submit", 2)
    await login(client, "admin")
    await transition(client, id, "approve", 3)
    # Simulate out-of-band data drift without an optimistic version bump.
    async with Session.begin() as db:
        (await db.scalar(select(Schedule))).title = "Changed"
    assert (await act(client, id, "publish", 4)).status_code == 409
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).status == "approved"


async def test_private_ancestor_blocks_invitations(client, tenants):
    p, body = await make(client, tenants, visibility="private")
    id = (
        await post(
            client,
            f"/events/{p}/sub-events",
            body | dict(title="Hidden", visibility="invitation_only"),
        )
    ).json()["id"]
    await publish(client, p)
    await publish(client, id)
    assert (
        await post(
            client, f"/events/{id}/invitations", dict(email="student@example.org")
        )
    ).status_code == 404
    async with Session() as db:
        assert not await db.scalar(select(Invitation.id))


async def test_revoked_before_use(client, tenants):
    id, item, body = await issued(client, tenants)
    assert (
        await post(client, f"/events/{id}/invitations/{item}/revoke")
    ).status_code == 200
    await login(client, "student")
    for candidate in [body, dict(token="invalid")]:
        assert (await post(client, "/invitations/accept", candidate)).status_code == 404
    async with Session() as db:
        assert not (await db.get(Invitation, UUID(item))).accepted_at
