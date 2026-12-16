import asyncio
from uuid import UUID
from sqlalchemy import select, func, update
from test_artists import artist
from test_configuration import (
    hall,
    slot,
    make,
    post,
    login,
    publish,
    csrf,
    act,
    transition,
)
from app.db.session import Session
from app.db.models import Event
from app.modules.artists.models import Billing, Performance


def billing(a, v=1, state="announced"):
    return dict(
        version=v,
        artist_id=a["id"],
        billing_role="headliner",
        billing_order=0,
        announcement_status=state,
    )


async def setup(client, id, body, a, v, state="announced"):
    path = "/events/" + id
    b = await post(client, path + "/artists", billing(a, 1, state))
    assert b.status_code == 201, b.text
    stage = await post(
        client, path + "/stages", dict(name="Main", version=2, venue_id=v)
    )
    assert stage.status_code == 201, stage.text
    s = await post(
        client,
        path + "/schedules",
        slot(body, v) | dict(version=3, exclusive_venue_use=False),
    )
    assert s.status_code == 201, s.text
    return dict(
        event_artist_id=b.json()["id"],
        stage_id=stage.json()["id"],
        schedule_id=s.json()["id"],
        performance_type="dj_set",
        version=4,
    )


async def test_concurrent_artist_reservations(client, tenants):
    a = await artist(client, tenants)
    v = await hall(tenants)
    x, body = await make(client, tenants)
    y, _ = await make(client, tenants, **(body | dict(title="Second")))
    args = [(id, await setup(client, id, body, a, v)) for id in (x, y)]
    # Independent HTTP transactions lock different events but the same artist.
    r = await asyncio.gather(
        *(post(client, f"/events/{id}/performances", p) for id, p in args)
    )
    assert sorted(i.status_code for i in r) == [201, 409]
    async with Session() as db:
        assert await db.scalar(select(func.count()).select_from(Performance)) == 1
        assert sorted(await db.scalars(select(Event.version))) == [4, 5]


async def test_collaboration_and_stage_conflict(client, tenants):
    a = await artist(client, tenants)
    b = await artist(client, tenants, "Opening crew")
    v = await hall(tenants)
    id, body = await make(client, tenants)
    path = "/events/" + id
    p = await setup(client, id, body, a, v)
    assert (await post(client, path + "/performances", p)).status_code == 201
    second = (await post(client, path + "/artists", billing(b, 5))).json()
    s = await post(
        client,
        path + "/schedules",
        slot(body, v) | dict(version=6, exclusive_venue_use=False),
    )
    other = p | dict(version=7, event_artist_id=second["id"])
    assert (
        await post(
            client, path + "/performances", other | dict(schedule_id=s.json()["id"])
        )
    ).status_code == 409
    assert (await post(client, path + "/performances", other)).status_code == 201
    await publish(client, id, 8)
    result = (await client.get("/api/v1/public" + path + "/program")).json()[
        "entertainment"
    ]
    assert {x["artist"] for x in result["sets"]} == {a["name"], b["name"]}
    assert (await client.get("/api/v1/artists/" + a["id"] + "/events")).json()[0][
        "stage"
    ] == "Main"


async def test_concurrent_lineup_and_approval(client, tenants):
    a = await artist(client, tenants)
    id, _ = await make(client, tenants)
    path = "/events/" + id + "/artists"
    r = await asyncio.gather(*(post(client, path, billing(a)) for _ in range(2)))
    assert sorted(x.status_code for x in r) == [201, 409]
    await transition(client, id, "submit", 2)
    await login(client, "admin")
    await transition(client, id, "approve", 3)
    await login(client, "organizer")
    # Simulate drift outside the service. Matching optimistic versions alone are insufficient.
    async with Session.begin() as db:
        await db.execute(update(Billing).values(billing_order=10))
    assert (await act(client, id, "publish", 4)).status_code == 409
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).status == "approved"


