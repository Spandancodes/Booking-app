"""Run every command through the authenticated API, then check committed facts."""

import asyncio
from datetime import timedelta
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from test_event_security import csrf
from test_tenancy import login

from app.core.security import now
from app.db.models import ApprovalRequest, AuditLog, Event
from app.db.session import Session
from app.main import app
from tests_support import post


async def make(client, tenants, actor="organizer", **options):
    await login(client, actor)
    category = (await client.get("/api/v1/categories")).json()[0]["id"]
    start = now() + timedelta(days=5)
    body = {
        "title": "Winter Fest",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(),
        "visibility": "public",
        "event_format": "online",
        "short_description": "Program",
        "description": "Debate day",
        "category_ids": [category],
    } | options
    result = await post(client, f"/institutions/{tenants['schools'][0]}/events", body)
    assert result.status_code == 201
    return result.json()["id"], body


async def act(client, id, action, v, **fields):
    return await post(client, f"/events/{id}/{action}", dict(version=v, **fields))


async def transition(client, id, action, v, **fields):
    response = await act(client, id, action, v, **fields)
    assert response.status_code == 200
    assert response.json()["version"] == v + 1
    return response.json()


async def approve(client, id):
    await transition(client, id, "submit", 1)
    await login(client, "admin")
    await transition(client, id, "approve", 2, remarks="Internal remarks")
    await login(client, "organizer")


async def test_approval_cycle(client, tenants):
    id, body = await make(client, tenants)
    assert (await act(client, id, "publish", 1)).status_code == 409
    await transition(client, id, "submit", 1)
    await login(client, "admin")
    queue = await client.get(
        f"/api/v1/institutions/{tenants['schools'][0]}/event-approvals"
    )
    assert [row["id"] for row in queue.json()] == [id]
    assert (await act(client, id, "reject", 2, rejection_reason=" ")).status_code == 422
    await transition(client, id, "reject", 2, rejection_reason="Add details")
    await login(client, "organizer")
    await transition(client, id, "revise", 3)
    assert (
        await client.put(
            "/api/v1/events/" + id,
            json=body | {"version": 4, "description": "Updated"},
            headers=csrf(client),
        )
    ).status_code == 200
    await transition(client, id, "submit", 5)
    await login(client, "admin")
    assert (await act(client, id, "approve", 2)).status_code == 409
    await transition(client, id, "approve", 6)
    await login(client, "organizer")
    history = (await client.get(f"/api/v1/events/{id}/approval-history")).json()
    assert [(r["event_version"], r["status"]) for r in history] == [
        (6, "approved"),
        (2, "rejected"),
    ]
    assert history[1]["rejection_reason"] == "Add details"
    await transition(client, id, "publish", 7)
    await transition(client, id, "revise", 8)
    assert (await act(client, id, "publish", 9)).status_code == 409
    assert (await client.get("/api/v1/public/events")).json() == []
    async with Session() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.resource_id == UUID(id))
            )
            == 9
        )


async def test_no_self_or_foreign_review(client, tenants):
    id, _ = await make(client, tenants, "admin")
    await transition(client, id, "submit", 1)
    assert (await act(client, id, "approve", 2)).status_code == 403
    for actor in ["other_admin", "student", "organizer"]:
        await login(client, actor)
        for action in ("approve", "publish", "cancel", "submit"):
            extra = {"cancellation_reason": "No"} if action == "cancel" else {}
            assert (await act(client, id, action, 2, **extra)).status_code == 404
        assert (
            await client.get(f"/api/v1/events/{id}/approval-history")
        ).status_code == 404
        assert (
            await client.get(
                f"/api/v1/institutions/{tenants['schools'][0]}/event-approvals"
            )
        ).status_code == 403
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).version == 2
        assert (await db.scalar(select(ApprovalRequest))).status == "pending"
        assert await db.scalar(select(func.count()).select_from(AuditLog)) == 2


