# src index

Current Python application source. Start it from the repository root with `python src/run.py`.

| Entry | Purpose |
| --- | --- |
| [app/](app/INDEX.md) | Shared presentation helpers, theme settings, filters, status, and Google Calendar integration. |
| [blackboard/](blackboard/INDEX.md) | Blackboard authentication, content retrieval, incremental refresh, data models, and storage. |
| [host/](host/INDEX.md) | Native desktop windows, browser bridges, document tabs, and platform trust checks. |
| [accounts.py](accounts.py) | Selects account-scoped storage and manages retained account data. |
| [browser_credentials.py](browser_credentials.py) | Removes legacy saved passwords from the retired browser sign-in feature. |
| [crawl.py](crawl.py) | Coordinates staged course, grade, deadline, and content refresh jobs. |
| [data.py](data.py) | Resolves bundled resources and user data paths and installs storage compatibility helpers. |
| [DESCRIPTION.md](DESCRIPTION.md) | Purpose and documentation scope of this directory. |
| [download_safety.py](download_safety.py) | Applies Windows Internet-zone and macOS quarantine metadata to downloads. |
| [INDEX.md](INDEX.md) | Inventory of this directory and the purpose of each maintained entry. |
| [persistence.py](persistence.py) | Writes JSON atomically and recovers saved data from backups. |
| [present.py](present.py) | Transforms saved course data into dashboard and content-view responses. |
| [run.py](run.py) | Launches the native window and provides platform smoke-test entry points. |
| [secure_storage.py](secure_storage.py) | Protects saved secrets using Windows DPAPI or macOS Keychain. |
| [server.py](server.py) | Handles UI bridge requests for accounts, course data, settings, files, and jobs. |
| [session.py](session.py) | Runs authenticated browser requests with batching, cancellation, and throttling control. |
| [shortcuts.py](shortcuts.py) | Creates operating-system launch shortcuts for the application. |
| [storage_controls.py](storage_controls.py) | Inspects account storage and clears only scoped course caches and backups. |
| [version.py](version.py) | Defines the application version and reads packaged build metadata. |
