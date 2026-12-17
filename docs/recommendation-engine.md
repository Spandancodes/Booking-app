# Recommendations and trending

The recommended sort in [search.py](../backend/app/modules/discovery/search.py) first uses exactly the ordinary visible event set. It adds the following signals.

| Signal | Contribution |
|---|---:|
| Explicit category or curated subject match | 40 once |
| An announced artist the viewer follows | 35 once |
| A followed approved host | 25 |
| Soonness | 10 / (1 + weeks until start) |
| Freshness | 5 / (1 + weeks since publication) |
| Qualifying popularity | Up to 10 |

Negative time differences are clamped to zero. Requested city and radius are hard constraints. Explanations cite matched names, a selected city or upcoming category. Ranking uses neither private student data nor eligibility as engagement features. Clearing interests and follows preserves saves. Interests can be empty.

The recommended order takes the highest scoring record from each first alphabetical category, then second-ranked records, and so on. Within a round it uses score, start and UUID. This protects variety during cold start but can delay a second strong match from the same category. It cannot guarantee domain balance when the catalog itself is sparse or contains many similar categories. The homepage provides six domain entry points as well.

## Trending

One current save per verified account and event is enforced at write time by the verified dependency and composite primary key. Count current saves created in the last seven days. Below three saves, heat is zero. Otherwise sum exp(−age in days / 3) and cap at ten. Trending lists only events with positive heat. No counts, follower identities or per-user histories are published. Saves from later-deactivated accounts can remain. Removing and recreating a save can refresh its timestamp. This is a modest abuse barrier, not Sybil resistance. Small cohorts can reveal threshold crossings. Production discovery stays closed.

The tests for simultaneous writes, threshold crossing, topic matching, reset, isolation and visibility are in [test_discovery_api.py](../backend/tests/test_discovery_api.py). No recommendation weights or privacy thresholds have been validated in a live deployment.

## Persona experiment

Run `./scripts/test-acceptance.sh --category api`. [PERSONAS](../backend/scripts/discovery_evaluation.py) defines A entertainment, B diplomacy, C technology, D sports, E mixed domains and F a new account. [test_personas](../backend/tests/test_discovery_api.py) changes accounts, writes explicit interests for A–E and records the first five positions. Each personalized list must lead with an explained match and contain two judged items within five. F must span five categories. All six orders must differ, contain no duplicates and omit the private rehearsal. A personal save affects the saved list and may contribute to aggregate heat. It has no standalone preference bonus.

If two orders coincide, compare the account returned by the session, persisted category IDs, approved artist links and category rounds before changing weights. Topic and category matches share one bonus. No persona orders were measured in this session.
