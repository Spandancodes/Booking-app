from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.dialects.postgresql.asyncpg import dialect

from app.modules.discovery.filters import Filters, bounds, normalize
from app.modules.discovery.router import Interests, router
from app.modules.discovery.search import card, statement


@pytest.mark.parametrize(
    "value,expected",
    [
        ("  ＤＪ—Night!", "dj night"),
        ("10 km", "10 km"),
        ("';DROP--", "drop"),
        ("MUN & Techno", "mun techno"),
        ("猫", "猫"),
    ],
)
def test_normalize(value, expected):
    assert normalize(value) == expected


@pytest.mark.parametrize(
    "input",
    [
        {"q": "a" * 101},
        {"q": " % "},
        {"offset": -1},
        {"limit": 41},
        {"cursor": "invalid"},
        {"lat": 1},
        {"km": 2},
        {"lat": 91, "lon": 0},
        {"zone": "../"},
        {"end": "9999-12-31"},
        {"sort": "distance"},
        {"start": "2026-01-02", "end": "2026-01-01"},
        {"audience": "adult_only"},
        {"category_id": "invalid"},
    ],
)
def test_invalid_filters(input):
    with pytest.raises(ValueError):
        Filters(**input)


@pytest.mark.parametrize(
    "period,lo,hi",
    [("today", 1, 2), ("weekend", 6, 8), ("month", 1, 31), ("week", 1, 8)],
)
def test_local_midnight(period, lo, hi):
    a, b = bounds(Filters(period=period), datetime(2026, 5, 31, 18, 30, tzinfo=UTC))
    assert a.day == lo and (b - a).days == hi - lo
    assert a.hour == 0


def test_short_sunday():
    a, b = bounds(
        Filters(period="weekend", zone="America/New_York"),
        datetime(2026, 3, 8, 12, tzinfo=UTC),
    )
    assert b.timestamp() - a.timestamp() == 47 * 3600


@pytest.mark.parametrize(
    "sort", ["trending", "saved", "recommended", "featured", "relevance", "distance"]
)
def test_bound_search(sort):
    f = Filters(sort=sort, q="x' | OR 42 --", city="Pune", lat=1, lon=2, km=3)
    stmt, values = statement(f)
    sql = str(stmt.compile(dialect=dialect()))
    assert "WITH RECURSIVE" in sql and "join permitted" in sql
    assert "Pune" not in sql and values["ts"] == "x:* & or:* & 42:*"
    assert "Transport" not in sql and "Return arrangements" not in sql


def test_private_factors_removed():
    row = {
        "categories": ["Robotics"],
        "host_follow": False,
        "followed": None,
        "interested": None,
        "saved_at": None,
        "affinity": 42,
        "rank_score": 12,
        "heat": 5,
        "round_number": 1,
        "published_at": None,
    }
    assert card(row, Filters()) == {
        "categories": ["Robotics"],
        "saved": False,
        "reasons": ["Upcoming in Robotics"],
    }
    row.update(interested="Robotics", followed="Example")
    assert len(card(row, Filters())["reasons"]) == 2


def test_interest_bound():
    with pytest.raises(ValueError):
        Interests(categories=["00000000-0000-0000-0000-000000000000"] * 51)


@pytest.mark.parametrize(
    "url,status",
    [
        ("/search?cursor=bad", 422),
        ("/search?category_id=wrong", 422),
        ("/search?limit=41", 422),
        ("/me", 401),
        ("/search?sort=saved", 401),
        ("/suggestions", 200),
    ],
)
async def test_api_boundaries(url, status):
    app = FastAPI()
    app.include_router(router)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        assert (await c.get("/discovery" + url)).status_code == status


async def test_production_gate(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(
        "app.modules.discovery.router.settings",
        lambda: SimpleNamespace(app_env="production"),
    )
    app = FastAPI()
    app.include_router(router)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        assert (await c.get("/discovery/search")).status_code == 404


def test_only_public_topic_list():
    with pytest.raises(ValueError):
        Interests(categories=[], topics=["PrivateCoach"])
    assert Interests(categories=[], topics=["Football"]).topics == ["Football"]


@pytest.mark.parametrize(
    "q,query,city,period",
    [
        ("Events in Bengaluru", "", "bengaluru", None),
        ("college festivals this weekend", "college festivals", "", "weekend"),
        ("UNSC", "united nations security council", "", None),
        ("Innovation Forum", "innovation forum", "", None),
    ],
)
def test_contextual_terms(q, query, city, period):
    from app.modules.discovery.filters import contextual

    f = contextual(Filters(q=q))
    assert (f.q, f.city, f.period) == (query, city, period)


def test_explicit_filters_survive_language_modifiers():
    from app.modules.discovery.filters import contextual

    f = Filters(q="events in Bengaluru", city="Pune", period="week")
    assert contextual(f).city == "Pune" and contextual(f).period == "week"
    assert contextual(f).q == ""
    combined = contextual(Filters(q="events in Bengaluru this weekend"))
    assert (combined.city, combined.period, combined.q) == ("bengaluru", "weekend", "")
    assert contextual(Filters(q="MUN this weekend", period="today")) == Filters(
        q="mun", period="today"
    )


def test_relevance_math():
    from math import log2

    from scripts.discovery_evaluation import metrics

    actual = metrics(["miss", "right"], {"right", "other"})
    assert actual["precision@5"] == 0.2 and actual["recall@10"] == 0.5
    assert actual["rr"] == 0.5 and actual["ndcg@10"] == pytest.approx(1 / (log2(3) + 1))
    assert all(v == 0 for v in metrics([], {"right"}).values())
    with pytest.raises(ValueError):
        metrics(["right", "right"], {"right"})


def test_multiple_category_bind():
    from uuid import uuid4

    ids = [uuid4(), uuid4()]
    query, values = statement(Filters(category_ids=ids))
    assert values["category_ids"] == ids and "c.ids &&" in str(
        query.compile(dialect=dialect())
    )
    with pytest.raises(ValueError):
        Filters(category_ids=ids * 6)


def test_kolkata_adjacent_days():
    first = bounds(
        Filters(period="today"), datetime(2026, 12, 31, 18, 29, 59, tzinfo=UTC)
    )
    second = bounds(Filters(period="today"), datetime(2026, 12, 31, 18, 30, tzinfo=UTC))
    assert first[1] == second[0] and second[0].year == 2027
