from io import BytesIO
from uuid import UUID

import pytest
from sqlalchemy import select
from test_configuration import csrf, login, make, publish

from app.db.models import Event, Media
from app.db.session import Session
from app.modules.events import media


@pytest.fixture
def disk(tmp_path, monkeypatch):
    store = media.Local(tmp_path)
    monkeypatch.setattr(media, "store", store)
    return store


def png(color="red"):
    from PIL import Image

    out = BytesIO()
    Image.new("RGB", (5, 5), color).save(out, "PNG")
    return out.getvalue()


async def upload(client, id, v=1, item="", data=None):
    return await client.post(
        "/api/v1/events/" + id + "/media?kind=poster&version=" + str(v) + item,
        headers=csrf(client),
        files={"file": ("a.png", data or png(), "image/png")},
    )


async def test_media_round_trip(client, tenants, disk):
    id, _ = await make(client, tenants)
    r = await upload(client, id)
    assert r.status_code == 201
    item = r.json()["id"]
    url = f"/api/v1/events/{id}/media/{item}"
    public = url.replace("/events/", "/public/events/")
    assert (await client.get(public)).status_code == 404
    old = (await client.get(url)).content
    await login(client, "other_admin")
    assert (await client.get(url)).status_code == 404
    assert (await upload(client, id, 2)).status_code == 404
    await login(client, "organizer")
    assert (
        await upload(client, id, 2, "&replace=" + item, png("blue"))
    ).status_code == 201
    await publish(client, id, 3)
    r = await client.get(public)
    assert r.status_code == 200 and r.content != old
    async with Session() as db:
        m = await db.scalar(select(Media))
        assert disk.read(m.storage_key, m.checksum) == r.content
        assert not disk.orphans({m.storage_key})


async def test_failed_replacement(client, tenants, disk, monkeypatch):
    id, _ = await make(client, tenants)
    item = (await upload(client, id)).json()["id"]
    url = f"/api/v1/events/{id}/media/{item}"
    original = (await client.get(url)).content

    def fail(*args):
        raise OSError()

    with monkeypatch.context() as patch:
        patch.setattr(disk, "save", fail)
        assert (await upload(client, id, 2, "&replace=" + item)).status_code == 503
    assert (await client.get(url)).content == original
    with monkeypatch.context() as patch:
        patch.setattr(disk, "remove", fail)
        assert (
            await client.delete(url + "?version=2", headers=csrf(client))
        ).status_code == 200
    assert (await client.get(url)).status_code == 404
    (orphan,) = disk.orphans(set())
    disk.remove(orphan)
    assert not disk.exists(orphan)


async def test_metadata_failure(client, tenants, disk, monkeypatch):
    id, _ = await make(client, tenants)
    # Fail the real SQL CHECK after a successful disk write.
    monkeypatch.setattr(media, "checksum", lambda _: "invalid")
    assert (await upload(client, id)).status_code == 409
    assert not disk.orphans(set())
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).version == 1
        assert not await db.scalar(select(Media.id))


async def test_missing_bytes_and_upload_boundaries(client, tenants, disk):
    id, _ = await make(client, tenants)
    assert (await upload(client, id, data=b"not an image")).status_code == 422
    assert (await upload(client, id, data=b"x" * (6 * 1024 * 1024))).status_code == 422
    assert not disk.orphans(set())
    item = (await upload(client, id)).json()["id"]
    async with Session() as db:
        m = await db.get(Media, UUID(item))
        disk.remove(m.storage_key)
    assert (await client.get(f"/api/v1/events/{id}/media/{item}")).status_code == 503


async def test_media_order_and_version_conflict(client, tenants, disk):
    id, _ = await make(client, tenants)
    item = (await upload(client, id)).json()["id"]
    url = f"/api/v1/events/{id}/media/{item}"
    data = dict(version=2, display_order=4)
    r = await client.patch(url, json=data, headers=csrf(client))
    assert r.status_code == 200 and r.json()["display_order"] == 4
    assert (
        await upload(client, id, 2, "&replace=" + item, png("blue"))
    ).status_code == 409
    async with Session() as db:
        m = await db.get(Media, UUID(item))
        assert m.display_order == 4
        assert not disk.orphans({m.storage_key})


async def test_missing_approved_bytes_block_publication(client, tenants, disk):
    from test_configuration import transition, act

    id, _ = await make(client, tenants)
    item = (await upload(client, id)).json()["id"]
    await transition(client, id, "submit", 2)
    await login(client, "admin")
    await transition(client, id, "approve", 3)
    await login(client, "organizer")
    async with Session() as db:
        m = await db.get(Media, UUID(item))
        data = disk.read(m.storage_key, m.checksum)
        disk.remove(m.storage_key)
    assert (await act(client, id, "publish", 4)).status_code == 503
    async with Session() as db:
        assert (await db.get(Event, UUID(id))).status == "approved"
    disk.path(m.storage_key).write_bytes(data)
    await transition(client, id, "publish", 4)
    await transition(client, id, "revise", 5)
    assert (
        await upload(client, id, 6, "&replace=" + item, png("blue"))
    ).status_code == 201
    assert (await act(client, id, "publish", 7)).status_code == 409
    assert (
        await client.get(f"/api/v1/public/events/{id}/media/{item}")
    ).status_code == 404


async def test_artist_portrait_requires_new_review(client, tenants, disk, monkeypatch):
    from test_artists import artist
    from tests_support import post

    monkeypatch.setattr("app.modules.artists.router.store", disk)
    a = await artist(client, tenants)
    path = "/artists/" + a["id"]
    url = "/api/v1" + path + "/image"
    r = await client.post(
        url + "?version=2",
        headers=csrf(client),
        files={"file": ("portrait.png", png(), "image/png")},
    )
    assert r.status_code == 200
    assert (await client.get(url)).status_code == 404
    await login(client, "platform")
    assert (
        await post(client, path + "/review", dict(status="verified", version=3))
    ).status_code == 200
    from PIL import Image

    assert Image.open(BytesIO((await client.get(url)).content)).size == (5, 5)
