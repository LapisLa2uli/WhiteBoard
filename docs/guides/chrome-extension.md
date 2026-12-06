# WhiteBoard for Blackboard — Chrome extension preview

> The extension is now maintained in [SHSIDWhiteBoard/WhiteBoard-extension](https://github.com/SHSIDWhiteBoard/WhiteBoard-extension). Use its [current installation and development guide](https://github.com/SHSIDWhiteBoard/WhiteBoard-extension/blob/main/docs/chrome-extension.md). This document records the original desktop-repository integration.

The extension puts WhiteBoard's dashboard directly over Blackboard's browsing
pages. You sign in on Blackboard as usual, in your existing Chrome profile.
There is no separate WhiteBoard login, desktop helper, or password store.

## Install locally

1. Build with `python tools/build_extension.py` from this repository, or extract
   the supplied `WhiteBoard-extension.zip` into a permanent folder.
2. Open `chrome://extensions` in Chrome and turn on **Developer mode**.
3. Click **Load unpacked** and select **`dist/WhiteBoard-extension`** (or the
   extracted folder containing `manifest.json`). Do not select the source
   `extension/` directory; the build adds the shared interface to it.
4. Visit <https://shs.blackboardchina.cn>, sign in normally, and open the school
   home page. WhiteBoard appears automatically. Refresh an already-open school
   tab after installing the extension.

Pin **WhiteBoard for Blackboard** in Chrome's extensions menu for a toolbar
shortcut. The toolbar button opens the dashboard from other pages.

This is an unpacked development preview, not a Chrome Web Store release. Keep
the extracted folder where it is after loading it. The extension uses browser
JavaScript and does not require Windows or Apple silicon desktop installers.
Chrome on macOS has not yet been tested; Safari extensions need a separate port.

## What works

- Dashboard with separate assignment and event lists; native assignment links.
- Assignment instructions and embedded resources when supplied by course content.
- Calendar list/grid views with week/month controls.
- Grades grouped and sorted by course, name or deadline, with Blackboard links.
- Searchable course contents, folders, selected items, Back navigation, sorting,
  course filters, double-click to open, and verified file sizes.
- Course colors, deadline colors, custom course filters and display preferences.
- Local incremental caching, refresh/cancel, full refresh and retry failed courses.
  Existing links remain browsable while refreshed courses and sizes arrive.
- One active crawl per account across tabs, with per-course saved checkpoints.

The **Original Blackboard** button at the top restores the original page. This
choice lasts for that tab during the browser session. Click **Open WhiteBoard**
to return. The Settings sign-out control returns to Original Blackboard; use
Blackboard's own sign-out button to end your school session.

## Native workflows and preview limits

WhiteBoard automatically covers home/portal and supported course-content browsing
routes. Login, submissions, tests, discussions, native grades pages and file
downloads remain on Blackboard's original interface. Opening a resource creates
a native tab with the exact destination, including its query parameters and
fragment. It uses that browser profile's existing school session.

Submitting work, taking tests and changing school records always happens in the
native interface. **Mark done** and **Ignore** only change WhiteBoard's local
view. Submission status can be inferred from matching graded/submitted entries;
ungraded attempts are not independently probed in this preview. Ambiguous calendar
entries say **Checking type** until course content identifies them. Course totals
and announcements are not ported yet. Google Calendar sync and folder/batch ZIP
downloads are also not included. Select one file to open it, then save it with
Chrome. The desktop application remains available for these additional features.

## Refresh and privacy

School requests run inside an isolated content script, using the current school
tab's session. Credentials and cookies are never copied to extension storage.
The extension asks for `storage` and access only to the configured school origin;
it does not request browser history or cookie-reading permission and has no
analytics or external backend.

Courses, deadlines, grades, file names, descriptions, URLs, sizes and preferences
are saved in extension-owned IndexedDB, keyed by school origin and verified user
ID. This data is local browser-profile storage, **not an encrypted vault**.
Signing out hides it but retains it for the next verified login. Use **Settings →
Clear cached course data** to remove this account's course data while retaining
preferences. Removing the extension removes its browser storage for all accounts.
Use a personal browser profile rather than sharing one with classmates.

Refresh rechecks course and folder inventories and reuses records with unchanged
revisions. It does not download file bodies. Missing sizes use HEAD or a one-byte
range request; known sizes are reused. Unknown sizes are retried after a day.
Files disappear locally only after two complete inventories omit them. A failed,
inaccessible or truncated section retains the previous saved copy and displays
an incomplete-course notice. Files without usable revisions or with unverified
attachment metadata still need additional requests. This is inventory comparison,
not a server-provided change feed.

The first full index can take several minutes. Keep a Blackboard tab open while
it runs. Closing or navigating away stops that tab's requests; completed course
checkpoints remain on disk for the next visit. Six courses load concurrently and
up to eight file-size checks run at once. Server retry pauses are honored and
can be cancelled. A service-worker restart retains saved data and active-tab
ownership; it does not require a permanently running background worker.

## Develop and test

```powershell
python tools/build_extension.py
node tests/extension_runtime.cjs
python tools/verify_extension.py
```

After rebuilding, click **Reload** on the extension card in `chrome://extensions`
and reload Blackboard. Inspect the extension iframe through page DevTools; inspect
the background worker through the extension card's **service worker** link.

The browser verifier requires Python Playwright and its Chromium binary. If they
are not installed, run `python -m pip install playwright` and
`python -m playwright install chromium`. It uses a disposable profile and a
synthetic school server; it does not use your normal browser or school account.

An explicit live, read-only test is available:

```powershell
python tools/verify_extension_live.py --live --credentials credentials.txt
```

Its two-line credentials file is ignored by Git. The test signs in only to a
temporary browser profile, prohibits non-read requests after login, and prints
aggregate counts rather than coursework or credentials. Do not commit that file
or session data. Build outputs use an explicit file allowlist and contain no
credentials, cookies, caches, Python runtime or desktop OAuth configuration.

To build for another installation, use
`python tools/build_extension.py --origin https://your-school.example --output dist/School-extension`.
The manifest is restricted to that exact HTTPS origin. Blackboard variants may
need additional parsing and route support; changing the origin alone is not a
compatibility guarantee.

## Validation recorded on December 6, 2026

The live school test loaded **42 courses, 157 assignments, 140 graded entries and
3,205 content entries**. Sixteen courses reported incomplete sections; nine file
sizes remained unknown. These counts reflect one account, not a completeness
guarantee. Read access failures are surfaced, not interpreted as deletions.

The actual unpacked extension also passed a synthetic Chromium test covering
HttpOnly session sharing, strict parent-page CSP, navigation/search, sizes,
incremental reuse, edited content, failed-scope retention, two-check removal,
exact native links, Original Blackboard, multi-tab ownership, retry pauses,
cancel/resume, worker and browser restart, account change, and signed-out fallback.
Node regressions cover sender validation, unsafe link rejection and refresh
lifecycle. Live testing did not submit coursework or run a test attempt.