async def test_hidden_set_and_unrelated_manager(client, tenants):
    a = await artist(client, tenants)
    v = await hall(tenants)
    id, body = await make(client, tenants)
    p = await setup(client, id, body, a, v, "confirmed")
    path = "/events/" + id
    await login(client, "other_admin")
    for resource, data in [
        ("artists", billing(a, 4)),
        ("performances", p),
        ("stages", dict(name="Hall", version=4, venue_id=v)),
    ]:
        assert (await post(client, path + "/" + resource, data)).status_code == 404
    await login(client, "organizer")
    assert (await post(client, path + "/performances", p)).status_code == 201
    await publish(client, id, 5)
    result = (await client.get("/api/v1/public" + path + "/program")).json()
    assert (
        result["sessions"] == []
        and result["entertainment"]["sets"] == []
        and a["name"] not in str(result)
    )


async def test_adult_parent_hides_children(client, tenants):
    id, body = await make(client, tenants)
    path = "/events/" + id
    result = await client.put(
        "/api/v1" + path + "/program",
        json=dict(kind="general", audience="adult_only", details={}, version=1),
        headers=csrf(client),
    )
    assert result.status_code == 200
    child = (
        await post(client, path + "/sub-events", body | dict(title="Day two"))
    ).json()["id"]
    await publish(client, id, 2)
    await publish(client, child)
    await login(client, "student")
    for item in [id, child]:
        assert (
            await client.get("/api/v1/events/" + item + "/audience")
        ).status_code == 404
        assert (
            await client.get("/api/v1/public/events/" + item + "/program")
        ).status_code == 404

async def test_concurrent_stage_reservations(client,tenants):
    a=await artist(client,tenants)
    b=await artist(client,tenants,"DJ Second")
    v=await hall(tenants)
    id,body=await make(client,tenants)
    path="/events/"+id
    p=await setup(client,id,body,a,v)
    other=(await post(client,path+"/artists",billing(b,4))).json()
    s=(await post(client,path+"/schedules",slot(body,v)|dict(version=5,exclusive_venue_use=False))).json()
    r=await asyncio.gather(*(post(client,path+"/performances",data) for data in [
        p|dict(version=6),p|dict(version=6,event_artist_id=other["id"],schedule_id=s["id"])]))
    assert sorted(x.status_code for x in r)==[201,409]
    async with Session() as db:
        assert await db.scalar(select(func.count()).select_from(Performance))==1
        assert (await db.get(Event,UUID(id))).version==7

async def test_concurrent_decisions_freeze_performances_and_withdrawals(client,tenants):
    a=await artist(client,tenants)
    v=await hall(tenants)
    id,body=await make(client,tenants)
    p=await setup(client,id,body,a,v)
    path="/events/"+id
    await transition(client,id,"submit",4)
    await login(client,"admin")
    decision,edit=await asyncio.gather(act(client,id,"approve",5),post(client,path+"/performances",p|dict(version=5)))
    assert (decision.status_code,edit.status_code)==(200,409)
    await login(client,"organizer")
    published,withdraw=await asyncio.gather(act(client,id,"publish",6),client.patch(
        "/api/v1"+path+"/artists/"+p["event_artist_id"],headers=csrf(client),
        json=dict(version=6,billing_order=1,billing_role="support",announcement_status="withdrawn")))
    assert (published.status_code,withdraw.status_code)==(200,409)
    async with Session() as db:
        assert await db.scalar(select(func.count()).select_from(Performance))==0
        assert await db.scalar(select(Billing.announcement_status))=="announced"
        assert (await db.get(Event,UUID(id))).status=="published"

async def test_nested_stage_and_schedule_edit_protection(client,tenants):
    a=await artist(client,tenants)
    v=await hall(tenants)
    id,body=await make(client,tenants)
    p=await setup(client,id,body,a,v)
    other,_=await make(client,tenants,title="Other festival")
    assert (await post(client,"/events/"+other+"/performances",p|dict(version=1))).status_code==404
    path="/events/"+id
    assert (await post(client,path+"/performances",p)).status_code==201
    url="/api/v1"+path+"/schedules/"+p["schedule_id"]
    assert (await client.patch(url,headers=csrf(client),json=slot(body,v,1)|dict(version=5))).status_code==409
    assert (await client.delete(url+"?version=5",headers=csrf(client))).status_code==409
    async with Session() as db:
        assert (await db.get(Event,UUID(id))).version==5
        assert (await db.get(Event,UUID(other))).version==1
