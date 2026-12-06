# tools index

Development utilities for tests, browser checks, loading measurements, and directory documentation.

| Entry | Purpose |
| --- | --- |
| [benchmark_concurrency.py](benchmark_concurrency.py) | Bounded live-school trials of parallel loading limits. |
| [benchmark_loading.py](benchmark_loading.py) | Synthetic comparison of loading and presentation strategies. |
| [build_extension.py](build_extension.py) | Builds an allowlisted unpacked Chrome extension and ZIP from the extension source and shared frontend. |
| [check_dependencies.py](check_dependencies.py) | Audits pinned and installed build packages against OSV and records an inventory. |
| [DESCRIPTION.md](DESCRIPTION.md) | Purpose and documentation scope of this directory. |
| [INDEX.md](INDEX.md) | Inventory of this directory and the purpose of each maintained entry. |
| [probe_extension.py](probe_extension.py) | Runs a disposable synthetic Chromium extension experiment for session requests and frontend reuse. |
| [test.py](test.py) | Runs isolated Python regressions, JavaScript checks, and directory-guide validation. |
| [update_directory_docs.py](update_directory_docs.py) | Regenerates or checks directory guides using the maintained Git file inventory. |
| [verify_extension.py](verify_extension.py) | Runs the actual MV3 extension in disposable Chromium against synthetic school responses. |
| [verify_extension_live.py](verify_extension_live.py) | Opt-in read-only school smoke test in a temporary browser profile; prints aggregate results only. |
| [verify_navigation.py](verify_navigation.py) | Synthetic Playwright interaction checks against the actual dashboard UI. |
