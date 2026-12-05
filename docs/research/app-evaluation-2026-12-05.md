# Application evaluation — 5 December 2026

Evaluated revision: `aafab32` (the source/documentation reorganization).

The core workflows pass the existing regression suite, and incremental refresh
reuses unchanged content successfully in the live account tested. The most useful
next work is preserving successful work during partial refreshes, resolving native
Windows diagnostics, making folder navigation keyboard accessible, and improving
download handling. Increasing concurrency further is not the first recommendation.

This is a test and source review, not a security certification. Findings below
distinguish reproduced behavior, code-review risks, and proposed experiments.
P1 means address in the next development cycle; P2 means planned improvement;
P3 means an optimization or usability refinement. These are implementation
priorities, not vulnerability severity ratings.

## Tests and measurements

| Check | Result |
| --- | --- |
| Isolated Python regressions | 112 passed, 1.312 seconds for unittest execution. |
| JavaScript syntax and regression suites | All passed. |
| Chromium interaction checks | Passed login Return submission, navigation during loading, four calendar combinations, grade links, assignment resources, partial Contents search, Back, file activation, and selected-item sorting. |
| Windows source native self-test | Reported success and exited 0, but emitted seven access-violation diagnostics. See finding 1. |
| Live school read-only crawl | Completed a forced full crawl followed by one incremental crawl, using an isolated native WebView2 profile. Cookies were cleared and temporary profile cleanup completed. |
| Local presentation benchmark | Compared uncached, cached, lean, and warm dashboard construction with synthetic data. |
| Additional targeted probes | Reproduced lost partial-refresh persistence, keyboard-inaccessible folders, shortened Retry-After waits, rejected HTML attachments, and misleading OAuth callback success. |
| Build-dependency advisory lookup | OSV returned one low-severity advisory for the 13 pinned packages queried. This is a direct-pin check, not a complete transitive dependency, interpreter, or native binary audit. |

The live inventory contained 42 courses, 157 assignments, 140 grades, 730 calendar
records, 3,090 content nodes, and 7 announcements. Only aggregate measurements are
recorded here. No assignments were submitted, grades changed, or calendar writes
performed. Screenshots use synthetic courses and files.

### Loading results

| Measurement | Time |
| --- | ---: |
| Forced full crawl, preparation at API concurrency 24 | 100.336 s |
| Incremental crawl: deadlines available | 4.255 s |
| Incremental crawl: dashboard stage | 6.073 s |
| Incremental crawl: file-link stage | 10.749 s |
| Incremental crawl: complete | 12.980 s |

The incremental run used the current limits: 40 API, 32 HTML/assignment, and 24
metadata requests. It reused **1,276 content records**, fetched **zero changed
records**, made **313 network requests** in 25 batches, encountered no throttling,
and preserved the baseline ID inventory. Content records and visible file nodes
are different units: one record can contain multiple nodes.

These timings exclude login, dashboard rendering, disk persistence, and Google
sync. The previous snapshot was reused in memory; this was not an overnight
restart test. The full and incremental runs also used different API limits, so
their ratio is not a controlled speedup estimate. One fresh incremental run is a
spot check; the [earlier repeated trials](concurrency-benchmark.md) provide a
better basis for the concurrency defaults.

Twenty-seven course-content sections remained incomplete despite an empty
top-level error list and `files_indexed=true`. The app does display a generic
Contents notice; see finding 10 for making this state more useful.

Synthetic presentation results (three samples per case, median):

| Case | Time | Serialized JSON bytes |
| --- | ---: | ---: |
| Full state without title cache | 1.0048 s | 1,246,956 |
| Full state with title cache | 0.2219 s | 1,246,956 |
| Lean dashboard | 0.1285 s | 483,345 |
| Warm cached dashboard | 0.0104 s | 483,345 |

