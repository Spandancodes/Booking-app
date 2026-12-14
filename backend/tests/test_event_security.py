import asyncio

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from test_tenancy import login

from app.db.models import AuditLog, Category, Event, Membership, User, Venue
from app.db.session import Session
from app.main import app
from tests_support import post

DRAFT = {
    "title": "Campus Fest",
    "start_at": "2030-01-01T09:00:00Z",
    "end_at": "2030-01-01T17:00:00Z",
}


def csrf(client):
    return {"X-CSRF-Token": client.cookies["csrf_token"]}


async def test_event_denied_writes_leave_no_state(client, tenants):
    host, foreign = tenants["schools"]
    path = f"/institutions/{host}/events"
    assert (await post(client, path, DRAFT)).status_code == 401
    await login(client, "student")
    assert (await post(client, path, DRAFT)).status_code == 403
    assert (await post(client, "/categories", {"name": "Fake"})).status_code == 403
    await login(client, "organizer")
    assert (await client.post("/api/v1" + path, json=DRAFT)).status_code == 403
    assert (
        await post(client, f"/institutions/{foreign}/events", DRAFT)
    ).status_code == 403
    assert (
        await post(client, f"/institutions/{host}/venues", {"name": "Room"})
    ).status_code == 403
    for field in (
        "status",
        "created_by",
        "institution_id",
        "organizers",
        "parent_event_id",
        "published_at",
        "role",
    ):
        assert (
            await post(client, path, DRAFT | {field: "published"})
        ).status_code == 422
    async with Session() as db:
        for model in (AuditLog, Event, Venue):
            assert not await db.scalar(select(model))
        assert not await db.scalar(select(Category).where(Category.name == "Fake"))


@pytest.mark.parametrize("actor", ["organizer", "other_admin", "student"])
async def test_non_owner_cannot_see_or_change_drafts(client, tenants, actor):
    host = tenants["schools"][0]
    await login(client, "admin")
    created = await post(
        client, f"/institutions/{host}/events", DRAFT | {"visibility": "public"}
    )
    assert created.status_code == 201
    item = "/api/v1/events/" + created.json()["id"]
    await post(client, "/auth/logout")
    assert (await client.get(item)).status_code == 401
    await login(client, actor)
    assert (await client.get(item)).status_code == 404
    assert (await client.get("/api/v1/events/mine")).json() == []
    assert (
        await client.put(
            item, json=DRAFT | {"version": 1, "title": "Changed"}, headers=csrf(client)
        )
    ).status_code == 404
    assert (
        await client.delete(item + "?version=1", headers=csrf(client))
    ).status_code == 404
    async with Session() as db:
        row = await db.scalar(select(Event))
        assert (row.title, row.version, row.status) == ("Campus Fest", 1, "draft")
        assert list(await db.scalars(select(AuditLog.action))) == ["event.created"]


async def test_creator_loses_access_on_revocation(client, tenants):
    host = tenants["schools"][0]
    await login(client, "organizer")
    event = (await post(client, f"/institutions/{host}/events", DRAFT)).json()
    item = "/api/v1/events/" + event["id"]
    assert (await client.get(item)).status_code == 200
    assert (
        await client.put(
            item,
            json=DRAFT | {"version": 1, "status": "approved"},
            headers=csrf(client),
        )
    ).status_code == 422
    async with Session.begin() as db:
        m = await db.scalar(
            select(Membership).join(User).where(User.email == "organizer@example.org")
        )
        m.status = "revoked"
    assert (await client.get(item)).status_code == 404
    assert (await client.get("/api/v1/events/mine")).json() == []
    assert (
        await client.put(item, json=DRAFT | {"version": 1}, headers=csrf(client))
    ).status_code == 404
    async with Session() as db:
        row = await db.scalar(select(Event))
        assert (row.version, row.status) == (1, "draft")


async def test_concurrent_event_updates(client, tenants, monkeypatch):
    from app.modules.events import repository

    await login(client, "organizer")
    response = await post(
        client, f"/institutions/{tenants['schools'][0]}/events", DRAFT
    )
    item = "/api/v1/events/" + response.json()["id"]
    barrier = asyncio.Barrier(2)
    original = repository.managed_event

    async def synchronize(*args, **kwargs):
        await asyncio.wait_for(barrier.wait(), 10)
        return await original(*args, **kwargs)

    monkeypatch.setattr(repository, "managed_event", synchronize)

    async def replace(title):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            cookies=dict(client.cookies),
        ) as other:
            return await other.put(
                item, json=DRAFT | {"version": 1, "title": title}, headers=csrf(client)
            )

    results = await asyncio.gather(replace("First"), replace("Second"))
    assert sorted(r.status_code for r in results) == [200, 409]
    winner = next(r.json()["title"] for r in results if r.status_code == 200)
    async with Session() as db:
        row = await db.scalar(select(Event))
        assert (row.title, row.version) == (winner, 2)
        assert (
            await db.scalar(
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.action == "event.updated")
            )
            == 1
        )
