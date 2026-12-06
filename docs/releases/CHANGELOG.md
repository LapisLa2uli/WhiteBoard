# Changelog

Summarized major changes for each WhiteBoard release, compared with the version before it.
Write for someone using the app, not for developers. Every version needs the three
headings below. Packaging and GitHub Releases copy this text.

## [Unreleased]

### Added features
- A Chrome extension preview brings WhiteBoard's dashboard, assignments, calendar, grades and searchable course files directly onto Blackboard. It uses your existing browser sign-in and includes an Original Blackboard switch. Native pages handle submissions, tests and downloads. See the Chrome extension guide for installation and current limits.
- Contents shows reuse/change counts, unknown sizes and incomplete courses with reasons. Retry failed courses checks those sections without reloading other courses, grades or deadlines.
- Inspect local storage for each account in Settings, including category sizes and update dates, and clear cached course data with confirmation.
- Queue a download while files are being indexed, with visible waiting status and Cancel. Downloads start when refresh releases the school browser.
- Open graded and pending assignments in Blackboard directly from Grades. Entries without an available assignment link offer **Open course grades**.
- Contents has a dedicated **Selected items** view with course paths, search, pagination, and sorting by name, course, type, or upload date in either direction. Review selections across courses and uncheck items to remove them.
- Links now open in Chrome first, then Edge on Windows or Safari on macOS, then WhiteBoard’s built-in viewer. Browser-specific and separate-profile options have been removed; you can still choose Built-in display directly.
- Assignment details show instructions and links to embedded files, attachments, and other resources.
- Browse and search saved course files while refresh runs. Newly discovered links appear before file sizes finish loading.
- External Blackboard links check the browser’s school session automatically. Already signed in? The page opens directly. Otherwise, Blackboard continues to the requested page after sign-in, replacing the reminder popup and snooze.
- Double-click a file in Contents to open it in tree, folder, column, or search views. The Open icon and keyboard Enter remain available.
- Contents has a Back button that restores the previous folder, view, or search results, including filters and pagination.
- Grades are grouped by course, with newest deadlines first by default. Reverse deadline order or choose alphabetical order within each course.
- Sign-out can keep a local file index for faster next sign-in. After verifying the same school account, WhiteBoard checks for changes and reuses unchanged file details. Clear this option to remove the retained index.
- Grades can be sorted by name, course, or assignment deadline in either direction. Cards distinguish deadlines from posted dates; missing deadlines stay at the end.
- Course colors and deadline color codes now have a gradient picker with a live preview, hue/saturation/brightness sliders, and synchronized HEX input.
- Contents search has an inline clear button, course include/exclude filters, and sorting by course or upload date. **Only this folder** appears while a search is active.
- Refresh reuses unchanged course files and checks for added, edited, moved, and removed content. Settings now includes **Full refresh**; unchanged revisions remain reusable across days.

