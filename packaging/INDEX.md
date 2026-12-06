# packaging index

Current Windows, Intel Mac and Apple silicon build scripts, installer definitions, and build validation.

| Entry | Purpose |
| --- | --- |
| [build_macos.sh](build_macos.sh) | Builds the macOS app and disk image with native validation. |
| [build_windows.ps1](build_windows.ps1) | Builds the Windows app, runs native checks, and optionally produces an installer. |
| [check_environment.py](check_environment.py) | Checks interpreter and pinned build dependency versions. |
| [DESCRIPTION.md](DESCRIPTION.md) | Purpose and documentation scope of this directory. |
| [entitlements.plist](entitlements.plist) | macOS signing entitlements. |
| [INDEX.md](INDEX.md) | Inventory of this directory and the purpose of each maintained entry. |
| [prepare.py](prepare.py) | Validates release inputs and writes source revision metadata. |
| [README.md](README.md) | Introduction and usage instructions for this part of the project. |
| [requirements-build.txt](requirements-build.txt) | Pinned dependencies needed to build installers. |
| [whiteboard-macos.spec](whiteboard-macos.spec) | Native Intel and Apple silicon PyInstaller application bundle definition. |
| [whiteboard.iss](whiteboard.iss) | Inno Setup Windows installation and uninstallation definition. |
| [whiteboard.spec](whiteboard.spec) | PyInstaller application bundle definition. |
