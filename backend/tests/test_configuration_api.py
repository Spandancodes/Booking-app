from uuid import UUID

from sqlalchemy import select
from test_configuration import csrf, hall, make, post, publish, slot

from app.db.models import Schedule
from app.db.session import Session


async def test_public_agenda(client, tenants):
    id, body = await make(client, tenants)
    s = slot(body, await hall(tenants)) | dict(
        schedule_type="hybrid", meeting_url="https://private.example.org/meeting"
    )
    assert (await post(client, f"/events/{id}/schedules", s)).status_code == 201
    url = f"/api/v1/events/{id}/allowed-institutions"
    ids = [str(tenants["schools"][0])]
    assert (
        await client.put(
            url,
            json=dict(version=2, restricted=True, institutions=ids),
            headers=csrf(client),
        )
    ).status_code == 200
    await publish(client, id, 3)
    result = await client.get(f"/api/v1/public/events/{id}/program")
    assert (
        result.json()["sessions"][0]["venue"] == "Hall"
        and "private.example" not in result.text
    )
    assert result.json()["eligibility"][0]["institutions"] == ids
    async with Session() as db:
        assert (await db.scalar(select(Schedule))).meeting_url == s["meeting_url"]


async def test_cancel_releases_exclusive_hold(client, tenants):
    from test_configuration import transition

    id, body = await make(client, tenants)
    s = slot(body, await hall(tenants))
    assert (await post(client, f"/events/{id}/schedules", s)).status_code == 201
    await publish(client, id, 2)
    await transition(client, id, "cancel", 5, cancellation_reason="Weather")
    other, _ = await make(client, tenants, **(body | dict(title="Replacement")))
    assert (await post(client, f"/events/{other}/schedules", s)).status_code == 201
    async with Session() as db:
        assert (
            await db.scalar(select(Schedule).where(Schedule.event_id == UUID(id)))
        ).status == "cancelled"


async def test_student_eligibility_projection(client, tenants):
    from test_tenancy import login

    from app.db.models import Membership, StudentEnrollment

    id, _ = await make(client, tenants)
    async with Session.begin() as db:
        (await db.get(Membership, tenants["student"])).status = "active"
        db.add(
            StudentEnrollment(
                membership_id=tenants["student"], department="Arts", grade="11"
            )
        )
    url = f"/api/v1/events/{id}/eligibility"
    rules = dict(version=1, verified=True, grades=["10", "11"], departments=["Arts"])
    assert (await client.put(url, json=rules, headers=csrf(client))).status_code == 200
    await publish(client, id, 2)
    await login(client, "student")
    assert (await client.get(url + "/me")).json() == dict(
        outcome="eligible", reasons=[]
    )
    assert (await client.get(url)).status_code == 404