A separate flat-file Contents probe rendered ten paginated results for both 3,090
and 12,000 synthetic matches. Five synchronous search/render samples had medians
of 4.6 ms and 7.1 ms respectively. These exclude the 120 ms typing debounce,
browser painting, bridge transfer, deep folder hierarchies, and realistic course
distribution. They suggest that basic paginated search is currently a lower
priority than network and refresh-state work, not that all large accounts are fast.

## Reliability and loading improvements

### 1. P1 — Resolve Windows native diagnostics and strengthen smoke-test criteria

**Evidence:** The current native self-test reported `passed: true` and exited zero
while printing seven `Windows fatal exception: access violation` diagnostics.
The same behavior was reproduced on the pre-reorganization baseline during the
layout validation. This is therefore not evidence that moving files caused it.

The Win32 binding also leaves important signatures undeclared: a fresh-process
probe found no `argtypes` for `CreateWindowExW`, `RegisterClassW`, or `LoadCursorW`,
and their default return type was a 32-bit `c_long`. Handle-returning functions
need pointer-sized return types. This is a concrete binding defect/risk, but it
has not been established as the cause of every diagnostic.

**Improve:** Define and verify all Win32 signatures in one binding module, check
API return values and last-error codes, and distinguish handled native exceptions
from actual crashes using native debugging. Make release checks capture and
review unexpected native diagnostics instead of trusting exit code alone.

**Acceptance:** Repeated startup, resizing, tab open/close, cancellation, and
sign-out tests on clean Windows installations produce no unexplained diagnostics
and preserve pointer-sized handles. Sources: [native host](../../src/host/_windows.py),
[smoke check](../../src/host/windows_smoke.py).

### 2. P1 — Persist successful content work even when another refresh section fails

**Evidence:** A synthetic refresh returned a newly indexed file plus a temporary
grade error. The file became visible in memory, but neither `save_cache()` nor
`save_crawl_cache()` ran. Restarting cannot recover that new content from this
refresh. The current all-or-nothing rule protects the last complete snapshot,
but can cause repeated work when an unrelated section fails.

**Improve:** Keep the last complete snapshot and save a separate account-scoped
checkpoint for successfully verified content. Record completion per course and
stage. Merge only validated scopes; incomplete scopes must retain prior data and
must not advance deletion confirmation. Prefer the newest valid checkpoint when
starting the next authenticated refresh.

**Acceptance:** Crawl succeeds for course A and fails for course B, then restart.
A's unchanged records are reused; B's prior files remain; no removal is inferred
from B's failed listing. Sources: [refresh worker](../../src/crawl.py),
[cache storage](../../src/blackboard/store.py).

### 3. P2 — Respect server retry deadlines and make slowdown cancellable

**Evidence:** Executing the actual fetch script against a synthetic `429` response
with `Retry-After: 120` scheduled an 8,000 ms delay. Both normal requests and
metadata requests cap waits at eight seconds. Lowering concurrency after a batch
helps, but still retries earlier than this server instruction permits.

**Improve:** Parse numeric and HTTP-date Retry-After values consistently. Pause
the affected origin until the stated time, or defer that work with a visible
retry time. Use cancellation-aware timers and jitter for fallback exponential
backoff. Separate the per-attempt timeout from the overall retry budget so a long
valid delay does not consume the next attempt's entire allowance.

**Acceptance:** A simulated 120-second instruction produces no request before
the deadline; cancellation returns promptly; other cached pages stay usable.
Source: [request and metadata scripts](../../src/session.py).

### 4. P2 — Reduce repeated requests before increasing concurrency

**Evidence:** The unchanged incremental crawl still made 313 requests while
fetching zero changed content records. Therefore a request counter alone can
make reuse look ineffective even when file details are being reused correctly.
Some requests are necessary for fresh grades, deadlines, permissions, and listings.

**Improve:** Break down timings and requests by endpoint class and reason:
identity, course listing, deadlines, grades, revision check, changed detail,
unknown size, and retry. Compare identical consecutive requests within a refresh.
Measure conditional GET support before using ETag or Last-Modified; do not assume
the school supports these consistently. Consider configurable freshness windows
for expensive archived-course metadata, while keeping active deadlines current.

