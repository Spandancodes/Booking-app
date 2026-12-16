from uuid import UUID, uuid4

from sqlalchemy import select
from test_event_security import DRAFT, csrf
from test_tenancy import login

from app.db.models import AuditLog, Event, EventCategory, Institution, User
from app.db.session import Session
from tests_support import post


async def test_draft_crud_and_filters(client, tenants):
    host = tenants["schools"][0]
    url = f"/institutions/{host}/events"
    assert (await client.get("/api/v1/events")).status_code == 401
    categories = (await client.get("/api/v1/categories?limit=100")).json()
    assert len(categories) == 36
    a, b = [c["id"] for c in categories[:2]]
    await login(client, "organizer")
    body = DRAFT | {"category_ids": [a, b], "short_description": "Arts day"}
    created = await post(client, url, body)
    assert created.status_code == 201
    data = created.json()
    assert (data["version"], data["slug"], data["status"]) == (
        1,
        "campus-fest",
        "draft",
    )
    assert set(data["category_ids"]) == {a, b}
    assert (await post(client, url, body)).status_code == 409
    assert (
        await post(
            client, url, DRAFT | {"title": "Other", "start_at": "2030-01-01T10:00:00Z"}
        )
    ).status_code == 201
    result = await client.get(
        "/api/v1/events/mine",
        params={
            "category_id": a,
            "status": "draft",
            "visibility": "private",
            "institution_id": str(host),
            "starts_from": DRAFT["start_at"],
            "starts_before": "2030-01-01T10:00:00Z",
        },
    )
    assert result.json() == [data]
    assert (await client.get("/api/v1/events?limit=1&offset=1")).json()[0][
        "title"
    ] == "Other"
    for query in (
        "visibility=public",
        "status=published",
        f"institution_id={tenants['schools'][1]}",
        "starts_before=2029-01-01T00:00:00Z",
        f"category_id={uuid4()}",
    ):
        assert (await client.get("/api/v1/events?" + query)).json() == []
    assert (await client.get("/api/v1/events?limit=101")).status_code == 422
    item = "/api/v1/events/" + data["id"]
    assert (await client.get(item)).json() == data
    edit = body | {"version": 1, "title": "Revised", "category_ids": [b]}
    for invalid in [[a, a], [str(uuid4())]]:
        assert (
            await client.put(
                item, json=edit | {"category_ids": invalid}, headers=csrf(client)
            )
        ).status_code == 422
    assert (await client.get(item)).json() == data
    await login(client, "admin")
    assert (await client.get("/api/v1/events/mine")).json() == []
    updated = await client.put(item, json=edit, headers=csrf(client))
    assert updated.status_code == 200
    assert updated.json()["version"] == 2 and updated.json()["category_ids"] == [b]
    assert updated.json()["slug"] == data["slug"]
    assert (
        await client.delete(item + "?version=1", headers=csrf(client))
    ).status_code == 409
    event_id = UUID(data["id"])
    async with Session() as db:
        row = await db.get(Event, event_id)
        assert row.created_by == await db.scalar(
            select(User.id).where(User.email == "organizer@example.org")
        )
        assert (row.title, row.version) == ("Revised", 2)
        assert list(
            await db.scalars(
                select(EventCategory.category_id).where(
                    EventCategory.event_id == event_id
                )
            )
        ) == [UUID(b)]
    assert (
        await client.delete(item + "?version=2", headers=csrf(client))
    ).status_code == 204
    async with Session() as db:
        assert await db.get(Event, event_id) is None
        assert not await db.scalar(
            select(EventCategory).where(EventCategory.event_id == event_id)
        )
        assert set(
            await db.scalars(
                select(AuditLog.action).where(AuditLog.resource_id == event_id)
            )
        ) == {"event.created", "event.updated", "event.deleted"}


async def test_category_tree_crud(client, tenants):
    await login(client, "admin")
    assert (await post(client, "/categories", {"name": "Robotics"})).status_code == 403
    await login(client, "platform")
    root = await post(client, "/categories", {"name": "Robotics"})
    assert root.status_code == 201
    first = root.json()["id"]
    child = await post(client, "/categories", {"name": "Bots", "parent_id": first})
    assert child.status_code == 201
    second = child.json()["id"]
    path = "/api/v1/categories/"
    assert (
        await client.put(
            path + first,
            json={"name": "Loop", "parent_id": second},
            headers=csrf(client),
        )
    ).status_code == 409
    assert (await client.delete(path + first, headers=csrf(client))).status_code == 409
    assert (
        await client.put(
            path + second, json={"name": "Autonomous bots"}, headers=csrf(client)
        )
    ).status_code == 200
    for value in (first, second):
        assert (
            await client.delete(path + value, headers=csrf(client))
        ).status_code == 204
    assert len((await client.get(path.rstrip("/")+"?limit=100")).json()) == 36


async def test_venue_ownership_and_capacity(client, tenants):
    host, foreign = tenants["schools"]
    path = f"/institutions/{host}/venues"
    venue = {
        "name": "Auditorium",
        "capacity": 50,
        "latitude": 12.8,
        "longitude": 77.6,
        "address": "Private hall",
    }
    await login(client, "admin")
    created = await post(client, path, venue)
    assert created.status_code == 201
    value = created.json()["id"]
    item = "/api/v1" + path + "/" + value
    assert (
        await client.put(item, json=venue | {"name": "Main Hall"}, headers=csrf(client))
    ).status_code == 200
    await login(client, "other_admin")
    assert (await client.get("/api/v1" + path)).status_code == 403
    assert (await client.delete(item, headers=csrf(client))).status_code == 403
    assert (
        await post(
            client, f"/institutions/{foreign}/events", DRAFT | {"venue_id": value}
        )
    ).status_code == 422
    await login(client, "organizer")
    assert (await client.get("/api/v1" + path)).json()[0]["name"] == "Main Hall"
    url = f"/institutions/{host}/events"
    assert (
        await post(client, url, DRAFT | {"venue_id": value, "capacity": 51})
    ).status_code == 422
    event = await post(client, url, DRAFT | {"venue_id": value, "capacity": 50})
    assert event.status_code == 201
    await login(client, "admin")
    assert (
        await client.put(item, json=venue | {"capacity": 49}, headers=csrf(client))
    ).status_code == 409
    assert (await client.delete(item, headers=csrf(client))).status_code == 409
    assert (
        await client.delete(
            "/api/v1/events/" + event.json()["id"] + "?version=1", headers=csrf(client)
        )
    ).status_code == 204
    assert (await client.delete(item, headers=csrf(client))).status_code == 204


async def test_non_draft_and_unapproved_host(client, tenants):
    host = tenants["schools"][0]
    await login(client, "organizer")
    url = f"/institutions/{host}/events"
    event = (await post(client, url, DRAFT)).json()
    item = "/api/v1/events/" + event["id"]
    async with Session.begin() as db:
        (await db.get(Event, UUID(event["id"]))).status = "pending_approval"
    assert (
        await client.put(item, json=DRAFT | {"version": 1}, headers=csrf(client))
    ).status_code == 409
    assert (
        await client.delete(item + "?version=1", headers=csrf(client))
    ).status_code == 409
    async with Session.begin() as db:
        assert (await db.get(Event, UUID(event["id"]))).status == "pending_approval"
        (await db.get(Institution, host)).verification_status = "rejected"
    assert (await post(client, url, DRAFT)).status_code == 404
    assert (await client.get(item)).status_code == 404
    assert (await client.get("/api/v1/events/mine")).json() == []
