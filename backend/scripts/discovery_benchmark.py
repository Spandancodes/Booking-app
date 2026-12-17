"""Invoked after the original benchmark with its existing authenticated test client."""

import asyncio
import json
import math
import time
from pathlib import Path

import httpx
from sqlalchemy import event, text

from app.db.session import Session
from app.modules.discovery.filters import Filters
from app.modules.discovery.search import search


async def explain(scale, paths, viewer):
    statements = []

    def record(conn, cursor, sql, args, ctx, many):
        statements.append((sql, args))

    async with Session.begin() as db:
        conn = await db.connection()
        report = {}
        for name, path in paths.items():
            if not path.startswith("discovery/"):
                # The legacy listing has its own probe. The artist directory is HTTP only.
                continue
            statements.clear()
            event.listen(conn.sync_connection, "before_cursor_execute", record)
            try:
                filters = Filters(**dict(httpx.URL(path).params))
                await search(db, filters, viewer if "/me/" in path else None)
            finally:
                event.remove(conn.sync_connection, "before_cursor_execute", record)
            report[name] = len(statements)
            plan = []
            for sql, args in statements:
                rows = await conn.exec_driver_sql(
                    "EXPLAIN (ANALYZE, BUFFERS) " + sql, args
                )
                plan.extend(rows.scalars())
            Path(f"/artifacts/discovery-{scale}-{name}.txt").write_text("\n".join(plan))
        return report


async def stats():
    async with Session.begin() as db:
        return dict(
            (
                await db.execute(
                    text("""select blks_read,blks_hit,temp_bytes,deadlocks,numbackends,
            pg_database_size(current_database()) bytes from pg_stat_database where datname=current_database()""")
                )
            )
            .mappings()
            .one()
        )


async def measure(client, category, fixtures, counters):
    from uuid import UUID

    account = await client.get("users/me")
    account.raise_for_status()
    viewer = UUID(account.json()["id"])
    paths = {
        "search": "discovery/search?q=Campus%20festival",
        "autocomplete": "discovery/suggestions?q=Camp&limit=6",
        "category": f"discovery/search?category_id={category}",
        "recommendations": "discovery/me/search?sort=recommended",
        "location": "discovery/search?city=Pune",
        "nearby": "discovery/nearby?lat=18.52&lon=73.85&km=10&sort=distance",
        "saved": "discovery/me/search?sort=saved",
        "listing": "public/events",
        "artist": "artists?q=Nova",
        "weekend": "discovery/search?period=weekend&zone=Asia%2FKolkata",
        "typo": "discovery/search?q=hackthon",
    }
    report = []
    for scale, extra in ((1000, 400), (10000, 9000)):
        load_start = time.perf_counter()
        await fixtures(extra)
        loading = time.perf_counter() - load_start
        counts = await explain(scale, paths, viewer)
        before = await stats()
        errors = []
        samples = {k: [] for k in paths}

        async def worker(errors=errors, samples=samples):
            for _ in range(10):
                for name, path in paths.items():
                    t = time.perf_counter()
                    try:
                        if name == "nearby":
                            # Synthetic venue point. Do not request any device permissions.
                            response = await client.post(
                                "discovery/nearby",
                                json=dict(httpx.URL(path).params),
                                headers={"X-CSRF-Token": client.cookies["csrf_token"]},
                            )
                        else:
                            response = await client.get(path)
                        if response.status_code != 200:
                            errors.append([name, response.status_code])
                    except httpx.HTTPError:
                        errors.append([name, "http"])
                    samples[name].append((time.perf_counter() - t) * 1000)

        cpu, mem = counters()
        start = time.perf_counter()
        await asyncio.gather(worker(), worker())
        elapsed = time.perf_counter() - start
        end, rss = counters()
        total = sum(len(v) for v in samples.values())
        report.append(
            {
                "generated": scale,
                "workers": 2,
                "requests": total,
                "rps": total / elapsed,
                "error_rate": len(errors) / total,
                "backend_cpu_cores": (end - cpu) / elapsed,
                "backend_memory_mib": [mem, rss],
                "load_and_analyze_seconds": loading,
                "errors": errors,
                "before": before,
                "after": await stats(),
                "search_statements": counts,
                "ms": {
                    k: {
                        str(p): round(sorted(v)[math.ceil(len(v) * p / 100) - 1], 2)
                        for p in (50, 95, 99)
                    }
                    for k, v in samples.items()
                },
            }
        )
        Path("/artifacts/discovery-benchmark.json").write_text(
            json.dumps(report, indent=2)
        )
        if errors:
            raise RuntimeError("Discovery benchmark errors")
