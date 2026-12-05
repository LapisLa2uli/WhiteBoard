# WhiteBoard

WhiteBoard is a personal desktop dashboard for your own Blackboard account. It opens in its own window, signs in to Blackboard, and shows courses, assignments, grades, the calendar, and course files.

The current app is the repository root. The previous Flet app is archived in [`archive/original`](archive/original).

Sign in with your school URL, username, and password. The app is for your own account only. Follow your school's rules for automated access. Course materials stay on Blackboard; do not republish them.
## Run it
### Windows
You need Windows and Python 3.10 or newer. WebView2, which ships with Microsoft Edge, is used for the window and for Blackboard. No extra packages are required.

```
python run.py
```

That opens the WhiteBoard window and creates a Desktop shortcut and a Start menu entry named **WhiteBoard**, so Windows Search can find it.

Your courses stay in `%USERPROFILE%\.whiteboard_slim`. The archived app used a different folder and is not read.

### macOS
Open the `.dmg` and Control-click → “Open” to run WhiteBoard. 
- Drag it along the arrow to the Applications folder to install. 
- You can, however, run it directly from the DMG (or anywhere else). 
- No dependencies required beyond a functioning macOS system.

Your courses stay in `~/.config/whiteboard`. 

Accounts keep separate saved data. Use **Account → Sign out** to clear the session and choose whether to retain an offline dashboard. When automatic browser sign-in is enabled, successfully verified passwords are protected with Windows DPAPI or macOS Keychain. Signing out deletes those credentials, including when you keep an offline dashboard or file index.

## Development and release checks

Run `python tools/test.py` for isolated regressions (Python 3.12 and Node.js), and `python tools/benchmark_loading.py` to compare loading strategies with synthetic data. Build instructions and signing requirements are in [packaging/README.md](packaging/README.md). Implementation results and remaining platform acceptance checks are in [IMPLEMENTATION_0.4.0.md](IMPLEMENTATION_0.4.0.md).

## Dashboard

Assignments and deadlines are available at the first loading stage, before grades and file indexing finish. Navigation remains active throughout background loading. Contents shows the authenticated account’s cached files immediately, then publishes newly discovered links before file-size checks finish. Size labels update in batches without blocking browsing or search.

**Settings → Opening pages → Automatically sign in to Blackboard in Chrome or Edge** uses a separate WhiteBoard-controlled browser profile. After one successful password sign-in to WhiteBoard, opening a Blackboard link fills and submits the matching school's login form automatically. Subsequent links reuse that browser session. Existing users must sign in with their password once after updating. The setting is enabled by default; select Chrome, Edge, or Default browser as the page opener to use it. With Default browser selected, automatic sign-in uses Edge on Windows or Chrome on macOS, falling back to the other browser if installed. Your normal browser profile is unchanged. If the managed browser cannot start, the page opens in WhiteBoard.

Credentials are used only on the matching school's HTTPS login page, with at most one submission per opened link. MFA, external identity providers, changed forms, and failed logins remain available for manual completion. Turning automatic sign-in off deletes the protected credentials and closes the managed browser. Turning it back on requires another password sign-in. Signing out or quitting WhiteBoard also closes that browser and removes its temporary profile, so save work there first. Credentials remain protected between app launches until you sign out or disable the feature.

**Google Chrome — my regular profile** and **Microsoft Edge — my regular profile** always open your own browser through the school login redirect, without using the saved password. Choose these under **Settings → Opening pages** to keep your everyday browser session. Blackboard checks sign-in before opening the destination, avoiding signed-out permission errors where its login flow supports this redirect. WhiteBoard cannot inspect errors inside an ordinary browser tab without an extension.

When automatic sign-in is disabled or verified credentials are unavailable, external links use Blackboard's login redirect in your regular browser: an existing browser session opens the page directly; otherwise sign in and Blackboard continues to the destination. Built-in tabs use WhiteBoard's shared session. The automatic flow has been tested with real assignment and PDF links on the configured school's Learn installation; other schools' SSO configurations may require manual steps. Implementation and validation details are in [BROWSER_SIGNIN.md](BROWSER_SIGNIN.md).

WhiteBoard returns to sign-in when Blackboard confirms that your session has expired. While the dashboard is open, it checks the school session once a minute and when you return to the window. Offline copies are exempt; network failures alone do not sign you out.

Signing out stops the current refresh and clears its progress, partial dashboard, and error messages. A new sign-in starts with fresh status; late responses from the previous session are ignored.

After entering your credentials, press Return (Enter) or click **Sign in**. Sign-in displays progress and a Cancel button even when a previous dashboard is saved. Once the first dashboard stage is ready, it opens while the remaining content loads in the background.

Assignment details show readable instructions plus clickable embedded files and resource links from saved course content. Details update as content is refreshed; the Blackboard button remains available when a description is not provided.

Home separates this week's assignments and events into their own lists. Entries whose submission type is still being verified appear under **Checking type** until refresh confirms their type. Course filters apply to all three lists.

Events leave Home at their scheduled start time (midnight for all-day events). The open dashboard updates automatically; event history remains in Calendar and overdue assignments stay visible.

Grades are grouped by course. **Sort grades by** orders each course’s graded/pending list by name, course, or deadline in either direction. The default is newest deadline first. Missing deadlines stay last; posted dates are shown separately and are never used as substitute deadlines. Your selection lasts for the current session and works with search, course filters, and pagination.

## Refreshing course content

Contents opens each indexed file's original URL, including Blackboard attachment downloads and embedded PDFs.

Double-click a file row to open it, or focus its name and press Enter. The Open icon still works with a single click; checkboxes and drag selection do not open files.

Use **Back** in Contents to undo folder navigation or return from a search result to the previous search and filters. **Up** still goes to the parent folder. History lasts for the current sign-in.

Refresh checks a compact list of course content and reuses saved file details when their revisions match. New or changed items are loaded again; grades, deadlines, and submission status still refresh independently. **Settings → Storage and refresh → Full refresh** rechecks file details immediately. Unchanged revisions remain cached across days; they do not expire overnight.

Sign-out defaults to **Keep file index for faster next sign-in**. This retains file names, course-page content, links, sizes, and revision records in an account-scoped `crawl-cache.json` on this computer. It contains no saved grades, cookies, or login credentials, and the app only uses it after verifying the same school and user. It is separate from an offline dashboard and is not displayed while signed out. Clear both sign-out options to remove the saved dashboard and file index, including backups. Unchanged revisions remain reusable after any number of days. Full refresh rechecks all details; missing revision information and failed checks still require retries.

Files missing from two complete course checks are removed locally. Inaccessible or failed listings preserve saved files and show a notice in Contents. This detects content no longer visible to your account; it cannot distinguish deletion from changed permissions. See [incremental refresh implementation and tests](INCREMENTAL_REFRESH.md).

Contents also checks missing file sizes without reading file bodies. The first size check for a large account takes extra time; subsequent refreshes reuse those sizes. Hover over a displayed size for the exact byte count. A dash means Blackboard did not provide a verifiable size.

In Contents, type a search to reveal **Only this folder** and **Course filter**. Choose **Only selected courses** to whitelist results, or **Exclude selected courses** to hide courses from results. Click **Course** or **Date uploaded** in the results header to switch sort direction; × clears the search and keeps your browsing location. Upload dates use the creation timestamp when available.

Use **Settings → Colors → Change** for the gradient picker. Choose a hue, click or drag on the gradient, or enter a six-digit HEX code. The preview and sliders stay synchronized. Arrow keys adjust the gradient; Shift uses larger steps. Changes are saved only when you choose **Use this color**.
