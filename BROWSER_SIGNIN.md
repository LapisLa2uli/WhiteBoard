# Automatic browser sign-in

Updated 5 December 2026.

The optional automatic sign-in setting opens installed Chrome or Edge with a
separate temporary profile. It does not attach to the user's regular browser,
install an extension, or transfer WhiteBoard's cookies. The built-in viewer
continues to share the existing native school session.

## Regular browser profiles

Settings offers explicit **Google Chrome — my regular profile** and **Microsoft Edge — my regular profile** choices. They bypass managed-browser automation and credential retrieval, even when automatic sign-in remains enabled. Each same-school resource is opened through `/webapps/login/?new_loc=...` so Blackboard can authenticate first and resume the original path, query, and fragment. No ordinary-tab monitoring or error interception is claimed; an error after a valid login may still indicate actual permissions or a broken link.

## Credentials and lifetime

- Only a successfully submitted and identity-verified password login may save
  credentials. SSO, existing sessions, and failed password logins do not.
- `browser_credentials.py` binds the encrypted record to the normalized HTTPS
  school origin, authenticated account ID, and username. The record stays in
  the account directory and uses `secure_storage.py` (DPAPI or Keychain).
- Browser credentials are absent from dashboard responses, ordinary settings,
  URLs, logs, and process arguments. Offline and expired app sessions cannot
  use them. Automatic login is not attempted when the secret cannot be read.
- Starting a new login, signing out, or disabling the option stops the managed
  browser and removes the old credentials. Quitting closes the browser but
  retains the OS-protected credentials for the next app launch.
- The browser profile is temporary, with its password manager and sync disabled.
  Normal close removes it. An OS crash or forced termination can leave a
  `whiteboard-browser-*` directory in the user's temporary folder.

## Browser control

`managed_browser.py` locates installed Chrome/Edge on Windows or macOS. An
explicit Chrome/Edge preference is honored. Default-browser automatic sign-in
prefers Edge on Windows and Chrome on macOS, then the other installed browser.

The browser chooses a random loopback-only DevTools port. WhiteBoard obtains
the endpoint from its own freshly created profile and uses the standard-library
client in `browser_devtools.py`. It does not enable wildcard remote origins,
disable TLS validation, or expose an application credential-serving HTTP route.
Local programs running with the user's privileges can access that browser's
debugging endpoint; this is not an isolation boundary against same-user malware.

Each link opens Blackboard's `new_loc` login redirect. A script in an isolated
world checks the live top-level origin, login path, POST method, same-school
form action, and submit-button overrides before filling. It checks again after
input events and will not overwrite credentials the user already typed.
At most one submission is attempted per open. The school identity endpoint
must match the saved account before automatic completion is reported.

MFA, SSO redirects, unusual forms, and rejected credentials are left in the
visible browser for manual completion. The redirect retains the original file
or assignment destination. An unavailable browser falls back to the built-in
viewer with the original destination. No verified saved password means the
regular-browser login redirect is used, with a notice explaining how to enable
automatic entry.

## Validation

Run `python tools/test.py` for credential isolation, encrypted persistence,
logout and disable cleanup, cancellation, mismatched browser identities,
single submission, SSO handling, DOM origin/action checks, and UI regressions.
The DOM checks use dummy credentials and a Node fixture. Ordinary tests never
access the real school or the user's profile.

Live Windows Edge verification used an isolated temporary profile and the
provided test account: one automatic submission opened a real assignment,
the school identity endpoint confirmed authentication, and a PDF opened using
the same browser session with no further submission. Normal close removed the
temporary profile. No assignment was submitted or school content changed.

The Windows browser transport and OS encryption were exercised locally.
macOS paths and packaging are included; a native macOS end-to-end test remains
necessary before a release. These changes do not publish or replace installers.

### Regular-profile redirect verification — 5 December 2026

An isolated Chromium context against the configured school confirmed the signed-out login form retains the requested assignment destination, login resumes that assignment with an authenticated identity, and a second visit skips login. This exercises the same URL flow used by the regular-profile choices without inspecting the user’s own Chrome profile. No school content or submissions were changed.
