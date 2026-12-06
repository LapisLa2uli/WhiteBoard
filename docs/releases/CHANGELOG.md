# Changelog

User-visible changes compared with the previous published version.

## [Unreleased]

### New features
- A Chrome extension preview brings WhiteBoard's dashboard, assignments, calendar, grades and searchable course files directly onto Blackboard. It uses your existing browser sign-in and includes an Original Blackboard switch. Native pages handle submissions, tests and downloads. See the Chrome extension guide for installation and current limits.

### Bugfixes
- None yet.

### Other changes
- None yet.

## [0.5.0] - 2026-12-06

Changes since **0.4.0**, for the WhiteBoard desktop app.

### New features
- **Intel Mac support:** a native Intel Mac disk image joins the Windows x64 installer and Apple silicon Mac disk image. Choose the download that matches your computer.
- **Faster repeat refreshes:** unchanged course files and their details are reused across days and app restarts. Refresh checks for added, edited, moved, and removed content; **Full refresh** forces a complete recheck.
- **Keep the file index after sign-out:** optionally retain an account-specific index for faster next sign-in. WhiteBoard verifies the same school account before reuse; clearing the option removes that retained index.
- **Browse while loading:** saved files are searchable during refresh, and newly discovered links appear before optional file-size checks finish. Contents shows reused/changed items, unknown sizes, and incomplete courses with explanations. **Retry failed courses** retries those sections without reloading other courses, grades, or deadlines.
- **Selected items in Contents:** review selections across courses in one list, with course paths, search, pagination, and sorting by name, course, type, or upload date. Uncheck an item to remove it from the selection.
- **Better Contents navigation:** double-click files or press Enter to open them; use **Back** to restore the previous folder, view, search, filters, and page. Search has a clear button, course include/exclude filters, and course/date sorting.
- **Assignment instructions and resources:** assignment details include readable instructions plus links to embedded files, attachments, and other resources. Coursework links have distinct icons and open their submission or discussion page.
- **More useful Grades:** entries are grouped by course and can be sorted by name, course, or assignment deadline in either direction, with newest deadlines first by default. Open graded or pending assignments directly in Blackboard, with a course-grades fallback when no assignment link is available.
- **Queued downloads:** request downloads while indexing is active, see their waiting status, and cancel them. They start when refresh releases the school session.
- **Storage controls:** inspect each account's local data by category, size, and update time in Settings, and clear cached course data with confirmation.
- **Color picker:** choose course and deadline colors using a gradient, hue/saturation/brightness controls, a live preview, or synchronized HEX input.

### Bugfixes
- **Reliable startup and sign-in:** expired sessions open sign-in directly without flashing the old dashboard. Confirmed session expiry returns to sign-in during use, while connection failures alone keep the dashboard available. Enter/Return submits the login form, and progress remains visible when a dashboard was previously saved.
- **Clean account transitions:** sign-out clears stale errors and partial loading state; late responses from the previous session cannot overwrite the new one. Starting refresh or switching accounts reserves the school session before queued downloads can begin.
- **Responsive navigation:** pages remain clickable during indexing and refresh their data when a newer loading stage arrives. Narrow windows retain all labeled navigation buttons instead of clipping Settings.
- **Correct assignment/event classification:** submission links are classified before the first dashboard stage, including school entries mislabeled as events. Unverified entries remain visible under **Checking type**. Home separates assignments from events; events disappear at their start time while history stays in Calendar and overdue assignments remain visible.
- **Working file and coursework links:** saved PDFs, attachments, discussions, and embedded documents open at their exact destinations instead of Blackboard's home page or broken links. Cached coursework links and icons are repaired even when optional attachment checks fail.
- **Accurate file sizes:** Contents discovers sizes omitted by Blackboard, saves them for unchanged files, displays empty files as **0 B**, and shows exact bytes on hover.
- **Resilient partial refreshes:** verified file links are saved before size checks. Cancellation or failure preserves completed work and the previous files for unsuccessful course sections. Unchanged failed attachment checks back off between restarts; Full refresh retries immediately.
- **Respect school server limits:** loading reduces concurrency after throttling, honors long server-requested waits, retries only deferred requests, and remains cancellable while waiting. Final retry cooldowns and randomized fallback delays prevent repeated bursts.
- **Correct HTML downloads:** legitimate HTML coursework attachments can be saved; login redirects and unverified web pages are rejected instead of becoming downloaded files.
- **Keyboard access:** Enter/Space opens Contents folders, and Back restores focus across folder expansion, view changes, and selected-folder navigation.
- **Safer Google sign-in:** unrelated browser requests no longer interrupt authorization or falsely report success. Google sign-in can be cancelled from Settings.
- **Windows native stability:** corrected window API bindings that produced access-violation diagnostics during startup and document-tab checks. Packaged checks now reject unexpected native faults.

### Other changes
- **Browser opening is simpler:** Automatic tries Chrome, then Edge on Windows or Safari on macOS, then the built-in viewer. External Blackboard links check the regular browser's school session and continue to the requested page after sign-in. You can still choose Built-in display directly. Previous browser-specific preferences migrate to Automatic.
- **Login changes:** the separate **School sign-in (SSO / MFA)** button has been removed. The desktop login form uses school URL, username, and password. Schools that require an interactive SSO/MFA flow may not be compatible with this login path. Separate browser profiles and automatic password entry were retired; previously saved passwords from that experiment are removed on startup.
- **Calendar controls:** List/Calendar and Week/Month are independent choices. Both views show the same selected period, with matching Previous, Next, and Today navigation.
- **Refresh diagnostics:** Settings shows time to usable deadlines and links, plus request counts, failures, and retries by category. Repeated successful responses are reused during a refresh within a bounded cache.
- **Security and resource limits:** authenticated requests require the exact HTTPS school address; native actions validate field types and lengths; large responses and action bursts have memory and worker limits. Downloads and ZIP files retain Internet-origin metadata for operating-system security checks.
- **Updated build dependencies:** packaging checks dependency advisories and retains an inventory. User passwords, session cookies, and refresh tokens are not included in installers; the public Google desktop OAuth configuration is bundled.
- **Three native builds:** Windows x64, Intel Mac, and Apple silicon installers are built from the same source revision and supplied with SHA-256 checksums and build metadata.
- **Source organization:** application code lives in `src/`, documentation in `docs/`, and maintained directories have navigation guides. Start from source with `python src/run.py`.
- This release contains the desktop app. Browser-extension prototypes and feasibility research are not packaged as part of the app.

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
