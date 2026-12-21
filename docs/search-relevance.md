# Relevance experiment

[Filters](../backend/app/modules/discovery/filters.py) normalize input with Unicode NFKC, lowercase it and extract word sequences. A query can contain up to 100 characters and 12 tokens. The server appends prefix operators and joins tokens with AND. For example, the normalized phrase `python workshop` becomes `python:* & workshop:*`. Parameters remain bound. PostgreSQL's simple dictionary keeps terms like EDM and MUN intact. This sacrifices language-specific stemming.

[Search](../backend/app/modules/discovery/search.py) also accepts the pg_trgm title word-similarity operator. Queries of four or more characters have a second word-similarity path over title and related labels at 0.40. It trades precision for typo recall. This branch can retrieve partial matches to multiword queries.

| Contribution | Maximum points |
|---|---:|
| Exact lowercase title, otherwise title prefix | 200 or 100 |
| All query prefixes present in title or descriptions | 20 |
| Cover density with normalization flag 32 | 10 |
| Category similarity | 20 |
| Performer and genre similarity | 16 |
| Host similarity | 12 |
| Program similarity | 10 |
| Title similarity | 8 |

The secondary terms sum to at most 96, so the exact and prefix bands are disjoint. Punctuation and compatibility normalization of the query may prevent a raw title bonus. Weights are hypotheses pending a PostgreSQL run.

## Evaluation

[The catalog](../backend/scripts/discovery_catalog.py) supplies 11 public items and one private control. The 19-query matrix in [test_discovery_api.py](../backend/tests/test_discovery_api.py) designates one relevant event per query. All others are distractors. Examples include United Nations Security Council → Meridian MUN, Robotics hackathon → Circuit Sprint, maraton → City Run and tecnho → Pulse. The private rehearsal must never appear.

Precision at one measures how often the first result is correct. Mean reciprocal rank at five gives rank two half credit and ranks after five zero. The test records each rank and both metrics in pytest properties before asserting that every primary target is first. Run `./scripts/test-acceptance.sh --category api` and inspect `.artifacts/phase-3/acceptance/backend-api.xml`. PostgreSQL could not start in this session. The subsequent Mac run is recorded below.

### Broader evaluation

The [fixed judgments](../backend/scripts/discovery_evaluation.py) refer to zero-based catalog positions. The first twelve entries belong to the original host and six more to Summit Institute in Bengaluru. Position 11 is a private control. Keep this order fixed when comparing runs. The 33 queries include names, descriptions, subjects, competitions, artists, genres, field trips, city and weekend phrases, UNSC and all five requested spelling errors. For example, “robotics” accepts positions 3 and 14 while “football tournament” accepts only 4. A cultural result at rank one for a sports-only query fails even if the aggregate looks good.

Run `./scripts/test-acceptance.sh --category api`. In test_judgments each request retrieves up to 40 records, enough for this 18-record corpus. The test records the actual order and scores in backend-api.xml before checking first results. Empty, punctuation-only, oversized and nonsense inputs have separate assertions. Inspect a failing query's indexed title, linked labels, approval status and date limits before adjusting weights.

| Metric | Calculation and diagnostic value |
|---|---|
| Precision@5 | Relevant first-five hits divided by five. Empty slots count as misses. One known positive caps this score at 0.2 even with a perfect first result. |
| Recall@10 | Relevant first-ten hits divided by all known positives. Missing city or category matches reduce it. |
| MRR | Average of the reciprocal of the first relevant rank, with zero for no hit. This rewards fast access to a known item. |
| NDCG@10 | Sum 1/log2(rank+1) for relevant first-ten hits and divide by the ideal sum. This distinguishes two orders that retrieve the same set. |

All four aggregates weight each query equally. test_relevance_math passed on hand-computed lists, including absent and duplicate hits. The corpus has few positives per query and two cities. Its results cannot establish general relevance. On 22 December the Mac run measured Precision@5 0.28485, Recall@10 1.0, MRR 1.0 and NDCG@10 1.0. The diplomacy conference query now ranks its intended event first.
