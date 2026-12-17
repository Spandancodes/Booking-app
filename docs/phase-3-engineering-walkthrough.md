# Phase 3 engineering laboratory

Start with [the acceptance report](acceptance-report.md). The exercises below distinguish executed assertions from experiments waiting for infrastructure. Use the repository root and the standalone acceptance entrypoint. Never point pytest at development or demonstration data.

## Lab 1 • Retrieve a mixed-domain event

A student types a committee, a genre or a discipline instead of an event title. Follow [normalize and Filters](../backend/app/modules/discovery/filters.py) into [statement](../backend/app/modules/discovery/search.py). Inspect the test input `ＤＪ—Night!`. Unicode compatibility conversion, lowercasing and tokenization reduce it to two words. The database turns words into searchable units called lexemes. The simple dictionary keeps the spelling and does not remove common stop words such as ‘in’. contextual() consumes ‘events in Bengaluru’ as a city modifier and extracts ‘this weekend’ first so the two can coexist. Explicit filters override inferred values. A bare UNSC expands to the committee name. A stemming dictionary would reduce grammatical variants but could change proper names and abbreviations.

[0009](../backend/alembic/versions/0009_discovery.py) builds a tsvector expression with weighted positions. An inverted GIN index maps each lexeme back to candidate rows. The tsquery generated for two search terms requires both prefixes. The second candidate branch handles matches split between title and program. Read the DOMAIN expression and verify that a committee is included and a bus route is absent.

Run `cd backend && python -m pytest -q tests/unit/test_discovery.py -k 'normalize or bound_search'` in a configured Python environment. These assertions passed within the native suite. They compile the statement for asyncpg and inspect the binds. Compilation cannot establish index usage. For that experiment run `./scripts/test-acceptance.sh` and follow [the plan inspection guide](discovery-performance.md).

## Lab 2 • Ranking and mistakes

Search for `hackthon`. Prefix matching misses a missing letter. Trigram similarity measures overlap between short character sequences and pg_trgm can compare the query against a matching extent in a longer text. Read the exact and prefix bonuses and the bounded cover-density score in search.py. Cover density rewards nearby terms. The normalization flag compresses its effect so descriptions cannot dominate an exact title.

Run `./scripts/test-acceptance.sh --category api`. In [test_relevance_matrix](../backend/tests/test_discovery_api.py) each query is submitted to the real API against [the reviewed fictional catalog](../backend/scripts/discovery_catalog.py). Compare the recorded rank with its expected event, then inspect per-field matches before changing the threshold. [The relevance guide](search-relevance.md) defines precision and reciprocal rank. Execution is pending. A failed query could indicate a missing program label, an unannounced performer, or an overly selective similarity threshold.

## Lab 3 • Time, space and pagination

A Sunday near a clock change is not always 24 hours long. In filters.bounds construct midnight in the chosen IANA zone before PostgreSQL compares instants. The New York spring weekend assertion measures 47 hours. The monthly example crosses midnight from UTC into Kolkata. Run `cd backend && python -m pytest -q tests/unit/test_discovery.py -k 'midnight or sunday or invalid_filters'`. All selected cases passed within the unit run.

Manual city matching uses the approved host city without requiring coordinates. Distance queries exclude online events and venues missing either coordinate. The venue filter in search.py first removes impossible latitude differences, then computes the great-circle distance with Haversine. The sine of half the longitude difference also handles the antimeridian. A full spatial extension would add provisioning and migration work. Inspect the combined-location test in the API suite for a zero-distance point and a far-away exclusion. This stage needs PostgreSQL.

Offset pagination performs a bounded skip after sorting by score, start and ID. Compare the concatenated three-row pages to the ordered fixture IDs. A publication can shift offsets. A keyset cursor would instead resume after the last score, time and UUID, and would need a stable clock for decaying scores. Passing an unsupported cursor is rejected in the native tests. The page traversal and race checks remain unexecuted.

## Lab 4 • Visible data and concurrent preferences

Track `visible_ids()` in [events/public.py](../backend/app/modules/events/public.py) from approved roots to children. Begin with a saved child and make the parent private. The edge remains in saved_events. The recursive join removes the child from every discovery read. Change a performer's status and observe why a billing snapshot alone is insufficient. The program detail reader also excludes excursion logistics.

[The write handlers](../backend/app/modules/discovery/router.py) use the request transaction, authenticated identity, a user-row lock and unique relationships. Concurrent sets of interests serialize as whole replacements. A preliminary existence check alone could allow duplicates under races. Look at the independent requests using asyncio.gather and the subsequent fresh Session queries in test_discovery_api.py.

