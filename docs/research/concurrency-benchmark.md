# Parallel loading trials — 5 December 2026

WhiteBoard uses separate limits for content API requests, course/grade HTML pages,
assignment submission checks, and file-size checks. Increasing only the global
limit previously left several smaller fixed batches in place.

## Method

Trials used the real Windows WebView2 host and the existing account credentials,
in disposable app profiles. The normal saved dashboard was not changed. Requests
only read school data; no coursework or calendar changes were submitted.
Credentials, page bodies, URLs, and snapshots are excluded from the recorded
results. The benchmark keeps its working snapshot in memory.

The controlled request trials used 48 content API pages, 28 available course-grade
pages, and 48 assignment pages. Every sampled endpoint was warmed before timing;
browser HTTP caching and WhiteBoard's response cache were bypassed. Each limit
was tested three times, with shuffled crossover order after the first pass.

Twelve of the 40 sampled course-grade pages returned HTTP 500 even during the
low-concurrency warmup. They were excluded from the throughput comparison and
recorded separately. All timed usable-page requests succeeded, with no observed
429/503 throttling.

## Request trial results

Median elapsed seconds for the whole sample, including the native script bridge:

| Concurrent requests | 48 content pages | 28 grade pages | 48 assignment pages |
|---:|---:|---:|---:|
| 8 | 2.625 | 1.347 | 1.913 |
| 16 | 2.094 | 1.000 | 1.459 |
| 24 | 1.889 | 0.877 | 1.500 |
| 32 | 1.862 | 0.855 | 1.332 |
| 40 | 1.781 | 0.857 | 1.421 |

These samples suggest diminishing returns above 24–32. The 28-page grade sample
cannot distinguish an effective limit above 28. Assignment timings varied between
the exploratory and controlled rounds; a single fastest request trial is not a
reliable choice for the whole crawler.

## Normal refresh results and chosen limits

The deciding experiment ran the normal `fetch_snapshot(..., quick=False,
include_files=True)` path after a full in-memory baseline. Each profile ran three
times in alternating order. Login, dashboard rendering, and saving the snapshot
were outside the timed crawl; announcements and normal submission checks were
included. File content and size caches were reused equally by all profiles.

| Profile | API limit | Grade pages | Course HTML | Assignment checks | Median dashboard stage | Median complete crawl |
|---|---:|---:|---:|---:|---:|---:|
| Previous | 24 | 8 | 16 | 24 | 6.563 s | 14.234 s |
| Balanced | 32 | 24 | 24 | 24 | 6.054 s | 13.477 s |
| Selected, favoring speed | 40 | 32 | 32 | 32 | 6.123 s | 13.045 s |

The selected profile reduced total crawl time by **8.4%** and dashboard-stage time
by **6.7%** compared with the previous settings. The balanced profile reached the
dashboard about 0.07 seconds sooner but completed the crawl about 0.43 seconds
later. The selected limits favor total speed while remaining bounded.

All nine normal-refresh runs made 313 requests, reported no throttling, and kept
the same ID inventory: 42 courses, 157 assignments, 140 grades, 730 calendar
records, 3,090 content nodes, and 7 announcements. Each reused 1,276 content
records and fetched zero changed records. These checks establish that the limits
did not drop records in this trial, not that Blackboard exposed every item:
27 course-content sections remained marked incomplete in every profile.

An earlier quick-path experiment favored the balanced profile; it was superseded
by the normal-path result above. Three trials remain a small sample, so differences
of a few hundredths of a second should not be treated as significant.

The defaults are now **40 API / 32 HTML and assignments / 24 file-size checks**.
Stages run sequentially rather than adding these into one larger pool. Limits
fall when Blackboard returns 429/503, including throttling hidden by a successful
retry. Size checks share this slowdown and retain their independent cap of 24.
No automatic upward ramp is used during a session after backoff.

Aggregate measurements are in
[`benchmarks/concurrency-2026-12-05.json`](../../benchmarks/concurrency-2026-12-05.json).
There were 45 timed request trials (1,860 successful requests) and nine timed
normal-refresh trials. All 109 Python tests and JavaScript regressions passed,
including worker bounds, retry accounting, adaptive batching without skipped
URLs, metadata-only requests, and incremental cache reuse.

## Reproduction

Use the bundled development Python or a compatible Windows Python installation:

```powershell
python tools/benchmark_concurrency.py --live --base-url https://YOUR-SCHOOL --credentials credentials.txt
python tools/benchmark_concurrency.py --live --pipeline --base-url https://YOUR-SCHOOL --credentials credentials.txt --output build/concurrency-normal-results.json
```

The credentials file contains the username and password on its first two nonempty
lines. The tool never prints them. The first command runs request samples; the
second builds an in-memory baseline, then compares normal incremental refreshes
with `quick=False`, including announcements and the normal submission checks.
The sample runner stops increasing pressure on a workload if errors or throttling
appear. Both commands run against the live service and should not be looped as a
load test.

WebView2 may retain temporary profile locks after exit. The runner attempts cookie
clearing and bounded cleanup, and records `profile_cleanup_pending` if cleanup
cannot finish.

These measurements apply to this Windows machine, account, and network. They do
not establish a universal optimum or native macOS performance. File-size checks
retain their existing 24-request cap; they were not separately swept in these
trials.
