"""Each concurrent HTTP call opens its own request transaction."""

import asyncio
from datetime import datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import func, select
from test_event_security import csrf
from test_lifecycle import act, make, transition
from test_tenancy import login

from app.db.models import Event, Membership, Venue
from app.db.session import Session
from app.modules.events.configuration import Assignment, Schedule
from tests_support import post


async def hall(tenants, name="Hall"):
    async with Session.begin() as db:
        v = Venue(institution_id=tenants["schools"][0], name=name, capacity=30)
        db.add(v)
    return str(v.id)


def slot(body, v, minutes=0):
    start = datetime.fromisoformat(body["start_at"]) + timedelta(minutes=minutes)
    return dict(
        title="Keynote",
        venue_id=v,
        start_at=start.isoformat(),
        end_at=(start + timedelta(minutes=20)).isoformat(),
        exclusive_venue_use=True,
        version=1,
    )


@pytest.mark.parametrize("mode", ["overlap", "adjacent", "different"])
async def test_concurrent_allocation(client, tenants, mode):
    a, body = await make(client, tenants)
    b, _ = await make(client, tenants, **(body | dict(title="Next")))
    v = await hall(tenants)
    w = await hall(tenants, "Annex") if mode == "different" else v
    first, second = await asyncio.gather(
        post(client, f"/events/{a}/schedules", slot(body, v)),
        post(
            client,
            f"/events/{b}/schedules",
            slot(body, w, 20 if mode == "adjacent" else 10),
        ),
    )
    expected = [201, 409] if mode == "overlap" else [201, 201]
    assert sorted([first.status_code, second.status_code]) == expected
    async with Session() as db:
        assert await db.scalar(
            select(func.count()).select_from(Schedule)
        ) == expected.count(201)


async def test_delegation(client, tenants):
    id, body = await make(client, tenants)
    url = f"/events/{id}/organizers"
    data = dict(membership_id=str(tenants["student"]), organizer_role="schedule")
    assert (await post(client, url, data)).status_code == 403
    await login(client, "admin")
    assert (await post(client, url, data)).status_code == 422
    async with Session.begin() as db:
        (await db.get(Membership, tenants["student"])).status = "active"
    item = (await post(client, url, data)).json()
    await login(client, "student")
    assert (await post(client, url, data)).status_code in (403, 404)
    assert (await act(client, id, "submit", 1)).status_code == 404
    s = slot(body, await hall(tenants))
    assert (await post(client, f"/events/{id}/schedules", s)).status_code == 201
    await login(client, "admin")
    assert (
        await client.delete("/api/v1" + url + "/" + item["id"], headers=csrf(client))
    ).status_code == 200
    await login(client, "student")
    assert (
        await post(client, f"/events/{id}/schedules", s | {"version": 2})
    ).status_code == 404
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).version == 2
        assert (await db.get(Assignment, UUID(item["id"]))).revoked_at


async def test_concurrent_assignment(client, tenants):
    id, _ = await make(client, tenants)
    await login(client, "admin")
    async with Session.begin() as db:
        (await db.get(Membership, tenants["student"])).status = "active"

    async def add():
        return await post(
            client,
            f"/events/{id}/organizers",
            dict(membership_id=str(tenants["student"]), organizer_role="media"),
        )

    assert sorted(r.status_code for r in await asyncio.gather(add(), add())) == [
        201,
        409,
    ]
    async with Session() as db:
        assert await db.scalar(select(func.count()).select_from(Assignment)) == 1


async def publish(client, id, v=1):
    await transition(client, id, "submit", v)
    await login(client, "admin")
    await transition(client, id, "approve", v + 1)
    await login(client, "organizer")
    await transition(client, id, "publish", v + 2)


async def test_ancestor_publication(client, tenants):
    p, body = await make(client, tenants)
    c = await post(client, f"/events/{p}/sub-events", body | {"title": "Child"})
    assert c.status_code == 201
    child = c.json()["id"]
    await publish(client, child)
    url = "/api/v1/public/events/child-" + child
    assert (await client.get(url)).status_code == 404
    await publish(client, p)
    assert (await client.get(url)).status_code == 200
    # The parent's program must use the very same visibility gate as the direct URL.
    program = (await client.get(f"/api/v1/public/events/{p}/program")).json()
    assert [c["title"] for c in program["children"]] == ["Child"]
    await transition(client, p, "cancel", 4, cancellation_reason="Storm")
    assert (await client.get(url)).status_code == 404
    async with Session() as db:
        assert (await db.get(Event, UUID(child))).status == "published"


