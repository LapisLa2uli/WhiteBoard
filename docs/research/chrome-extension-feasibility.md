# Blackboard extension feasibility — 6 December 2026

Implementation update: a loadable MV3 preview is now in `extension/`. See the
[extension guide](../guides/chrome-extension.md) for installation, current scope
and live validation. The assessment below records the earlier feasibility work.

Assessed application revision: `28a2e61`. This is an architectural and product
assessment, with a disposable synthetic extension experiment. No extension was
installed into the user's browser and no production application code was changed.

## Recommendation

An extension is a strong primary delivery option for classmates who already use
Blackboard in desktop Chrome. It removes the recurring decision to open a second
application and can use the browser's existing Blackboard session. The current
codebase is a useful starting point, especially its frontend, test cases and
school-specific parsing knowledge. This is an adaptation with a substantial
backend port, not repackaging the Python app as a Chrome extension.

Build an enhanced Blackboard experience first: automatically available search on
supported pages and a WhiteBoard home/course browsing view. Preserve original
Blackboard for submissions, quizzes, discussions, external learning tools and
unrecognized pages. Offer an obvious **Original Blackboard** switch. Avoid a
complete site replacement in the first release.

## Product fit and adoption

The existing habit is the distribution mechanism: opening Blackboard, a bookmark
or a teacher's link exposes the enhancement in place. A toolbar-popup-only
extension would still require students to remember a separate destination and
would forfeit much of this advantage.

The switching cost becomes smaller, not zero. Students still have to install the
extension, accept access to school pages, trust its handling of grades and course
data, and learn the changed layout. A wholesale redesign can disrupt the same
muscle memory the extension is intended to preserve. Keep familiar course names,
navigation landmarks and actual resource URLs; show immediate value through
search before requiring a new workflow.

Desktop Chrome on Windows, Apple silicon and Intel Macs can share the extension
code. Edge is a separate compatibility/distribution check with substantial reuse.
Safari is a separate Web Extension packaging and validation effort. Ordinary
mobile Chrome is not the target. Managed school browsers may prohibit installation;
school/network access to the chosen distribution channel must also be verified.

An extension also adds dependency on Blackboard page structure, browser updates
and extension distribution/review. The first pilot should measure time and success
finding real coursework, repeat use on later school days, and how often users
switch back to the original interface. Favor observed task performance over
positive launch feedback. Obtain consent for any collected pilot metrics; the
extension does not need browsing-history collection or a hosted student database.

## What can be reused

| Current component | Assessment | Required adaptation |
| --- | --- | --- |
| `static/app.js` (3,360 lines), `app.css` (420), HTML and images | Strong frontend reuse | Replace the native message bridge, login flow, desktop preferences and navigation/opening behavior. |
| Contents search, sorting, selection, keyboard navigation, calendar, grades UI, colors | Strong behavioral and code reuse | Keep the normalized state contract and regression fixtures. |
| JavaScript request/metadata/stream scripts embedded in `src/session.py` | Useful direct reuse after extraction | Replace Python polling of `window` variables with module promises/messages; preserve origin limits, cancellation, byte budgets and backoff. |
| `src/blackboard/api.py` (4,560 lines) | Valuable algorithms and compatibility knowledge; substantial rewrite | Port endpoint discovery, pagination, HTML parsing, classification, submission state and URL resolution to JS/TS. |
| `incremental.py` (447), models, file sizes and assignment details | Port algorithms and data schemas | Preserve revision reuse, account boundaries, failed-scope retention and two-complete-check removal confirmation. |
| `present.py` (510), app filters/status/palette | Port transformation logic | The existing UI expects computed labels, deadline/grade states and normalized links, not raw API objects. |
| `crawl.py`, `store.py`, `accounts.py`, persistence | Architectural replacement | Persist resumable jobs and account-scoped records in extension-owned IndexedDB; small preferences in extension storage. |
| `server.py` (1,264) | Reuse API contracts, not the server implementation | UI currently uses 23 `/api/...` action names. An adapter can preserve most contracts while handlers move to JS/TS. |
| Native Windows/macOS hosts, launcher, shortcuts, Python packaging | Not needed for a standalone extension | Browser rendering, tab navigation and normal downloads replace these. |
| Google Calendar integration | Separate migration | Extension-specific OAuth identity/callback configuration; do not reuse the desktop loopback listener or treat a packaged client secret as confidential. |
| Existing Python/JS tests | Strong specification reuse | Keep frontend regressions; translate Python cases and compare normalized fixture outputs across runtimes. |