async def test_public_projection_and_cancellation(client, tenants):
    id, body = await make(client, tenants)
    url = "/api/v1/public/events"
    assert (await client.get(url)).json() == []
    await approve(client, id)
    assert (await client.get(url)).json() == []
    await transition(client, id, "publish", 3)
    await login(client, "other_admin")
    assert (
        await act(client, id, "cancel", 4, cancellation_reason="No")
    ).status_code == 404
    await post(client, "/auth/logout")
    row = (
        await client.get(
            url, params={"category_id": body["category_ids"][0], "limit": 1}
        )
    ).json()[0]
    assert row["title"] == "Winter Fest" and "Internal remarks" not in str(row)
    assert (
        not {
            "created_by",
            "remarks",
            "reviewed_by",
            "address",
            "version",
            "requested_by",
        }
        & row.keys()
    )
    assert (await client.get(url + "?offset=1")).json() == []
    assert (
        await client.get(url, params={"starts_before": body["start_at"]})
    ).json() == []
    assert (
        await client.get(
            url,
            params={"starts_before": body["start_at"], "starts_from": body["end_at"]},
        )
    ).status_code == 422
    assert (
        await client.get(url, params={"institution_id": str(tenants["schools"][1])})
    ).json() == []
    assert (await client.get(url + "?status=draft")).status_code == 422
    detail = url + "/" + row["key"]
    assert (await client.get(detail)).json() == row
    await login(client, "organizer")
    await transition(client, id, "cancel", 4, cancellation_reason="Weather")
    assert (await client.get(url)).json() == []
    assert (await client.get(detail)).status_code == 404
    async with Session() as db:
        row = await db.get(Event, UUID(id))
        assert row.cancelled_at and row.cancellation_reason == "Weather"


@pytest.mark.parametrize(
    "visibility", ["private", "institution_only", "invitation_only"]
)
async def test_hidden_audience(client, tenants, visibility):
    id, _ = await make(client, tenants, visibility=visibility)
    await approve(client, id)
    await transition(client, id, "publish", 3)
    assert (await client.get("/api/v1/public/events")).json() == []
    assert (
        await client.get("/api/v1/public/events/winter-fest-" + id)
    ).status_code == 404


async def test_material_change_blocks_publication(client, tenants):
    id, _ = await make(client, tenants)
    await approve(client, id)
    async with Session.begin() as db:
        (await db.get(Event, UUID(id))).title = "Changed outside API"
    assert (await act(client, id, "publish", 3)).status_code == 409
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).status == "approved"


async def test_duplicate_pending_guard(client, tenants):
    id, _ = await make(client, tenants)
    await transition(client, id, "submit", 1)
    with pytest.raises(IntegrityError) as error:
        async with Session.begin() as db:
            first = await db.scalar(select(ApprovalRequest))
            db.add(
                ApprovalRequest(
                    event_id=first.event_id,
                    event_version=9,
                    requested_by=first.requested_by,
                    content_hash=first.content_hash,
                )
            )
    assert error.value.orig.sqlstate == "23505"


@pytest.mark.parametrize(
    "a,b,stage",
    [
        ("submit", "submit", 1),
        ("approve", "reject", 2),
        ("approve", "approve", 2),
        ("publish", "publish", 3),
        ("approve", "edit", 2),
        ("publish", "edit", 3),
        ("publish", "revise", 3),
    ],
)
async def test_concurrent_lifecycle(client, tenants, monkeypatch, a, b, stage):
    from app.modules.events import repository

    id, body = await make(client, tenants)
    if stage >= 2:
        await transition(client, id, "submit", 1)
        await login(client, "admin")
    if stage == 3:
        await transition(client, id, "approve", 2)
        await login(client, "organizer")
    gate = asyncio.Barrier(2)
    original = repository.managed_event

    async def sync(*args, **kwargs):
        if kwargs.get("lock"):
            await asyncio.wait_for(gate.wait(), 10)
        return await original(*args, **kwargs)

    monkeypatch.setattr(repository, "managed_event", sync)

    async def run(op):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            cookies=dict(client.cookies),
        ) as c:
            if op == "edit":
                return await c.put(
                    "/api/v1/events/" + id,
                    json=body | {"version": stage, "title": "Race"},
                    headers=csrf(c),
                )
            return await act(
                c,
                id,
                op,
                stage,
                **({"rejection_reason": "No"} if op == "reject" else {}),
            )

    responses = await asyncio.gather(run(a), run(b))
    assert sorted(r.status_code for r in responses) == [200, 409]
    winner = next(r.json() for r in responses if r.status_code == 200)
    async with Session() as db:
        row = await db.get(Event, UUID(id))
        assert (row.status, row.version, row.title) == (
            winner["status"],
            stage + 1,
            "Winter Fest",
        )
        requests = (await db.scalars(select(ApprovalRequest))).all()
        assert len(requests) == 1
        assert requests[0].status == (
            "pending" if stage == 1 else row.status if stage == 2 else "approved"
        )
        assert await db.scalar(select(func.count()).select_from(AuditLog)) == stage + 1


