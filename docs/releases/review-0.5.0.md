# WhiteBoard 0.5.0 release record

Published on 6 December 2026: [WhiteBoard 0.5.0](https://github.com/LapisLa2uli/WhiteBoard/releases/tag/v0.5.0).
This is the desktop app release, with changes documented relative to 0.4.0 under
New features, Bugfixes and Other changes in [the changelog](CHANGELOG.md).
Browser-extension work is not included in the packaged application.

## Exact build

- Annotated tag: `v0.5.0`.
- Built source: `1e13d270ff8bd2bcf5883cb42635a3122aef022c`.
- [Successful three-platform run](https://github.com/LapisLa2uli/WhiteBoard/actions/runs/47621603347).
- Python 3.12.10 with pinned dependencies in isolated virtual environments.
- Windows Server 2022 x64, macOS 15 Intel and macOS 15 Apple silicon runners.

| Installer | Bytes | SHA-256 |
| --- | ---: | --- |
| `WhiteBoard-0.5.0-Setup.exe` | 9797906 | `0f69deb7527881d44813bc7353b8c553fea826a232dae03f2dba8db4a2fef04d` |
| `WhiteBoard-0.5.0-Intel.dmg` | 12979399 | `5247dcab5b07be8e955818a4ef348c893b49589fdf29c6c58cd78af5f3accbc5` |
| `WhiteBoard-0.5.0-AppleSilicon.dmg` | 12323726 | `df3261aba876a69da6ddbc9540ce37663f06a848b83ae6cd0a58cff7598bfacf` |

All three installers, three per-platform checksum files, a combined checksum
file, three build metadata files and three dependency audit inventories are
attached to the release. GitHub's recorded SHA-256 digests were independently
compared with all 13 locally verified assets after upload.

## Validation

- 135 Python regressions, all JavaScript regressions and directory-guide checks passed.
- Synthetic browser checks covered login, navigation during loading, calendar,
  grades, assignment resources, file opening, selection, keyboard focus, narrow
  layouts, storage confirmation and incomplete-course reporting.
- Windows packaged startup passed. Installer acceptance installed 0.4.0,
  upgraded to 0.5.0, reinstalled 0.5.0, checked installed version/source metadata,
  launched each installed app, and uninstalled it. A disposable profile marker
  survived upgrade, reinstall and uninstall.
- Both Mac builds passed native packaged startup, document-tab and session-cookie
  checks, Keychain tests, signature/architecture checks, DMG verification,
  mounting, application copy/replacement and launch from the copied app.
- Dependency audits reported no known advisories for the audited Python package
  inventory. This does not audit the interpreter, operating system or WebView2.
- An initial Intel runner audit found a vulnerable preinstalled `certifi` package.
  CI was corrected to use the documented clean build environment for every
  platform; all final audits and builds passed from the same revision.

## Signing approval and limits

After all three installers and notes were ready in a draft release, the owner
explicitly approved: "Publish 0.5.0 with the disclosed signing limitations."
Windows is unsigned. Both Mac apps have ad-hoc signatures and are not notarized.
The public release notes disclose that SmartScreen or Gatekeeper may warn or
block launch and that the downloads have no verified publisher identity.

These checks do not establish compatibility with every older OS, Mac upgrades
from 0.4.0, every school SSO/MFA or Google Calendar configuration, or all real
assistive-technology/high-DPI environments. The separate School sign-in button
was removed; schools requiring an interactive SSO/MFA login may not work with
the desktop username/password login path. The changelog calls out this change.