The current UI uses global `document` queries, page hash routing and styles for
`body`, buttons and inputs. Injecting it wholesale into Blackboard's DOM would
cause selector, style and navigation collisions. An extension-owned iframe is
the least disruptive reuse path: its document and hash stay separate from the
school page. A small content script mounts it and provides a native-page return
control. A scoped Shadow DOM UI is another option, but requires more frontend
refactoring and is not a security boundary.

Python cannot run directly as an ordinary extension backend. A native messaging
helper would retain the desktop installation cost. A hosted Python backend adds
hosting, credential/session transfer and privacy costs. A bundled Python/WASM
runtime would still need new network, filesystem and lifecycle adapters and adds
startup/package weight. A browser-native JS/TS data layer is the recommended path.

## Proposed architecture

1. An allowlisted content script runs on the school's HTTPS origin. It verifies
   identity through the existing school endpoint, performs same-origin read-only
   requests using the browser session, and leaves login/SSO/MFA to Blackboard.
2. A packaged extension UI renders in a separate frame on supported landing and
   browsing pages. Existing assignment/file links retain their exact destinations.
   On native workflow pages, the extension supplies a small search entry point
   rather than hiding Blackboard's controls.
3. The extension service worker coordinates validated messages, persistence and
   jobs. Treat it as restartable: checkpoint inventory pages, completed scopes,
   retry deadlines and progress instead of relying on long-lived Python threads
   or worker globals. Perform DOM parsing in an appropriate document context or
   with a bundled parser, since a service worker has no DOM.
4. Keep a single request budget per school/account across all open tabs. Elect a
   usable signed-in tab for same-origin requests; cancel/reassign resumable work
   when it navigates or closes. Opening five tabs must not create five crawlers.
5. Store course indexes in extension-owned IndexedDB, keyed by HTTPS school origin
   and verified account ID. Use transactional updates and schema migrations.
   Do not put grades, course bodies or session credentials in browser sync storage
   or Blackboard-origin localStorage. Block cached results on identity change or
   expiry; coordinate invalidation across tabs and provide clear-data controls.

Content-script network requests are subject to their browser context's web-origin
rules. Same-origin Blackboard requests are the intended route; host permission
alone is not a reason to assume cross-origin requests from a content script will
work. Do not assume service-worker fetch has identical cookie/SSO behavior.
External attachment/learning-tool origins can open natively; expanding authenticated
crawling to those origins needs a deliberate permission and compatibility design.

Start with permission for the exact school origin and extension storage. Add
optional permissions only for implemented features; the basic search experience
does not require cookie inspection, password handling or general browsing history.
Validate message sender/tab/frame identity, allowlist operations and destinations,
and bound payloads. Do not expose a generic fetch/evaluate bridge to the school
page or render raw course HTML as privileged extension markup. Restrict
web-accessible resources to necessary UI files and matching school origins.

## Evidence from the feasibility experiment

Reproduce with `python tools/probe_extension.py` after installing Playwright and
its Chromium browser. The harness uses a temporary unpacked Manifest V3 extension,
a fresh browser profile and a routed synthetic HTTPS school. It closes that profile
and removes temporary files. It does not read real credentials or access Blackboard.

Observed results:

- The existing `_FETCH_JS` ran as an isolated content script. A same-origin API
  request carried a synthetic HttpOnly session cookie and the expected XSRF header.
  The script could not read the HttpOnly cookie through `document.cookie`.
