# Evaluation follow-up — 6 December 2026

This implements the actionable changes from the [5 December evaluation](app-evaluation-2026-12-05.md).
Product-retention, startup registration, reminders, browser companions and pilot
features were excluded after the owner's scope clarification. Each fix was
committed separately. The published 0.4.0 installers have not been replaced.

## Implementation map

| Finding | Result | Main commits |
| --- | --- | --- |
| 1. Native Windows diagnostics | Pointer-sized Win32 declarations; source and packaged self-tests reject captured native faults. | `f130d93` |
| 2. Partial refresh persistence | Account-bound, complete-course checkpoints; failed scopes retain prior data. Links checkpoint before size checks. | `f679ad0`, `4d710f3` |
| 3. Retry deadlines | Numeric/date Retry-After, origin-wide cancellable waits, scoped retries and randomized fallback delays. | `7413122`, `fc87c1f` |
| 4. Request efficiency | Category/request/failure/retry/timing measurements, duplicate-response reuse, bounded cache, live conditional-request probe. Existing 40/32/24 limits retained. | `6a65731` |
| 5. Resource bounds | Stream-time 16 MiB response and 32 MiB batch limits; 64 MiB estimated response cache; six bridge workers and 32 queued actions; input bounds and schemas. | `4ff7519`, `6a65731`, `c5e7d29` |
| 6. Download provenance | Windows Internet-zone ADS and macOS quarantine applied before publication, including generated ZIPs. Source metadata excludes paths and queries. | `e7a4392` |
| 7. Dependencies | setuptools 84.1.0 and pip 26.3 pinned; CI checks direct pins and installed distributions with OSV and retains an inventory. | `e5f62b7` |
| 8. Authentication cleanup | Retired unused legacy browser authentication; shared request policy requires exact HTTPS origins. | `9c95a16` |
| 9. Storage transparency | Anonymous per-account category sizes and update dates; confirmed course-cache clearing includes backups and keeps secrets/preferences separate. | `8d3a06e` |
| 10. Incomplete courses | Counts, per-course reasons, explicit coverage status and content-only retries; unselected course records remain unchanged. | `7c84696` |
| 11. Keyboard Contents | Real folder buttons, Enter/Space, focus movement and Back restoration in Folder, Tree, Columns and selected-folder flows. | `9d65fb2`, `7b20cf7` |
| 12. HTML coursework | Attachment/destination checks distinguish downloads from login pages; uncertain responses trigger an identity check. HTML is saved, not rendered in the app. | `fbf97eb` |
| 13. Queued downloads | One cancellable queue slot waits for indexing; session/account checks precede downloading and launch coordination prevents competing navigations. | `d3a59b2`, `31c0898` |
| 14. Narrow navigation | Labeled navigation wraps without hiding the final buttons. | `df97a3c` |
| 15. OAuth callback UX | Validate route/state/parameters before acceptance; ignore unrelated requests, bound accepted socket reads, expose Cancel. | `962cc54` |

## Verification

- 135 isolated Python regressions passed, plus JavaScript syntax and all 16 JavaScript regression suites. Fixtures cover partial/restarted checkpoints, cancellation during size checks, targeted course retries, response budgets, bridge bounds, origin policy, download coordination, provenance and OAuth callbacks.
- The actual retry scheduler was exercised with a simulated clock: a 120-second server instruction caused no retry before its deadline. Cancellation is checked during the wait.
- Chromium interaction checks passed login Return submission, navigation while loading, calendar combinations, grade/assignment links, partial Contents search, selected-item sorting, keyboard folder/file opening and Back. New checks cover storage confirmation, incomplete-course notices, Tree/Columns keyboard navigation and all primary buttons at 640×480, 800×600 and 1280×840.
- The Windows package built with the updated pins and passed its native self-test. The source self-test also passed after the ABI correction. Captured native diagnostics were empty; the earlier report's seven access-violation messages were not reproduced in these runs.
- A harmless Windows temporary file retained `ZoneId=3` after rename. macOS quarantine behavior was tested through a mocked platform call; native macOS warning behavior remains unverified.
- The real local OAuth listener rejected an unrelated path and wrong state, continued listening, and accepted the valid callback. Cancellation caused no token exchange. This did not exercise live Google consent or calendar writes.
- OSV reported no advisories for the 14 package/version pairs checked after the upgrades. This is a point-in-time Python-package check, not an audit of native frameworks or the interpreter.

## Live loading results

The read-only trial used a disposable native Windows WebView2 profile and the
existing account credentials. Cookies were cleared and the temporary profile was
removed. No coursework, submissions, grades or calendars were changed. Only
[aggregate evidence](../../benchmarks/app-evaluation-followup-2026-12-06.json) is retained.
The measured revision was `6a65731`; subsequent fixes received isolated tests.

| Stage | Trial 1 | Trial 2 |
| --- | ---: | ---: |
| Deadlines usable | 4.140 s | 4.308 s |
| Dashboard | 5.634 s | 5.944 s |
| File links usable | 10.328 s | 10.479 s |
| Total pipeline | 12.575 s | 12.716 s |

Both trials made 313 requests, reused 1,276 source records and fetched zero changed
details. Both preserved the complete baseline ID inventory: 42 courses, 157
assignments, 140 grades, 730 calendar records and 3,090 content nodes. Snapshot
JSON serialization/deserialization occurred between trials. Neither trial was an
actual overnight restart, and these pipeline timings exclude login, UI rendering,
normal disk saves and Google synchronization.

Request categories were identical: 192 revision/listing checks, 55 assignment
pages, 46 grade requests, 5 deadline requests, 3 course-list requests, 2 identity
requests and 10 other/course-page requests. There were no repeated URLs within a
category and no throttling. There were 103 non-success endpoint results (32.9%),
including fallback/unsupported or inaccessible endpoints; this is not a 32.9%
loss of user data. Twenty-seven course sections remained incomplete and are now
reported with reasons instead of being implied complete by `files_indexed`.

Six sampled endpoints advertised a validator, but explicit conditional requests
returned six HTTP 200 bodies and zero HTTP 304 responses. Conditional GET reuse
was therefore not enabled. A six-endpoint sample does not establish behavior for
every school endpoint. Permission checks and incomplete inventories were not
cached away merely to reduce the request count.

The earlier 12.980-second spot check is close to these results. These measurements
do not establish a statistically significant general speed improvement. They
confirm unchanged-content reuse and locate remaining request cost without raising
concurrency or trading away freshness.

## Payload measurements and remaining limits

Synthetic presentation medians were 0.2196 s for full state, 0.1230 s for the lean
dashboard and 0.0114 s for a warm cached dashboard. Full JSON was 1,247,023 bytes
versus 483,412 for the lean dashboard. A content-only payload was 746,817 bytes;
copying a staged snapshot took 0.0411 s. Existing lazy content delivery remains in
use. A new general delta protocol or shared mutable snapshot was not justified by
these measurements and was not introduced.

Optional course-cache encryption was considered but not enabled. The new panel
exposes readable JSON retention and deletion; OS protection continues to cover
credentials. Encryption would need a cross-platform key lifecycle, recovery and
migration design, and would not protect against the same logged-in user's malware.
Signing/notarization still requires the owner's production certificates. The
explicitly approved unsigned 0.4.0 exception remains in effect.

Native Apple silicon startup, real VoiceOver/NVDA, OS-level 125–200% scaling,
clean-machine installer lifecycle, real malicious-file warnings and overnight
school-side edits still need platform acceptance. Browser viewport checks and
mocked macOS metadata calls do not replace those tests. No release was published
as part of this implementation.