**Acceptance:** Report both time to usable deadlines and total refresh time,
request counts by class, failure rate, and identical inventories across repeated
trials. Keep the existing 40/32/24 defaults until measurements justify a change.
Sources: [session](../../src/session.py), [crawler](../../src/blackboard/api.py).

### 5. P2 — Bound response memory and bridge work

**Evidence:** The 16 MB response check occurs after `await res.text()` has read the
entire body. Up to 40 responses can be active, and response strings also cross the
native bridge. The Windows bridge starts a new daemon thread for each request.
No memory-exhaustion or thread-exhaustion attack was attempted.

**Improve:** Read response streams with an enforced byte limit and cancel as soon
as the limit is exceeded. Set a budget across concurrent responses as well as per
response. Use a bounded native request executor, route schemas, request-size
limits, and cancellation. For stage updates, measure delta payloads and avoid
deep-copying/retransmitting unchanged collections unnecessarily.

**Acceptance:** Oversized synthetic responses stop at the budget, memory remains
bounded, and a flood of local UI calls cannot create unbounded workers. Sources:
[fetch scripts](../../src/session.py), [bridge](../../src/host/_windows.py),
[stage publication](../../src/present.py).

## Security improvements

Existing protections are worth keeping: the dashboard has a restrictive CSP;
native bridge access is restricted to the app's local pages; credentials use
DPAPI/Keychain; login autofill checks the exact school origin; assignment text is
escaped; downloads use bounded streaming and collision-safe temporary files; and
Google authorization uses random state plus PKCE. Existing regression checks for
these areas passed. No account takeover or remote code execution was demonstrated.

### 6. P2 — Preserve downloaded files' Internet provenance

**Evidence:** WhiteBoard writes downloaded bytes and ZIP archives directly to disk
and renames them into Downloads. The inspected path does not apply Windows
Attachment Services/Mark of the Web or macOS quarantine metadata.

**Impact:** A downloaded document, executable, or archive may receive different
OS warning/protected-view treatment from the same file downloaded in a browser.
This is a code-review hardening gap, not a demonstrated malicious-file exploit.

**Improve:** Use the platform's download/attachment facilities or explicitly apply
the appropriate origin/quarantine metadata to completed files and generated ZIPs.
Keep source URLs out of public logs. Do not automatically launch active content.

**Acceptance:** Compare harmless downloaded Office files, executables, and ZIPs
with browser downloads on clean Windows and macOS machines. Verify expected
origin metadata and warnings. Source: [download implementation](../../src/server.py).

### 7. P2 — Update the affected build dependency and automate advisory checks

