# Discovery performance experiment

Run `./scripts/test-acceptance.sh` in a Docker-enabled workspace. The existing [benchmark](../backend/scripts/benchmark.py) creates 600 synthetic records. After its baseline run, [discovery_benchmark.py](../backend/scripts/discovery_benchmark.py) adds 400, then 9,000. The scale names refer to generated benchmark events in addition to existing fixtures and browser-created records. The Mac run on 22 December produced the local measurements below.

At each scale two asynchronous workers each run ten rounds across eleven paths, giving 220 requests. These cover festival search, autocomplete, a category, personalized recommendations, city, nearby, saves, public listings, artist lookup, local weekend and a typo. The nearby POST uses a synthetic point. Most generated events are online so the workload underrepresents dense geographic results. The 50,000-event option was deferred pending smaller-scale resource evidence.

Inspect `.artifacts/phase-3/acceptance/discovery-benchmark.json` for endpoint nearest-rank p50, p95 and p99 milliseconds, aggregate requests per second, errors, read-model SQL counts, block reads, hits, temp writes, connections, database size and deadlocks. With 20 observations per endpoint, p99 is the maximum. The benchmark counts statement executions around the search service. Authentication queries and connection acquisition are outside that count. HTTP timings include those costs. Plan probes use the authenticated viewer for saved and recommendation reads. Artist lookup is timed over HTTP only. The legacy listing has a separate probe. Compare load and analyze duration, error fraction and before/after database counters. Connection snapshots cannot reveal peak pool use. The existing cgroup readings describe the application container.

Inspect `discovery-*-*.txt` for EXPLAIN ANALYZE with buffers. Look for bitmap scans on discovery_words and discovery_title, estimated versus actual candidate counts, recursive CTE growth, repeated lateral scans and disk sorts. An indexed branch may still accompany a wide scan for fields on related records. Compare a selective typo with the high-frequency prefix before changing an index. Investigate pool waits if HTTP tails rise without higher SQL execution times. Consider a separate search projection only after measuring repeated join cost and designing transactional invalidation.


[Phase 2E](phase-2e-acceptance.md) reported p95 of 5.83, 11.49 and 37.58 ms and 268.3, 466.1 and 411.9 requests per second for the legacy workload at one, four and eight workers. Compare that workload on the same hardware before attributing a difference to discovery. The new two-worker mix has different endpoints and dataset sizes. No comparative result is available.


## Mac measurements • 22 December 2026

Milliseconds per request, p50 / p95 / p99. Both 220-request samples reported zero unexpected errors. The mixed workload reached 102.22 and 13.96 requests/s respectively.

| Route | 1,000 generated | 10,000 generated |
|---|---:|---:|
| search | 69.05 / 74.42 / 75.62 | 652.02 / 665.26 / 668.98 |
| autocomplete | 58.03 / 63.64 / 65.53 | 534.88 / 580.05 / 584.34 |
| category | 11.5 / 14.35 / 19.74 | 52.11 / 54.47 / 57.06 |
| recommendations | 16.15 / 18.25 / 22.76 | 91.3 / 93.28 / 94.06 |
| location | 7.03 / 8.16 / 8.58 | 23.25 / 25.47 / 27.86 |
| nearby | 6.98 / 8.79 / 9.41 | 16.87 / 18.79 / 20.89 |
| saved | 6.78 / 8.55 / 11.8 | 14.6 / 17.97 / 18.0 |
| listing | 6.03 / 7.8 / 10.32 | 30.32 / 33.78 / 34.63 |
| artist | 2.53 / 3.76 / 4.3 | 2.09 / 3.74 / 3.91 |
| weekend | 6.49 / 8.3 / 9.92 | 19.66 / 23.17 / 24.36 |
| typo | 24.58 / 27.03 / 27.07 | 196.28 / 204.17 / 212.18 |


The 10,000-event broad search plan in discovery-10000-search.txt took 527.859 ms. A sequential scan matched 8,000 candidates. A broad match leaves substantial per-row ranking work even with indexes. Compare selective plans before changing index design. This local result provides no production capacity guarantee.