async def test_failed_audit_rolls_back_review_and_event(client, tenants, monkeypatch):
    from app.modules.events import service

    event_id, _ = await make(client, tenants)
    await transition(client, event_id, "submit", 1)
    await login(client, "admin")

    # The database rejects this deliberately incomplete audit. The other two
    # writes must not survive even if SQLAlchemy has already flushed them.
    def invalid_audit(db, user, action, resource_id):
        db.add(AuditLog(actor_id=user.id, resource_id=resource_id, action=None))

    with monkeypatch.context() as patch:
        patch.setattr(service, "audit", invalid_audit)
        assert (await act(client, event_id, "approve", 2)).status_code == 409
    async with Session() as db:
        event = await db.get(Event, UUID(event_id))
        review = await db.scalar(select(ApprovalRequest))
        assert (event.version, event.status) == (2, "pending_approval")
        assert (review.status, review.reviewed_by, review.reviewed_at) == (
            "pending",
            None,
            None,
        )
        assert await db.scalar(select(func.count()).select_from(AuditLog)) == 2
    await transition(client, event_id, "approve", 2)


async def test_reviewed_references_and_production_gate(client, tenants, monkeypatch):
    from app.core.config import settings

    host = tenants["schools"][0]
    await login(client, "admin")
    venue = (
        await post(
            client,
            f"/institutions/{host}/venues",
            {"name": "Studio", "address": "Private street"},
        )
    ).json()
    event_id, body = await make(
        client, tenants, event_format="physical", venue_id=venue["id"]
    )
    await approve(client, event_id)
    await login(client, "admin")
    # Updating a referenced record must not bypass renewed approval.
    response = await client.put(
        f"/api/v1/institutions/{host}/venues/{venue['id']}",
        headers=csrf(client),
        json={"name": "Outside"},
    )
    assert response.status_code == 409
    await login(client, "platform")
    category = body["category_ids"][0]
    response = await client.put(
        f"/api/v1/categories/{category}", headers=csrf(client), json={"name": "Changed"}
    )
    assert response.status_code == 409
    await login(client, "organizer")
    await transition(client, event_id, "publish", 3)
    path = "/api/v1/public/events"
    listing = await client.get(path)
    assert listing.json()[0]["venue"] == "Studio"
    assert "Private street" not in listing.text and "Changed" not in listing.text
    monkeypatch.setattr(settings(), "app_env", "production")
    assert (await client.get(path)).json() == []
    assert (await client.get(path + "/" + listing.json()[0]["key"])).status_code == 404


async def test_revision_needs_a_new_review_before_publication(client, tenants):
    event_id, body = await make(client, tenants)
    await approve(client, event_id)
    path = "/api/v1/events/" + event_id
    assert (
        await client.patch(path, json={"status": "published"}, headers=csrf(client))
    ).status_code == 405
    await transition(client, event_id, "revise", 3)
    result = await client.put(
        path,
        headers=csrf(client),
        json=body | {"description": "Changed agenda", "version": 4},
    )
    assert result.status_code == 200
    assert (await act(client, event_id, "publish", 5)).status_code == 409
    await transition(client, event_id, "submit", 5)
    assert (await act(client, event_id, "publish", 6)).status_code == 409
    await login(client, "admin")
    await transition(client, event_id, "approve", 6)
    await login(client, "organizer")
    await transition(client, event_id, "publish", 7)
    assert (await client.get("/api/v1/public/events")).json()[0][
        "description"
    ] == "Changed agenda"
