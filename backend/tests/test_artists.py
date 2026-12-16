from test_tenancy import login
from test_event_security import csrf
from tests_support import post


async def artist(client, tenants, name="DJ Photon"):
    await login(client, "organizer")
    tags = (await client.get("/api/v1/genres")).json()
    assert len(tags) == 21
    body = dict(
        name=name,
        artist_type="dj",
        biography="Fictional",
        genre_ids=[g["id"] for g in tags[:2]],
        institution_id=str(tenants["schools"][0]),
    )
    response = await post(client, "/artists", body)
    assert response.status_code == 201, response.text
    a = response.json()
    assert len(a["genres"]) == 2
    path = "/artists/" + a["id"]
    assert (await client.get("/api/v1" + path)).status_code == 404
    await login(client, "platform")
    assert (
        await post(client, path + "/review", dict(status="verified", version=1))
    ).status_code == 200
    await login(client, "organizer")
    return a


async def test_verified_directory_and_recheck(client, tenants):
    a = await artist(client, tenants)
    path = "/api/v1/artists/" + a["id"]
    assert (
        await client.get("/api/v1/artists?q=phot&genre_id=" + a["genres"][0]["id"])
    ).json()[0]["id"] == a["id"]
    body = dict(
        version=2, name="Updated", biography="", artist_type="band", genre_ids=[]
    )
    await login(client, "other_admin")
    assert (
        await client.patch(path, json=body, headers=csrf(client))
    ).status_code == 404
    assert (await client.get(path)).json()["name"] == a["name"]
    await login(client, "organizer")
    assert (
        await client.patch(path, json=body, headers=csrf(client))
    ).status_code == 200
    assert (await client.get(path)).status_code == 404
