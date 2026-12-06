# Repository layout

Run commands below from the repository root. The root [README](../../README.md)
introduces the app; [INDEX.md](../../INDEX.md) provides the full directory inventory.

| Directory | Contents |
| --- | --- |
| `src/` | Current Python application, with `app/` presentation helpers, `blackboard/` data integration, and `host/` native platform components. |
| `static/` | Dashboard and document-tab HTML, JavaScript, CSS, and images. |
| `extension/` | Manifest V3 overlay, browser crawler, storage worker and adapters for the shared dashboard. |
| `assets/` | Shared icons, installer artwork, and WebView2 loader. |
| `tests/` | Python and JavaScript regressions. |
| `tools/` | Test runners, benchmarks, interactive checks, and directory-guide maintenance. |
| `packaging/` | Windows and Apple silicon installer definitions and build scripts. |
| `benchmarks/` | Aggregate benchmark results. |
| `docs/` | Architecture, guides, development rules, research, releases, and historical documentation. |
| `archive/original/` | Retired Flet application, retained separately from current builds. |

## Running and testing

```sh
python src/run.py
python tools/test.py
python tools/benchmark_loading.py
python tools/verify_navigation.py --browser chromium
python tools/build_extension.py
python tools/verify_extension.py
```

The interactive UI checker needs developer-installed Playwright and its Chromium
browser. The test runner needs Python 3.12 and Node.js and uses a disposable profile.
For an individual Python test, put `src/` on `PYTHONPATH` before running unittest.
For example, in PowerShell:

```powershell
$env:PYTHONPATH = (Resolve-Path src).Path
python -m unittest discover -s tests -p test_incremental.py -v
```

`src/run.py` adds its containing directory to Python's module search path through
normal script execution. Runtime imports keep their existing names, such as
`data`, `blackboard`, and `host`. Tests and development tools explicitly add `src/`.
This is an application source layout, not an installable Python library.

`data.resource_root()` resolves to the repository root during source execution,
and to the bundled resource directory in installers. Therefore `static/`, `assets/`,
and local `authid.txt` stay at the root. User profiles and account caches retain
their existing locations; this move does not migrate or clear personal data.

Both build specifications use `src/run.py` and include `src/` in their import
search paths. Follow the [packaging README](../../packaging/README.md) for native
build commands and [release rules](release-tips.md) before release commits.

## Maintaining directory guides

Every maintained directory has an `INDEX.md` listing its immediate files and
subdirectories, and a `DESCRIPTION.md` explaining its purpose. These two guides
and READMEs intentionally stay beside the code they describe. Other Markdown
documents belong in the appropriate `docs/` category.

The guide generator uses the Git index, so stage new files and moves first. Add
new directory purposes and file descriptions to `tools/update_directory_docs.py`,
then run:

```sh
python tools/update_directory_docs.py
python tools/update_directory_docs.py --check
```

Stage the generated guides as well. `tools/test.py` checks that they remain current.
Edit the generator's purpose descriptions instead of editing generated guides.

The inventory includes maintained hidden directories and the historical app.
It excludes ignored or untracked credentials, local school data, generated builds,
virtual environments, caches, and Git internals. Icon Composer (`.icon`) and
DMG Canvas (`.dmgcanvas`) bundles are listed as individual assets; adding Markdown
inside their format-specific internals could alter those design files.

## Reorganization validation (5 December 2026)

The relocated application passed 112 Python regressions, all JavaScript suites,
and the synthetic Chromium interaction checks. Local Markdown links and all
66 generated guides were checked. New resource-path regressions cover source
execution, bundled resources, and the frozen executable fallback.

Release preparation succeeded for both targets. A Windows development app built
from the relocated sources and its native packaged self-test exited successfully.
The source self-test also reported success, while emitting Windows native
access-violation diagnostics; the unchanged previous revision reproduced the
same diagnostics and successful result. These diagnostics remain a separate
native-host issue. Native macOS build and runtime checks were not run on this
Windows host; the macOS source, version, and packaging paths were updated.
