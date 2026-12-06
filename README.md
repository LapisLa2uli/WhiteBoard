# WhiteBoard

WhiteBoard is a personal desktop dashboard for your own Blackboard account. It opens in its own window, signs in to Blackboard, and shows courses, assignments, grades, the calendar, and course files.

The current application source is in [`src/`](src/INDEX.md). Run commands below from the repository root. The [directory index](INDEX.md) describes the project, and [docs/](docs/INDEX.md) groups architecture, guides, development notes, research, and release records. The previous Flet app is archived in [`archive/original`](archive/original).

Sign in with your school URL, username, and password. The app is for your own account only. Follow your school's rules for automated access. Course materials stay on Blackboard; do not republish them.
## Download the desktop app

[GitHub releases](https://github.com/SHSIDWhiteBoard/WhiteBoard/releases) provide the Windows x64 installer and separate Intel and Apple silicon Mac disk images. Version 0.5.0 changes are documented in the [changelog](docs/releases/CHANGELOG.md). Check the release notes for signing status and platform validation.

## WhiteBoard projects

The [SHSIDWhiteBoard organization](https://github.com/SHSIDWhiteBoard) maintains both versions:

- [WhiteBoard](https://github.com/SHSIDWhiteBoard/WhiteBoard): this desktop app, with Windows, Intel Mac and Apple silicon installers.
- [WhiteBoard-extension](https://github.com/SHSIDWhiteBoard/WhiteBoard-extension): the standalone Chrome extension, with its own builder, tests and installation guide.

The extension uses your existing Blackboard browser session and keeps submissions
and tests on the original school pages. It is an unpacked development preview,
not a Chrome Web Store release. Clone the extension repository for extension
work; it includes its own interface assets and needs no desktop checkout.
The extension files retained here are the original integration snapshot.

## Run it
### Windows
You need Windows and Python 3.10 or newer. WebView2, which ships with Microsoft Edge, is used for the window and for Blackboard. No extra packages are required.

```
python src/run.py
```

That opens the WhiteBoard window and creates a Desktop shortcut and a Start menu entry named **WhiteBoard**, so Windows Search can find it.

Your courses stay in `%USERPROFILE%\.whiteboard_slim`. The archived app used a different folder and is not read.

### macOS
Choose **Intel** for an Intel Mac or **AppleSilicon** for an M-series Mac, then open the `.dmg`. Follow the release notes for the signing status and any macOS security prompt.
- Drag it along the arrow to the Applications folder to install.
- You can, however, run it directly from the DMG (or anywhere else).
- No dependencies required beyond a functioning macOS system.

Your courses stay in `~/.config/whiteboard`.

Accounts keep separate saved data. Use **Account → Sign out** to clear the session and choose whether to retain an offline dashboard. School passwords are not saved. Previously saved passwords from the retired separate-browser feature are removed on startup. Session credentials remain protected with Windows DPAPI or macOS Keychain.

## Development and release checks

Read the [5 December application evaluation](docs/research/app-evaluation-2026-12-05.md) for tested loading results and prioritized security, reliability, and usability improvements.

Run `python tools/test.py` for isolated regressions (Python 3.12 and Node.js), and `python tools/benchmark_loading.py` to compare loading strategies with synthetic data. Build instructions and signing requirements are in [packaging/README.md](packaging/README.md). Implementation results and remaining platform acceptance checks are in [release implementation record](docs/releases/implementation-0.4.0.md).

Loading uses up to 40 concurrent content API requests, 32 course/grade HTML pages or assignment checks, and 24 file-size checks. These are separate stages, not additive pools. If Blackboard responds with throttling or temporary unavailability (HTTP 429/503), WhiteBoard lowers the shared limit even when a retry succeeds. Read the measured results and reproduction steps in [concurrency benchmark](docs/research/concurrency-benchmark.md).

## Dashboard

Assignments and deadlines are available at the first loading stage, before grades and file indexing finish. Navigation remains active throughout background loading. Contents shows the authenticated account’s cached files immediately, then publishes newly discovered links before file-size checks finish. Size labels update in batches without blocking browsing or search.

**Settings → Opening pages** defaults to **Automatic (Chrome first)**. WhiteBoard opens your regular Chrome browser if available, then tries Edge on Windows or Safari on macOS, and finally its built-in viewer if the external browsers cannot open the page. You can also choose **Built-in display** directly. Previous browser-specific preferences migrate to Automatic; an explicit Built-in preference is retained.

Blackboard links go through the school's login redirect, preserving the requested destination. An existing browser session opens the page directly; otherwise sign in and Blackboard continues to that page. Built-in tabs use WhiteBoard's shared session. WhiteBoard does not inspect your regular browser tabs or enter passwords into them. The separate Chrome/Edge profiles and their automatic credential-entry option have been removed. More details are in [browser sign-in guide](docs/guides/browser-signin.md).

WhiteBoard checks your saved school session before showing the dashboard at startup. An expired session opens sign-in directly, without flashing the saved dashboard. While the dashboard is open, it checks the school session once a minute and when you return to the window. Offline copies are exempt; network failures alone do not sign you out.

Signing out stops the current refresh and clears its progress, partial dashboard, and error messages. A new sign-in starts with fresh status; late responses from the previous session are ignored.

The login page uses your school URL, username, and password; the separate School sign-in option has been removed. After entering your credentials, press Return (Enter) or click **Sign in**. Sign-in displays progress and a Cancel button even when a previous dashboard is saved. Once the first dashboard stage is ready, it opens while the remaining content loads in the background.

Assignment details show readable instructions plus clickable embedded files and resource links from saved course content. Details update as content is refreshed; the Blackboard button remains available when a description is not provided.

Home separates this week's assignments and events into their own lists. Entries whose submission type is still being verified appear under **Checking type** until refresh confirms their type. Course filters apply to all three lists.

Events leave Home at their scheduled start time (midnight for all-day events). The open dashboard updates automatically; event history remains in Calendar and overdue assignments stay visible.

Calendar has independent **View: List / Calendar** and **Timeframe: Week / Month** controls. List shows entries for the selected Monday–Sunday week or calendar month; Calendar shows the corresponding grid. Switching views keeps your timeframe and date. Previous and Next move one week or month, and Today returns to the current period.

Grades are grouped by course. **Sort grades by** orders each course’s graded/pending list by name, course, or deadline in either direction. The default is newest deadline first. Missing deadlines stay last; posted dates are shown separately and are never used as substitute deadlines. Your selection lasts for the current session and works with search, course filters, and pagination.

Use **Open in Blackboard** on a graded or pending entry to open its assignment using your preferred browser setting. If no assignment link is available, **Open course grades** opens that course’s Blackboard grades page. Feedback remains available separately.

## Refreshing course content

Contents opens each indexed file's original URL, including Blackboard attachment downloads and embedded PDFs.

Double-click a file row to open it, or focus its name and press Enter. The Open icon still works with a single click; checkboxes and drag selection do not open files.

Use **Back** in Contents to undo folder navigation or return from a search result to the previous search and filters. **Up** still goes to the parent folder. History lasts for the current sign-in.

Choose **Selected items** beside Tree, Folder, and Columns to review selected files and folders across all courses, including courses hidden by the sidebar filter. Each row shows its course and folder path. Click Name, Course, Type, or Date uploaded to sort; click again to reverse the order. Search narrows this list, and unchecking an item removes it from the selection. Selected folders include their downloadable files. Open a folder to browse it, then use Back to return to your selected list.

Refresh checks a compact list of course content and reuses saved file details when their revisions match. New or changed items are loaded again; grades, deadlines, and submission status still refresh independently. **Settings → Storage and refresh → Full refresh** rechecks file details immediately. Unchanged revisions remain cached across days; they do not expire overnight.

Sign-out defaults to **Keep file index for faster next sign-in**. This retains file names, course-page content, links, sizes, and revision records in an account-scoped `crawl-cache.json` on this computer. It contains no saved grades, cookies, or login credentials, and the app only uses it after verifying the same school and user. It is separate from an offline dashboard and is not displayed while signed out. Clear both sign-out options to remove the saved dashboard and file index, including backups. Unchanged revisions remain reusable after any number of days. Full refresh rechecks all details; missing revision information and failed checks still require retries.

Files missing from two complete course checks are removed locally. Inaccessible or failed listings preserve saved files and show a notice in Contents. This detects content no longer visible to your account; it cannot distinguish deletion from changed permissions. See [incremental refresh implementation and tests](docs/architecture/incremental-refresh.md).

Contents also checks missing file sizes without reading file bodies. The first size check for a large account takes extra time; subsequent refreshes reuse those sizes. Hover over a displayed size for the exact byte count. A dash means Blackboard did not provide a verifiable size.

In Contents, type a search to reveal **Only this folder** and **Course filter**. Choose **Only selected courses** to whitelist results, or **Exclude selected courses** to hide courses from results. Click **Course** or **Date uploaded** in the results header to switch sort direction; × clears the search and keeps your browsing location. Upload dates use the creation timestamp when available.

Use **Settings → Colors → Change** for the gradient picker. Choose a hue, click or drag on the gradient, or enter a six-digit HEX code. The preview and sliders stay synchronized. Arrow keys adjust the gradient; Shift uses larger steps. Changes are saved only when you choose **Use this color**.


## Reliability and privacy controls

Contents includes a refresh coverage summary with reuse/change counts, unknown
sizes, and incomplete courses with reasons. **Retry failed courses** checks only
those content sections; use normal Refresh to update grades and deadlines too.
Successfully verified links are checkpointed before file-size checks, so a partial
refresh or cancellation does not discard them. Failed scopes keep their old files.

Folders support Enter and Space, and Back restores focus. Downloads requested
during indexing wait in a cancellable queue. Saved files and generated ZIPs receive
Windows Internet-zone or macOS quarantine metadata. HTML coursework attachments
are saved as files, while login responses are rejected and the session is checked.

**Settings → Local account storage → Inspect storage** shows each account's saved
data categories, sizes and update dates. Clear cached course data removes the
selected account's snapshot, offline dashboard, index, checkpoints and backups;
it keeps preferences, credentials and files in Downloads. Clearing requires idle
refresh/download/Google work and a confirmation. Course caches remain readable
JSON. Sign out manages session cookies and protected credentials separately.

Settings also shows the latest refresh timings and request categories. Navigation
wraps with labels in narrow windows. Google sign-in can be cancelled and ignores
unrelated callback requests.

See the [evaluation implementation and validation report](docs/research/app-evaluation-followup-2026-12-06.md)
for the 15 findings, tests, live measurements, and platform limitations.