Run `./scripts/test-acceptance.sh --category concurrency`, then `./scripts/test-acceptance.sh --category security`. The full entrypoint runs both. Neither ran here. Debug lock waits by checking transaction lifetimes and lock order. For stale results inspect the current approval event_version, publication status, ancestors and authenticated user. Never inspect raw cookie or email token values in logs.

## Lab 5 • Personalization and cold start

Set Robotics in the preferences form. The API accepts an allowlisted topic with no category FK or a category with no topic. A topic hit in the public track earns an interest contribution. The first match per category enters round one. Without any edges the same window function distributes first picks across categories using time and qualifying saves. Compare [the scoring formula](recommendation-engine.md) with the SQL and the reason builder. The native response test checks explanations and removal of internal scores.

Run the API suite for test_topic_interest_and_strict_validation and test_popularity_threshold. The third distinct save should make a record eligible for trending. Verify that heat remains private. This experiment and weight validation await PostgreSQL. Individual browsing histories are unnecessary for this method.

## Lab 6 • Client requests and cache invalidation

Inspect QueryBox, useResults and EventCard in [market.tsx](../frontend/src/features/discovery/market.tsx). A 280 ms timer is cleared on input change. Suggestions render only when the current input agrees with the requested term. TanStack keys partition asynchronous responses by parameters and account. A mutation invalidates the discovery prefix. The provider clears other tabs on account changes without transmitting credentials. A nearby request uses transient React state and POST. Bookmarks retain ordinary filters.

Run `cd frontend && npm test -- src/features/discovery/market.test.tsx`. The 12 new component cases passed as part of the full 60. The tests mock the API boundary, change roles and viewer IDs, inspect URL submissions and wait for rendered outcomes. In a browser, check the requests for an old query and the returned identity if a previous result remains. Browser journeys in [events.spec.ts](../frontend/e2e/events.spec.ts) require the real stack. Their 13 new names were discovered only.

## Lab 7 • Measure and reproduce

Run `./scripts/test-acceptance.sh` for migrations, regressions, browser journeys, audits and benchmark generation. Inspect the stage summary before using any evidence. [Performance notes](discovery-performance.md) explain sample sizes, plan locations, pool limitations and debugging. The project isolation check ran successfully. Docker server access failed before service startup. No performance or relevance conclusions can be drawn.

After acceptance, for a separate local visual demonstration run `./scripts/phase3-preview.sh` on a Docker-enabled machine. It creates a unique project using compose.test.yaml plus dedicated preview overlays, seeds fictional River College and Summit Institute records, and exercises the discovery journeys internally. The final overlay exposes only the frontend on http://127.0.0.1:3410/ and configures its origin. Use the local fixture sign-in flow from frontend/e2e/events.spec.ts with the guarded identities in backend/scripts/seed_acceptance.py. Choose visitor for a student, producer for an organizer or reviewer for approvals. Set interests at /preferences and inspect /saved. Keep credentials out of reports. The gallery helper in frontend/e2e/phase3-gallery.ts exercises 1440×900, 768×1024 and 390×844 layouts. Its nearby example supplies a fictional coordinate to the real client. The script writes the project name to `.artifacts/phase-3-preview/project.txt` and builds `.artifacts/phase-3-preview/index.html` only after the required PNGs exist. Screenshots exclude sign-in and account action forms. Neither the local site nor gallery was created in this run.

## Reproduce the local fallback

The ignored cache paths below are specific to this workspace. With the full declared dependencies installed, run `cd backend && python -m pytest -q tests/unit` instead. The local runs used separate compatible interpreters sequentially. Neither touched a database.

```sh
cd backend
../.artifacts/phase-3/env/bin/python -m pytest -q tests/unit --ignore=tests/unit/test_files.py --tb=short
PYTHONPATH=$(cat ../.artifacts/phase-3/py312path) .venv/bin/python -m pytest -q tests/unit/test_files.py --tb=short
cd ../frontend
npm run lint
npm run typecheck
COVERAGE_DIR=../.artifacts/phase-3/frontend-coverage npm test -- --coverage
NEXT_TELEMETRY_DISABLED=1 npm run build
```

The repeated results were 145 and 7 backend passes and 60 frontend passes. The normal isolated entrypoint still needs PostgreSQL 17, Mailpit, the complete Python dependencies and Chromium.
