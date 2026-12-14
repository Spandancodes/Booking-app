from datetime import timedelta
from uuid import UUID

from test_lifecycle import act, approve, make, transition
from test_tenancy import login

from app.core.security import now
from app.db.models import Event
from app.db.session import Session


async def test_completion_requires_manager_and_elapsed_time(client, tenants):
    id, _ = await make(client, tenants)
    await approve(client, id)
    await transition(client, id, "publish", 3)
    assert (await act(client, id, "complete", 4)).status_code == 403
    await login(client, "admin")
    assert (await act(client, id, "complete", 4)).status_code == 409
    async with Session.begin() as db:
        row = await db.get(Event, UUID(id))
        row.start_at = now() - timedelta(days=2)
        row.end_at = now() - timedelta(days=1)
    assert (await transition(client, id, "complete", 4))["status"] == "completed"


async def test_child_not_discoverable(client, tenants):
    parent, _ = await make(client, tenants, title="Festival", visibility="private")
    child, _ = await make(client, tenants)
    await approve(client, child)
    await transition(client, child, "publish", 3)
    async with Session.begin() as db:
        outer = await db.get(Event, UUID(parent))
        outer.end_at += timedelta(days=1)
        await db.flush()
        (await db.get(Event, UUID(child))).parent_event_id = outer.id
    assert (await client.get("/api/v1/public/events")).json() == []
    assert (
        await client.get("/api/v1/public/events/winter-fest-" + child)
    ).status_code == 404


async def test_incomplete_and_stale(client, tenants):
    id, _ = await make(client, tenants, description="")
    assert (await act(client, id, "submit", 1)).status_code == 422
    assert (await act(client, id, "submit", 3)).status_code == 409