### Bugfixes
- Starting refresh or switching accounts reserves the school session before a queued download can begin.
- Back also restores keyboard focus after expanding folders in Tree view or revealing selected folders.
- Server retry pauses also apply after a final short retry; fallback retries use small randomized delays to avoid repeated bursts.
- Verified file links are saved before size checks, so cancelling metadata loading does not discard the completed crawl work.
- Narrow windows show every navigation button with its label, wrapping onto rows instead of clipping Settings.
- Unrelated browser requests no longer interrupt Google sign-in or show a false success message. Sign-in can be cancelled from Settings.
- HTML coursework attachments download correctly; login redirects and unverified web pages are checked before saving.
- Browse Contents folders with Enter or Space; Back returns focus to the folder you left.
- Loading now honors long server-requested pauses, retries only deferred requests, and lets you cancel while waiting.
- Successfully verified course files survive partial refresh failures and are reused next time, while failed course sections keep their previous saved copies.
- Fixed Windows native window bindings that produced access-violation diagnostics during startup and document-tab checks. Release checks now reject unexpected native faults.
- Loading now reduces parallel requests when Blackboard asks it to slow down, including when the first request fails but a retry succeeds.
- Starting the app with an expired session opens sign-in directly, without briefly showing the saved dashboard.
- Unchanged course files remain cached across days instead of being reloaded after 24 hours. Full refresh still forces a complete check.
- Navigation stays clickable while loading. Assignments and deadlines are prepared for the first dashboard stage, and course/Contents views retry when their data changes during loading.
- Contents opens saved PDF, attachment, and coursework links at their exact destination instead of converting file URLs into Blackboard's home page.
- Unchanged files with failed attachment checks wait 30 minutes before retrying, avoiding repeated reloads on back-to-back startups. Full refresh retries immediately.
- Pressing Return or Enter in the login form now submits your credentials, just like clicking **Sign in**.
- Sign-in shows its progress bar even when a saved dashboard exists, including after session expiry and during school sign-in.
- Signing out clears previous refresh errors and partial dashboard state, so an old session-expired message does not return after signing in again.
- Dashboard events disappear at their planned start time without a refresh. Past events remain in Calendar, and overdue assignments remain visible.
- Confirmed school session expiry automatically returns to sign-in, including while refreshing or checking an open dashboard. Connection failures keep the dashboard available.
- Home shows upcoming events separately from assignments, with unverified entries in their own **Checking type** list.
- Saved coursework links receive the corrected icons and URLs even when Blackboard refuses optional attachment checks during an upgrade.
- Calendar submission links are classified before the dashboard first appears, while file downloads and sizes load later. Unverified entries show **Checking type** and stay visible when events are hidden.
- Coursework in Contents is labeled **Assignment link** with a distinct icon and opens its submission/discussion page. Attached resources remain downloadable separately.
- Embedded course media and documents are grouped under their source page with usable file names. Content pages and discussions open their proper Blackboard pages instead of broken file links.
- Contents shows file sizes even when Blackboard omits them from its file list. Sizes are saved for unchanged files, empty files show **0 B**, and hovering over a size shows its exact byte count.
- Calendar items with a submission page are treated as assignments, even when Blackboard labels them as events or their titles mention tests or reviews. Saved entries are corrected from their known submission links and indexed course content.

### Other changes
- Native actions validate input types and lengths before handling sign-in, page opening, refresh and account controls.
- Settings shows time to deadlines and links, plus request counts, failures and retries by category. Repeated successful responses are reused within a refresh, with a bounded response cache.
- Updated build tools with published security fixes; installer builds now check dependency advisories and retain an inventory.
- Downloaded files and ZIPs now retain Internet-origin metadata for Windows and macOS security checks.
- Large server responses and bursts of app actions now have memory and worker limits, protecting responsiveness under unusually heavy workloads.
- Removed an unused login engine and tightened authenticated requests to the exact HTTPS school address.
- Reorganized the source download with dedicated source and documentation folders, plus a guide to every maintained directory.
- Tuned parallel loading using repeated live-school trials, favoring faster page and assignment loading while keeping automatic slowdown under server pressure.
- Calendar now has separate **List / Calendar** and **Week / Month** choices. Both views follow the same week or month, with matching Previous, Next, and Today navigation.
- Removed the separate School sign-in (SSO / MFA) option from the login page.

## [0.4.0] - 2026-10-05

### Added features
- Windows x64 setup and an Apple silicon Mac disk image.
- Your dashboard opens in stages: deadlines first, then grades, while course files finish loading. Saved data opens quickly, and you can cancel an active refresh.
- Collapse the course sidebar, favorite courses, and browse assignments grouped into current, overdue, archived, and completed work.
- Mark individual or overdue assignments **done in WhiteBoard**, with Undo. These are local reminders; submit coursework on Blackboard.
- Open all events on a busy calendar day using the **more** button. Calendar list, week, and month views keep your place when you open an assignment.
- Search files and folders by name or extension, browse them in tree/folder/column views, and download selected files or folders.
- Use school sign-in for SSO/MFA, choose how external pages open, and adjust fonts, colors, page sizes, and decorative motion in grouped Settings.
- Keyboard navigation, named controls, visible focus, dialog Escape handling, and reduced-motion support.

