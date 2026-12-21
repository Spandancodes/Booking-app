"""Run against the real PostgreSQL fixture. Requests have independent transactions."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from test_configuration import csrf, login, make, transition
from test_lifecycle import approve

from app.db.models import Artist, Category, Event, Institution, User
from app.db.session import Session
from app.modules.artists.models import Billing
from app.modules.discovery import models
from scripts.discovery_catalog import populate

root = "/api/v1/discovery"


@pytest.fixture
async def feed(tenants):
    async with Session.begin() as db:
        host = await db.get(Institution, tenants["schools"][0])
        host.city = "Pune"
        users = (await db.scalars(select(User.id).order_by(User.id).limit(2))).all()
        return await populate(db, host, *users)


async def results(client, path="/search", **params):
    r = await client.get(root + path, params=params)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    return r.json()["items"]


async def test_relevance_matrix(client, feed, record_property):
    events, _ = feed
    cases = {
        "Techno": 0,
        "College DJ night": 0,
        "tecnho": 0,
        "Nova Tide": 0,
        "Paper Lanterns Live": 1,
        "MUN": 2,
        "United Nations Security Council": 2,
        "Ocean stewardship": 2,
        "Robotics hackathon": 3,
        "hackthon": 3,
        "Football tournament": 4,
        "footbal": 4,
        "10 km marathon": 5,
        "maraton": 5,
        "Python workshop": 6,
        "algeb": 7,
        "field trip": 8,
        "College cultural festival": 9,
        "confrence": 10,
    }
    reciprocal = []
    for q, index in cases.items():
        ids = [x["id"] for x in await results(client, q=q, limit=5)]
        assert str(events[-1].id) not in ids
        target = str(events[index].id)
        rank = ids.index(target) + 1 if target in ids else 0
        reciprocal.append(1 / rank if rank else 0)
        record_property(q, str(rank))
    record_property("MRR@5", sum(reciprocal) / len(cases))
    record_property("P@1", reciprocal.count(1) / len(cases))
    assert min(reciprocal) == 1


async def test_combined_location_and_pages(client, feed):
    events, artist = feed
    async with Session() as db:
        cat = await db.scalar(select(Category.id).where(Category.name == "DJ nights"))
    args = {
        "category_id": str(cat),
        "city": "PUNE",
        "artist_id": str(artist.id),
        "event_format": "physical",
        "participation": "individual",
        "level": "school",
        "audience": "all_ages",
        "institution_id": str(events[0].institution_id),
        "start": events[0].start_at.date().isoformat(),
        "zone": "UTC",
    }
    assert len(await results(client, **args)) == 1
    assert not await results(client, **(args | {"city": "Mumbai"}))
    r = await client.post(
        root + "/nearby", json={"lat": 18.52, "lon": 73.85, "km": 1, "sort": "distance"}
    )
    assert abs(r.json()["items"][0]["distance"]) < 0.001
    assert not (
        await client.post(root + "/nearby", json={"lat": 0, "lon": 0, "km": 1})
    ).json()["items"]
    pages = [await results(client, offset=n, limit=3) for n in range(0, 12, 3)]
    assert [x["id"] for page in pages for x in page] == [str(e.id) for e in events[:-1]]


async def test_hidden_programs_and_archived_lineup(client, feed):
    events, artist = feed
    for term in ("PrivateCoach", "PrivateStop", "Secret rehearsal"):
        assert not await results(client, q=term)
        assert not (await client.get(root + "/suggestions", params={"q": term})).json()
    assert (
        "PrivateCoach"
        not in (await client.get(f"/api/v1/public/events/{events[8].id}/program")).text
    )
    await login(client, "student")
    assert (
        await client.put(f"{root}/me/saved/{events[-1].id}", headers=csrf(client))
    ).status_code == 404
    for state in ("draft", "archived"):
        async with Session.begin() as db:
            b = await db.scalar(select(Billing))
            b.announcement_status = "draft" if state == "draft" else "announced"
            if state == "archived":
                (await db.get(Artist, artist.id)).status = "archived"
        assert not await results(client, artist_id=str(artist.id))
        assert not (
            await client.get(root + "/suggestions", params={"q": "Nova Tide"})
        ).json()


async def test_concurrent_edges_and_account_boundaries(client, feed):
    events, artist = feed
    await login(client, "student")
    for kind, target, table in [
        ("artists", artist.id, models.artists),
        ("institutions", events[0].institution_id, models.hosts),
        ("saved", events[0].id, models.saved),
    ]:
        path = f"{root}/me/{kind}/{target}"
        assert (await client.put(path)).status_code == 403
        requests = await asyncio.gather(
            *(client.put(path, headers=csrf(client)) for _ in range(3))
        )
        assert all(r.status_code == 200 for r in requests)
        async with Session() as db:
            assert await db.scalar(select(func.count()).select_from(table)) == 1
    first = (await results(client, "/me/search", sort="recommended"))[0]
    assert first["saved"] and "Nova Tide" in str(first["reasons"])
    await login(client, "other_student")
    assert not await results(client, "/me/search", sort="saved")
    assert not (await client.get(root + "/me")).json()["artists"]
    await login(client, "student")
    assert len(await results(client, "/me/search", sort="saved")) == 1
    await client.delete(path, headers=csrf(client))
    assert not await results(client, "/me/search", sort="saved")


async def test_concurrent_interests(client, feed):
    await login(client, "student")
    ids = [x["id"] for x in (await client.get("/api/v1/categories")).json()]
    options = [ids[:2], ids[2:5]]
    r = await asyncio.gather(
        *(
            client.put(
                root + "/me/interests",
                json={"categories": choice},
                headers=csrf(client),
            )
            for choice in options
        )
    )
    assert all(x.status_code == 200 for x in r)
    async with Session() as db:
        assert set(
            map(str, await db.scalars(select(models.interests.c.target_id)))
        ) in list(map(set, options))
    assert (
        await client.put(
            root + "/me/interests",
            json={"categories": [str(uuid4())]},
            headers=csrf(client),
        )
    ).status_code == 422
    await client.delete(root + "/me/preferences", headers=csrf(client))
    assert not (await client.get(root + "/me")).json()["interests"]


async def test_concurrent_visibility(client, tenants):
    id, _ = await make(client, tenants)
    await approve(client, id)
    assert not await results(client)
    await asyncio.gather(transition(client, id, "publish", 3), results(client))
    assert len(await results(client)) == 1
    assert (
        await client.put(root + "/me/saved/" + id, headers=csrf(client))
    ).status_code == 200
    await asyncio.gather(
        transition(client, id, "cancel", 4, cancellation_reason="Weather"),
        results(client, "/me/search", sort="recommended"),
    )
    for sort in ("recommended", "saved", "trending"):
        assert not await results(client, "/me/search", sort=sort)
    assert not (await client.get(root + "/suggestions?q=Winter")).json()


async def test_popularity_threshold(client, feed):
    events, _ = feed
    for i, actor in enumerate(("student", "other_student", "organizer")):
        await login(client, actor)
        saved = await client.put(f"{root}/me/saved/{events[0].id}", headers=csrf(client))
        assert saved.status_code == 200
        rows = await results(client, sort="trending")
        assert [r["id"] for r in rows] == ([str(events[0].id)] if i == 2 else [])
        # "Amphitheatre" contains "heat". Check the serialized field name.
        import json

        assert '"heat":' not in json.dumps(rows)


@pytest.mark.parametrize(
    "visibility", ["private", "institution_only", "invitation_only", "adult_only"]
)
async def test_ancestor_revocation(client, feed, visibility):
    events, _ = feed
    await login(client, "student")
    assert (
        await client.put(f"{root}/me/saved/{events[1].id}", headers=csrf(client))
    ).status_code == 200
    async with Session.begin() as db:
        parent = await db.get(Event, events[0].id)
        child = await db.get(Event, events[1].id)
        # A child must be entirely inside its parent before testing revocation.
        child.start_at, child.end_at = parent.start_at, parent.end_at
        child.parent_event_id = parent.id
        if visibility == "adult_only":
            parent.program_config = {"audience": "adult_only"}
        else:
            parent.visibility = visibility
    assert not await results(client, "/me/search", sort="saved")
    assert not await results(
        client, "/me/search", sort="recommended", q="Paper Lanterns"
    )
    assert not (await client.get(root + "/suggestions?q=Paper")).json()


async def test_topic_interest_and_strict_validation(client, feed):
    await login(client, "student")
    for topic, status in (("Robotics", 200), ("arbitrary", 422)):
        response = await client.put(
            root + "/me/interests",
            json={"topics": [topic], "categories": []},
            headers=csrf(client),
        )
        assert response.status_code == status
    first = (await results(client, "/me/search", sort="recommended"))[0]
    assert first["title"] == "Circuit Sprint" and "Robotics" in str(first["reasons"])


@pytest.fixture
async def evaluation(feed):
    from scripts.discovery_catalog import second_host

    async with Session.begin() as db:
        actors = (await db.scalars(select(User.id).order_by(User.id).limit(2))).all()
        items, _ = await second_host(db, *actors)
    return [*feed[0], *items]


async def test_judgments(client, evaluation, record_property):
    import json
    from statistics import mean

    from scripts.discovery_evaluation import JUDGMENTS, metrics

    ids = {str(event.id): n for n, event in enumerate(evaluation)}
    scores = {}
    for q, judged in JUDGMENTS.items():
        rows = await results(client, q=q, limit=40)
        ordered = [ids[row["id"]] for row in rows]
        assert 11 not in ordered
        scores[q] = metrics(ordered, set(judged))
        record_property(q, json.dumps({"indices": ordered, **scores[q]}))
    for k in next(iter(scores.values())):
        record_property("MRR" if k == "rr" else k, mean(d[k] for d in scores.values()))
    assert all(d["rr"] == 1 for d in scores.values()), [
        q for q, d in scores.items() if d["rr"] != 1
    ]
    assert not await results(client, q="zzxxyyqqvv")
    assert len(await results(client, q="", limit=40)) == len(evaluation) - 1
    for q in ("!" * 100, "x" * 101):
        assert (await client.get(root + "/search", params={"q": q})).status_code == 422


async def test_personas(client, evaluation, record_property):
    from scripts.discovery_evaluation import PERSONAS

    categories = {
        r["name"]: r["id"]
        for r in (await client.get("/api/v1/categories?limit=100")).json()
    }
    ids = {str(e.id): n for n, e in enumerate(evaluation)}
    orders = set()
    for actor, (name, (names, topics, expected)) in zip(
        ["student", "other_student", "organizer", "admin", "other_admin", "platform"],
        PERSONAS.items(),
        strict=True,
    ):
        await login(client, actor)
        if names:
            response = await client.put(
                root + "/me/interests",
                headers=csrf(client),
                json={"categories": [categories[n] for n in names], "topics": topics},
            )
            assert response.status_code == 200
        rows = await results(client, "/me/search", sort="recommended", limit=40)
        order = [ids[x["id"]] for x in rows]
        assert len(order) == len(set(order)) == len(ids) - 1 and 11 not in order
        record_property(name, str(order[:5]))
        if expected:
            assert order[0] in expected and "Matches your interest" in str(
                rows[0]["reasons"]
            )
            assert len(set(order[:5]) & expected) >= min(2, len(expected))
        else:
            assert len({x["categories"][0] for x in rows[:5]}) == 5
        orders.add(tuple(order[:5]))
    assert len(orders) == 6


async def test_combined_context(client, evaluation):
    categories = {
        r["name"]: r["id"]
        for r in (await client.get("/api/v1/categories?limit=100")).json()
    }
    two = [categories["Workshops"], categories["Marathons"]]
    rows = await results(client, category_ids=two, city="Bengaluru", sort="soon")
    assert {r["title"] for r in rows} == {"Lake Loop", "Coding workshop"}
    assert [r["title"] for r in await results(client, participation="team")] == [
        "Robotics and AI competition"
    ]
    genre = next(
        g["id"]
        for g in (await client.get("/api/v1/genres")).json()
        if g["name"] == "EDM"
    )
    assert [r["id"] for r in await results(client, genre_id=genre)] == [
        str(evaluation[12].id)
    ]
    from app.db.models import Venue

    async with Session.begin() as db:
        venue = await db.get(Venue, evaluation[12].venue_id)
        venue.latitude = venue.longitude = None
    assert len(await results(client, city="Bengaluru")) == 6
    response = await client.post(
        root + "/nearby",
        json={"city": "Bengaluru", "lat": 12.97, "lon": 77.59, "km": 5},
    )
    assert response.json() == {"items": [], "more": False}


@pytest.mark.parametrize(
    "state",
    [
        "draft",
        "pending_approval",
        "rejected",
        "cancelled",
        "adult_only",
        "invitation_only",
        "institution_only",
        "private",
        "hidden_host",
        "stale_review",
    ],
)
async def test_visibility_surfaces(client, feed, state):
    from app.core.security import now
    from app.db.models import ApprovalRequest, Media

    events, artist = feed
    e = events[0]
    await login(client, "student")
    assert (
        await client.put(f"{root}/me/saved/{e.id}", headers=csrf(client))
    ).status_code == 200
    async with Session.begin() as db:
        item = await db.get(Event, e.id)
        media = Media(
            event_id=item.id,
            uploaded_by=item.created_by,
            storage_key=uuid4().hex,
            media_type="poster",
            content_type="image/png",
            checksum="0" * 64,
            size_bytes=1,
            display_order=0,
        )
        db.add(media)
        if state == "adult_only":
            item.program_config = {"audience": state}
        elif state == "hidden_host":
            (
                await db.get(Institution, item.institution_id)
            ).verification_status = "rejected"
        elif state == "stale_review":
            item.version += 1
        elif state in ("private", "institution_only", "invitation_only"):
            item.visibility = state
        else:
            item.status = state
            if state == "cancelled":
                item.cancelled_at = now()
                item.cancellation_reason = "Withdrawn"
            else:
                item.published_at = None
                if state == "rejected":
                    review = await db.scalar(
                        select(ApprovalRequest).where(
                            ApprovalRequest.event_id == item.id
                        )
                    )
                    review.status = "rejected"
                    review.rejection_reason = "No"
    for path in (
        "/search",
        "/me/search?sort=saved",
        "/me/search?sort=trending",
        "/me/search?sort=recommended",
    ):
        r = await client.get(
            root
            + path
            + ("&" if "?" in path else "?")
            + "artist_id="
            + str(artist.id)
            + "&limit=1"
        )
        assert r.status_code == 200 and r.json() == {"items": [], "more": False}
    assert not (await client.get(root + "/suggestions?q=Pulse")).json()
    assert not (await client.get(f"/api/v1/artists/{artist.id}/performances")).json()
    assert (
        await client.get(f"/api/v1/public/events/{e.id}/media/{media.id}")
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/public/events/{e.slug}-{e.id}")
    ).status_code == 404
    assert str(e.id) not in {
        x["id"]
        for x in await results(client, institution_id=str(e.institution_id), limit=40)
    }


async def test_follow_and_material_changes(client, feed):
    _, artist = feed
    await login(client, "student")
    key = f"{root}/me/artists/{artist.id}"
    await client.put(key, headers=csrf(client))
    assert (await client.get(root + "/me")).json()["artists"]
    await client.delete(key, headers=csrf(client))
    assert not (await client.get(root + "/me")).json()["artists"]
    async with Session.begin() as db:
        (await db.get(Artist, artist.id)).status = "pending"
    assert (await client.put(key, headers=csrf(client))).status_code == 404
    assert not await results(client, artist_id=str(artist.id))
    assert not (await client.get(root + "/suggestions?q=Nova%20Tide")).json()
    assert not any(
        "Nova Tide" in str(r["reasons"])
        for r in await results(client, "/me/search", sort="recommended")
    )


async def test_revoke_audience_access(client, feed, tenants):
    from datetime import timedelta

    from app.core.security import digest, now, opaque
    from app.db.models import Invitation, Membership

    events, _ = feed
    await login(client, "student")
    keys = [f"/api/v1/events/{e.id}/audience" for e in events[:2]]
    async with Session.begin() as db:
        m = await db.get(Membership, tenants["student"])
        m.status = "active"
        (await db.get(Event, events[0].id)).visibility = "institution_only"
        (await db.get(Event, events[1].id)).visibility = "invitation_only"
        invitation = Invitation(
            event_id=events[1].id,
            invited_by=events[1].created_by,
            invited_user_id=m.user_id,
            token_hash=digest(opaque()),
            expires_at=now() + timedelta(days=2),
        )
        db.add(invitation)
        await db.flush()
        invitation.accepted_at = now()
    for path in keys:
        assert (await client.get(path)).status_code == 200
    async with Session.begin() as db:
        (await db.get(Membership, m.id)).status = "revoked"
        (await db.get(Invitation, invitation.id)).revoked_at = now()
    for path in keys:
        assert (await client.get(path)).status_code == 404
    for term in ("Paper Lanterns", "Pulse"):
        assert not await results(client, "/me/search", q=term, sort="recommended")
        assert not (await client.get(root + "/suggestions", params={"q": term})).json()