- The normal page's JavaScript could not read the isolated script's `window` result.
- Content-script messaging reached the extension service worker, which stored an
  aggregate result with `chrome.storage.local`.
- A Shadow DOM button and the native page's original controls coexisted.
- The current WhiteBoard frontend rendered inside an extension-owned iframe;
  Contents navigation and a `Practice.pdf` search worked using the existing
  synthetic UI API fixture. The parent had a restrictive test CSP, including
  `frame-src 'self'`. This is a browser observation for that fixture, not a
  guarantee about every Blackboard CSP, frame hierarchy or navigation mode.

[Aggregate probe result](../../benchmarks/extension-feasibility-2026-12-06.json).
The UI API fixture and authenticated request probe are separate checks. This is
not an end-to-end extension crawler, live-school integration or security audit.

## Loading and search expectations

Browser-session reuse removes the desktop launch and second login path. Cached
search can appear immediately after a lightweight identity check, with freshness
clearly shown while refresh continues. Extension installation does not remove the
initial inventory scan, network latency, permissions or unsupported endpoints.

The recent desktop native-browser trials took 4.1–4.3 seconds to deadlines and
12.6–12.7 seconds overall; they reused 1,276 source records but still made 313
requests. Twenty-seven course sections were incomplete. Those issues originate
largely at the data-source/compatibility layer, so moving the UI will not resolve
them by itself. Port the current safeguards and remeasure inside real browser tabs
before selecting concurrency. Do not multiply the desktop 40/32/24 limits per tab.

Current Contents search covers indexed file/folder names and metadata; it does
not search every PDF/Word file's full text. Searching descriptions is a manageable
next layer. Full-document search requires downloads, parsers/OCR, larger local
storage and additional time/bandwidth. Define that as a separate feature rather
than assuming the extension conversion supplies it.

Use browser-native individual downloads first. Folder ZIP generation and large
batch downloads require a browser-compatible streaming/archive strategy; they
are not a direct port of Python's streaming ZIP writer or native file metadata.

## Delivery sequence and decision gates

**Gate 1 — live-school compatibility.** Test the exact school in disposable Chrome
and Edge profiles: logged-in and expired sessions, SSO return, course/content
requests, real CSP and nested frames, deep links, browser Back/Forward, page reload,
multiple tabs, worker termination and account switching. Verify that native login,
submission and quiz flows remain usable without interception. Stop automatic
replacement on unsupported routes and expose the original site immediately if the
enhancement fails to initialize.

**Gate 2 — search-first extension.** Port identity, courses, content indexing,
incremental persistence and the Contents UI. Make search automatically available
inside Blackboard with exact result links and an original-interface toggle. Use
native Blackboard for other features while this is piloted. No helper installation
or hosted backend should be necessary.

**Gate 3 — broader interface.** After real repeated use and compatibility testing,
port the dashboard, deadlines, assignment details, grades and calendar. Leave
Google synchronization, folder ZIPs, notifications and full-text document search
for separately validated modules. Maintain one frontend/state contract for desktop
and extension while the Python data layer remains the comparison reference.

The search-first slice is materially smaller than full parity. A reliable complete
migration is a multi-week project for an experienced developer, not a manifest-only
change. A firm schedule should follow Gate 1; browser/Blackboard compatibility and
the volume of Python fallback parsing are the main uncertainties.

## Limits and platform references

The disposable browser experiment passed, but no live-school extension or Chrome
Web Store submission was tested. Fetching the official Chrome documentation from
this host timed out during this assessment, so current review/distribution details
must be checked before publishing. Relevant primary references:

- [Content scripts and isolated worlds](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts)
- [Cross-origin network requests](https://developer.chrome.com/docs/extensions/develop/concepts/network-requests)
- [Service-worker lifecycle](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle)
- [Permissions](https://developer.chrome.com/docs/extensions/develop/concepts/declare-permissions)
- [Extension storage](https://developer.chrome.com/docs/extensions/reference/api/storage)
- [Web Store limited-use policy](https://developer.chrome.com/docs/webstore/program-policies/limited-use)
