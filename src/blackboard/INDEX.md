# src/blackboard index

Blackboard authentication, content retrieval, incremental refresh, data models, and storage.

| Entry | Purpose |
| --- | --- |
| [__init__.py](__init__.py) | Package initialization and public imports. |
| [api.py](api.py) | Retrieves and parses Blackboard courses, deadlines, grades, and course content. |
| [assignment_details.py](assignment_details.py) | Extracts assignment instructions and linked or embedded resources. |
| [auth.py](auth.py) | Blackboard authentication and session persistence helpers. |
| [DESCRIPTION.md](DESCRIPTION.md) | Purpose and documentation scope of this directory. |
| [file_sizes.py](file_sizes.py) | Finds and validates file-size metadata without downloading file bodies. |
| [incremental.py](incremental.py) | Tracks revisions, reusable content, retries, and confirmed removals. |
| [INDEX.md](INDEX.md) | Inventory of this directory and the purpose of each maintained entry. |
| [models.py](models.py) | Structured models for retrieved Blackboard data. |
| [store.py](store.py) | Serializes and restores account snapshots and crawl caches. |
