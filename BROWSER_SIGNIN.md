# Browser opening and Blackboard sign-in

Updated 5 December 2026.

## Browser priority

**Settings → Opening pages** offers **Automatic (Chrome first)** and
**Built-in display**. Automatic is the default for new preferences. Old
Chrome, Edge, regular-profile, and system-default preferences become Automatic.
An explicit Built-in preference is retained.

Automatic tries the regular installed browsers in this order:

| Platform | First | Second | Final fallback |
| --- | --- | --- | --- |
| Windows | Chrome | Edge | Built-in viewer |
| macOS | Chrome | Safari | Built-in viewer |

Unavailable or failed launches fall through to the next choice. Windows checks
registered browser paths and standard installation locations. macOS uses
`/usr/bin/open -a` to locate and launch the application. There is no system-default
browser shortcut that could bypass this priority. Successful process launch
cannot guarantee that a site will load or that the user has permission to view it.

## Blackboard login

Same-school HTTPS links use `/webapps/login/?new_loc=...`, preserving the original
path, query, and fragment. Blackboard checks the browser session before opening
the destination. Signed-out users sign in on the school page; Blackboard then
continues to the requested page. Already signed-in users go straight through.
Unrelated sites are opened directly. A built-in fallback receives the original
resource URL and uses WhiteBoard's shared school session.

WhiteBoard does not monitor error pages in regular browser tabs or automatically
enter credentials there. The separate Chrome/Edge profiles and automation code
have been removed. School passwords are no longer saved for browser use; the
app removes the retired OS-protected browser-password records from its account
directories on startup. If the OS credential store is locked, cleanup retries on the next launch without blocking startup. Signing out of WhiteBoard does not sign out the user's
regular browser.

## Validation

`python tools/test.py` covers Chrome priority, Windows Edge and macOS Safari
fallbacks, failed launches, direct built-in selection, preference migration,
legacy credential cleanup, exact resource destinations, and login redirect
encoding. These tests use isolated settings and synthetic credentials.

`python tools/verify_navigation.py --browser chromium` exercises the real UI
with synthetic data, including the simplified two-choice settings control.
Native macOS launch testing remains a release acceptance check.

A live check on 5 December 2026 in an isolated Chromium context confirmed that
the configured school's signed-out login form retained an assignment destination,
sign-in resumed that assignment, and a second visit skipped login. No school
content or submissions were changed.

Current validation: 103 Python tests and all JavaScript suites passed, plus the synthetic Chromium interaction check. Retired browser-automation tests were removed with that feature; new tests cover the priority chain and credential cleanup.