**Evidence:** OSV matched the pinned `setuptools==83.0.0` to
[GHSA-xmj3-9gf7-h52w](https://github.com/pypa/setuptools/security/advisories/GHSA-xmj3-9gf7-h52w).
The advisory is **low severity** and describes Windows path escape during legacy
wheel-to-egg installation. It identifies **84.1.0** as the fixed version.

This affects build tooling. The review did not establish that WhiteBoard's current
modern pip build uses the vulnerable legacy installation path; it should not be
described as a demonstrated runtime vulnerability in the installed app.

**Improve:** Test a fixed version on both build platforms, update the pin, and add
automated advisory checks plus a recorded dependency inventory. Consider hashed
requirements for build inputs. Validate compatibility instead of indiscriminately
upgrading every dependency. Source: [build requirements](../../packaging/requirements-build.txt).

### 8. P2 — Remove dormant authentication paths and centralize URL policy

**Evidence:** `blackboard/auth.py` still contains a legacy Playwright session with
`ignore_https_errors=True`; the current app uses `session.WebSession` instead.
The shared `same_site()` helper accepts subdomains and does not enforce HTTPS or
port equality. Other paths already use stricter origin checks.

**Improve:** Extract shared exceptions and URL utilities, then retire the unused
session implementation or enforce certificate validation there. Use exact HTTPS
origin checks for authenticated API calls. Handle legitimate external resources
and SSO transitions through explicit policies, without sending school-specific
headers to arbitrary subdomains.

**Acceptance:** Tests reject HTTP, unexpected ports, userinfo, protocol-relative
and foreign-host API targets, while supported SSO and attachment destinations
still work. This is preventive cleanup; the review did not demonstrate credential
leakage through the current browser's CORS/cookie protections. Sources:
[legacy authentication](../../src/blackboard/auth.py), [current session](../../src/session.py).

### 9. P3 — Make privacy and distribution protections easier to inspect

Cached course content and offline dashboards are ordinary JSON, whereas tokens
are protected by the OS. The logout dialog already explains retained data.
Add a storage panel showing each account's retained data categories, size, age,
and a clear-data action. Consider optional cache encryption for copied backups;
do not promise it protects against malware running as the same logged-in user.

For a future public release, signing and macOS notarization would reduce installer
friction and strengthen publisher verification. The owner's approved unsigned
0.4.0 distribution remains an explicit exception, not an accidental release-rule
violation. Sources: [storage](../../src/persistence.py),
[account controls](../../src/accounts.py), [build guidance](../../packaging/README.md).

## User-experience improvements

### 10. P2 — Explain incomplete courses and offer targeted retries

**Evidence:** The live refresh preserved all baseline IDs but still marked 27
course-content sections incomplete. Contents currently says that some folders
could not be checked and suggests refreshing again. It does not identify which
sections failed or distinguish permissions, transient failures, and unsupported
page formats in that notice.

**Improve:** Show a compact refresh summary: reused, changed, added, removed,
unknown sizes, and incomplete courses. Provide expandable reasons and **Retry
failed courses**. Distinguish “refresh finished” from “all sections verified” in
the state model; `files_indexed` currently does not imply complete coverage.

**Acceptance:** Users can identify stale sections and retry them without another
full refresh. Sources: [content completeness](../../src/blackboard/incremental.py),
[UI state and notice](../../src/present.py).

### 11. P1 — Make folder navigation work from the keyboard

**Evidence:** In Folder mode, the visible Math course name was a `SPAN`, had no
role, and had `tabIndex=-1`. Focusing it and pressing Enter did not open it;
clicking did. The accessibility enhancer covers file activation and several
other click targets, but omits `data-contents-open`.

**Improve:** Render folder names as real buttons/links, with one clear tab stop,
an accessible name, and Enter/Space support. After navigation, move focus to an
appropriate heading or first row; restore the previous row when using Back.
Apply consistent tree/column semantics and selected/expanded state where relevant.

**Acceptance:** Browse course → folder → file → Back using only the keyboard in
Folder, Tree, Columns, and Selected items views. Sources:
[folder markup and accessibility](../../static/app.js).

![Synthetic Contents view](evaluation-contents.png)

### 12. P2 — Allow legitimate HTML coursework downloads

**Evidence:** The actual streaming script rejected a synthetic successful
`text/html` attachment, even with `Content-Disposition: attachment`, with
“Sign in again before downloading this file.” This conflates an HTML coursework
file with an expired-session page.

**Improve:** Validate status, final destination, attachment metadata, and known
login-page markers together. If the distinction is uncertain, check session
identity before asking the user to sign in again. Download HTML as a file with
origin metadata; do not render it in the privileged dashboard.

**Acceptance:** A legitimate `.html` attachment downloads successfully, while a
200-status login response is rejected and triggers the correct session handling.
Sources: [streaming script](../../src/session.py),
[existing metadata distinction](../../src/blackboard/file_sizes.py).

### 13. P2 — Queue downloads while indexing and improve progress feedback

**Evidence:** `_download_files()` currently returns “Wait until refresh finishes,
then download” whenever the crawler is busy, even if the selected file is already
cached and its link is known. Navigation and opening links are available earlier,
so the download restriction interrupts an otherwise usable dashboard.

**Improve:** Queue downloads with a visible position and Cancel action, or schedule
them through a shared bounded session coordinator. Do not simply run competing
hidden-browser navigations in parallel. Show separate labels for browsing-ready,
metadata-checking, and downloading, with real completed/total counts where known.

**Acceptance:** Request a known file during indexing, navigate elsewhere, cancel
or let it finish, and confirm the crawler and download retain the correct account.
Source: [download gate](../../src/server.py).

### 14. P3 — Make narrow-window navigation discoverable

**Evidence:** At 800×600, the primary navigation had 307 px of content inside a
279 px horizontally scrolling region. The final icon was clipped in the inspected
screenshot. The page itself did not overflow, and the navigation can scroll, so
this is a discoverability problem rather than proof that Settings is unreachable.

**Improve:** Collapse the course sidebar automatically at a suitable breakpoint,
provide a clear overflow menu or scrolling affordance, and retain useful labels.
Validate at 125–200% display scaling and with long course names. Continue using
pagination; the flat-list search probe did not justify virtualization yet.

![Synthetic Settings at 800 by 600](evaluation-narrow-settings.png)

### 15. P3 — Validate OAuth callbacks before displaying success

**Evidence:** A synthetic unrelated callback with an invalid state received a
“Google sign-in complete” page, ended the wait, and then caused WhiteBoard to
reject sign-in. No token exchange was attempted: state validation is present,
but happens after the success page and after the callback listener stops.

**Improve:** Validate the callback route, state, and required parameters in the
handler; reject unrelated requests and continue waiting. Display success only
after a valid response is accepted. Add request timeouts and a clear Cancel path.

**Acceptance:** An unrelated local request cannot abort a legitimate sign-in or
show a false success page. Source: [Google sign-in handler](../../src/app/google_calendar.py).

## Implementation order and maintainability

Start with findings **1, 2, and 11**, then **3, 6, 7, 10, 12, and 13**. Their
behavior and acceptance criteria are concrete. Instrument finding 4 before
changing loading defaults; use its measurements to decide whether payload or
parser work in finding 5 materially improves startup.

The new directory layout helps navigation, but several components are still
large: `blackboard/api.py` has 4,560 lines, `static/app.js` 3,295, `host/_windows.py`
1,312, and `server.py` 1,192. Extract components around stable responsibilities
(calendar classification, content parsing, download coordination, native Win32
bindings, and each UI page) as the relevant fixes are made. Avoid a broad rewrite
that makes behavioral changes difficult to review. Retain regression tests at
the public boundary and commit fixes separately.

## Evidence and limits

[Aggregate results](../../benchmarks/app-evaluation-2026-12-05.json) contain only
counts, timing measurements, synthetic probe output, and public dependency data.

Reproduction entry points:

```powershell
build/package-env/Scripts/python.exe tools/test.py
python tools/verify_navigation.py --browser chromium
build/package-env/Scripts/python.exe tools/benchmark_loading.py
# Set WHITEBOARD_DATA_DIR to a disposable directory before this command:
build/package-env/Scripts/python.exe src/run.py --selftest
```

The live spot check used the existing concurrency harness with only the current
40/32/32/32 profile and one repeat; the harness prepared its baseline at API limit
24. It used the existing local credentials without printing or retaining them in
the report. Targeted probes used mocks or the actual extracted JavaScript with
synthetic responses. No malicious content was uploaded to Blackboard.

Native Apple silicon startup, VoiceOver/NVDA, actual high-DPI desktop scaling,
clean-machine installer acceptance, live Google consent/sync, overnight cache
reuse after a real school edit, and malicious-file OS warnings were not tested in
this evaluation. The prior reorganization check built and smoke-tested a Windows
package; this follow-up reran the native source check and live WebView2 crawl.
The scope is the inspected revision and this account/network, not every Blackboard
deployment. Recommendations are not implemented by this report.
