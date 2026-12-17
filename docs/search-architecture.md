# Discovery search architecture

The read path starts in [discovery/router.py](../backend/app/modules/discovery/router.py). The dependency on the existing request session creates one explicit transaction. Both anonymous and verified requests call [search.statement](../backend/app/modules/discovery/search.py). Suggestions use the same statement with a bounded first page, then project title and public key. A response contains no total count.

## Candidate retrieval

[Revision 0009](../backend/alembic/versions/0009_discovery.py) installs pg_trgm and two partial GIN indexes on published public events outside the explicit adult-only audience. The expression index combines title, short description and public body with weights A, C and D. A second index uses gin_trgm_ops on the title. An ID subquery keeps the indexed predicates separate from related data. The planner chooses whether to use either index. There is no background indexer.

A second branch builds a live vector from approved relations and event text. This allows one term to match a discipline and another a title. It can be expensive for broad searches. Related labels come from current categories, approved host name and city, venue name, format and announced billing snapshots for verified artists. Genres must still be active, linked and in the snapshot. Per-event lateral aggregates retain one row per event. Poster selection orders by display order and UUID.

| Program kind | Searchable data |
|---|---|
| MUN | MUN alias, committees, agenda |
| Hackathon | Tracks and hackathon alias |
| Sports and marathon | Discipline or distance with km and marathon |
| Academic and entertainment | Subject or show format |
| Excursion | Generic field trip and excursion aliases plus approved event text |

The ordinary title and descriptions are organizer-supplied public copy. Human review remains necessary if private information is pasted into those fields. JSON keys outside the allowlist, invitation recipients, schedules with meeting links, internal review remarks and transport plans are excluded.

## Visibility and freshness

PostgreSQL keeps expression indexes transactional. The final query joins the recursive [public scope](../backend/app/modules/events/public.py) against a statement snapshot. A published row must belong to an approved institution with an approved review exactly two versions behind the event. Each parent must independently satisfy that rule and public audience policy. A save or follow supplies no permission. A concurrent committed cancellation is observed on the next request. An already displayed response can become stale.

## Dates, distance and pages

Calendar filters interpret inclusive start and end dates in an IANA zone, default Asia/Kolkata. Local midnight at the next date is exclusive. Weeks start Monday and weekends span Saturday through Sunday. The base feed includes ongoing events until their end. Calendar filters apply to start time. Education matches open or explicitly listed levels on the event. Check the complete eligibility policy including ancestors on the detail page.

City means host city because venues have coordinates but no structured city. Coordinates are optional. Nearby requests exclude online and ungeocoded records. A latitude band of radius / 110 degrees precedes the Haversine calculation using a 6,371 km sphere. No longitude band means no antimeridian split. This is an estimate, not a routing service.

Every sort ends with start time and UUID. An extra row determines whether a subsequent page exists. Limit 1–40, offset 0–5,000. Offset works for shallow browsing with a stable set. Between requests, insertions, changed signals and withdrawals can shift rows. A future cursor would need the complete order tuple plus frozen scoring time and filter binding. Unknown cursor parameters currently return 422.

See [relevance](search-relevance.md), [privacy](discovery-security.md) and [performance](discovery-performance.md).