async def test_schedule_boundaries_and_scope(client, tenants):
    id, body = await make(client, tenants)
    other, _ = await make(client, tenants, title="Other")
    s = slot(body, await hall(tenants))
    url = f"/events/{id}/schedules"
    for changes in [
        dict(capacity=31),
        dict(end_at=body["start_at"]),
        dict(
            start_at=(
                datetime.fromisoformat(body["start_at"]) - timedelta(days=1)
            ).isoformat()
        ),
    ]:
        assert (await post(client, url, s | changes)).status_code == 422
    item = (await post(client, url, s)).json()["id"]
    assert (
        await client.delete(
            f"/api/v1/events/{other}/schedules/{item}?version=1", headers=csrf(client)
        )
    ).status_code == 404
    await login(client, "other_admin")
    assert (await post(client, url, s | dict(version=2))).status_code == 404
    await login(client, "organizer")
    assert (
        await client.patch(
            "/api/v1" + url + "/" + item,
            json=s | dict(status="cancelled", version=2),
            headers=csrf(client),
        )
    ).status_code == 200
    assert (await post(client, url, s | dict(version=3))).status_code == 201
    assert (
        await client.delete(
            "/api/v1" + url + "/" + item + "?version=4", headers=csrf(client)
        )
    ).status_code == 200
    async with Session() as db:
        assert not await db.get(Schedule, UUID(item))
        assert (await db.get(Event, UUID(id))).version == 5


async def test_concurrent_hierarchy_cycle(client, tenants):
    from sqlalchemy.exc import IntegrityError

    a, body = await make(client, tenants)
    b, _ = await make(client, tenants, **(body | dict(title="Other")))

    async def move(x, y):
        try:
            async with Session.begin() as db:
                (await db.get(Event, UUID(x))).parent_event_id = UUID(y)
            return "ok"
        except IntegrityError as exc:
            return exc.orig.sqlstate

    assert sorted(await asyncio.gather(move(a, b), move(b, a))) == ["23514", "ok"]
    async with Session() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(Event)
                .where(Event.parent_event_id.is_not(None))
            )
            == 1
        )


async def test_concurrent_assignment_revocation(client, tenants):
    from httpx import ASGITransport, AsyncClient

    from app.main import app

    id, body = await make(client, tenants)
    await login(client, "admin")
    async with Session.begin() as db:
        (await db.get(Membership, tenants["student"])).status = "active"
    url = f"/events/{id}/organizers"
    item = (
        await post(
            client,
            url,
            dict(membership_id=str(tenants["student"]), organizer_role="schedule"),
        )
    ).json()
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as second:
        await login(second, "student")
        s = slot(body, await hall(tenants))
        path = f"/events/{id}/schedules"
        revoke, write = await asyncio.gather(
            client.delete("/api/v1" + url + "/" + item["id"], headers=csrf(client)),
            post(second, path, s),
        )
        assert revoke.status_code == 200 and write.status_code in (201, 404)
        assert (await post(second, path, s)).status_code == 404
    async with Session() as db:
        assert (await db.get(Assignment, UUID(item["id"]))).revoked_at
        assert await db.scalar(select(func.count()).select_from(Schedule)) == int(
            write.status_code == 201
        )


async def test_concurrent_session_review(client, tenants):
    id, body = await make(client, tenants)
    await transition(client, id, "submit", 1)
    await login(client, "admin")
    review, write = await asyncio.gather(
        act(client, id, "approve", 2),
        post(
            client,
            f"/events/{id}/schedules",
            slot(body, await hall(tenants)) | dict(version=2),
        ),
    )
    assert (review.status_code, write.status_code) == (200, 409)
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).status == "approved"
        assert not await db.scalar(select(Schedule.id))


async def test_concurrent_child_edit_during_parent_review(client, tenants):
    parent, body = await make(client, tenants)
    child = (
        await post(client, f"/events/{parent}/sub-events", body | dict(title="Child"))
    ).json()["id"]
    await transition(client, parent, "submit", 1)
    await login(client, "admin")
    review, edit = await asyncio.gather(
        act(client, parent, "approve", 2),
        client.put(
            "/api/v1/events/" + child,
            json=body | dict(version=1, title="Updated child"),
            headers=csrf(client),
        ),
    )
    assert (review.status_code, edit.status_code) == (200, 200)
    async with Session() as db:
        assert (await db.get(Event, UUID(parent))).status == "approved"
        c = await db.get(Event, UUID(child))
        assert (c.status, c.version, c.title) == ("draft", 2, "Updated child")


async def test_membership_revocation_removes_specialist(client, tenants):
    id, body = await make(client, tenants)
    await login(client, "admin")
    async with Session.begin() as db:
        (await db.get(Membership, tenants["student"])).status = "active"
    url = f"/events/{id}/organizers"
    item = (
        await post(
            client,
            url,
            dict(membership_id=str(tenants["student"]), organizer_role="lead"),
        )
    ).json()
    response = await client.patch(
        "/api/v1" + url + "/" + item["id"],
        json={"organizer_role": "schedule"},
        headers=csrf(client),
    )
    assert response.json()["organizer_role"] == "schedule"
    await login(client, "student")
    path = f"/api/v1/events/{id}"
    assert (await client.get(path + "/configuration")).json()["rights"] == ["schedules"]
    assert (await client.get(path + "/eligibility")).status_code == 404
    async with Session.begin() as db:
        (await db.get(Membership, tenants["student"])).status = "revoked"
    assert (await client.get(path + "/configuration")).status_code == 404
    assert (
        await post(client, f"/events/{id}/schedules", slot(body, await hall(tenants)))
    ).status_code == 404
    async with Session() as db:
        assert not await db.scalar(select(Schedule.id))
        assert (await db.get(Event, UUID(id))).version == 1