### Bugfixes
- Fixed Windows startup crashes and unreliable document tabs.
- Fixed Mac crashes after closing document tabs and restored saved school sessions securely on restart.
- Sign out clears the school session and separates saved data/settings by account. You can explicitly keep an offline dashboard.
- Saved session credentials use operating-system protection. Interrupted saves and incomplete refreshes preserve usable data.
- Cancel stops a refresh. Searching no longer changes the total assignment badge, and local completion stays consistent across screens.
- Partial or empty refreshes cannot silently delete managed Google Calendar events.
- Downloads stream to disk, can be cancelled, and avoid overwriting existing filenames.
- Calendar overflow is clickable, and older dates include the year and local UTC offset.
- Updated a build dependency to fix reported security vulnerabilities.

### Other changes
- Settings shows the app version and source revision. Both installers are built from the same commit and accompanied by SHA-256 checksums.
- Dashboard presentation uses cached data and loads file details on demand. In one live-account comparison, the dashboard appeared in about 4.3 seconds while full indexing completed in about 45 seconds; results depend on your school and connection.
- Grades label totals as unweighted points estimates and distinguish missing posted dates. Blackboard may calculate final grades differently.
- Windows uses Microsoft Edge WebView2; macOS uses its built-in web view. Intel Macs are outside this release's scope.
- Google sign-in uses the app's bundled desktop client configuration. User passwords and refresh tokens are never bundled in the installers.


## [0.3.0] - 2026-09-11

### Added features
- On Assignments (All), submitted work is in its own foldable group under the to-do list.
- Calendar can switch between a day-by-day list, a week grid, and a month grid, similar to Google Calendar.
- Calendar now includes Blackboard events such as meetings and office hours, not only assignments.
- Completed assignments on the calendar are shown in gray.

### Bugfixes
- Long assignment or course names no longer cover the Mark as submitted / Undo buttons.
- Each posted grade is listed once on Grades instead of appearing twice.

### Other changes
- None in this release.

## [0.2.0] - 2026-09-11

### Added features
- If neither Microsoft Edge nor Google Chrome is installed, WhiteBoard now explains what is needed instead of only reporting that its browser could not start.

### Bugfixes
- Release checks now prevent a second browser from being included accidentally and making future downloads much larger.

### Other changes
- Windows and Mac downloads are substantially smaller because WhiteBoard now uses Microsoft Edge or Google Chrome already installed on your computer.
- Microsoft Edge or Google Chrome is now required before you sign in. The browser is no longer included inside WhiteBoard.

## [0.1.3] - 2026-09-11

### Added features
- The Windows and Mac apps now include everything needed to open and sign in. You do not need to install Chrome or Edge first.

### Bugfixes
- The Mac apps no longer quit the moment you open them. Older Mac downloads had the same kind of startup failure as Windows 0.1.2.
- A GitHub release is not published unless Windows, Intel Mac, and Apple Silicon Mac installers are all present.
- The Mac installers for this version are included. An earlier 0.1.3 upload only had the Windows installer.

### Other changes
- The download is larger because the app now carries its own browser.
- Release notes are grouped into Added features, Bugfixes, and Other changes.

## [0.1.2] - 2026-09-11

**Known not to work.** The Windows app closed as soon as you opened it. Use 0.1.3 or later.

### Added features
- None in this release.

### Bugfixes
- Attempted to fix the Windows app closing on startup. The fix was incomplete.

### Other changes
- Mac installers were not included in this release.

## [0.1.1] - 2026-09-10

**Known not to work.** The app closes as soon as you open it. Use 0.1.3 or later.

### Added features
- Separate Mac downloads for Intel computers and Apple Silicon (M1, M2, M3, M4).

### Bugfixes
- None in this release.

### Other changes
- None in this release.

## [0.1.0] - 2026-09-10

**Known not to work.** The app closes as soon as you open it. The Mac file also would not run on Intel computers. Use 0.1.3 or later.

### Added features
- First downloadable app: Windows setup and a Mac disk image.
- Sign in to your own Blackboard account and view courses, assignments, grades, calendar, and files.

### Bugfixes
- None in this release.

### Other changes
- None in this release.
