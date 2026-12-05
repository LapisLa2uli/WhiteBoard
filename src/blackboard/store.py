from __future__ import annotations

import json
import threading
from pathlib import Path

from blackboard.api import fetch_snapshot, index_course_files, normalize_calendar_assignments
from blackboard.auth import BlackboardSession
from blackboard.models import Snapshot
from persistence import read_json, write_json, remove_json, validate_snapshot

DATA_DIR = Path.home() / ".blackboard_dashboard"
SNAPSHOT_PATH = DATA_DIR / "snapshot.json"
SETTINGS_PATH = DATA_DIR / "settings.json"


class Store:
    def __init__(self) -> None:
        self.snapshot = Snapshot()
        self.signed_in = False

    def refresh(
        self,
        session: BlackboardSession,
        *,
        quick: bool = False,
        on_progress: object | None = None,
        course_ids: set[str] | None = None,
        include_files: bool = False,
    ) -> Snapshot:
        previous = session.on_progress
        if on_progress is not None:
            session.on_progress = on_progress  # type: ignore[assignment]
        try:
            snapshot = fetch_snapshot(
                session,
                quick=quick,
                course_ids=course_ids,
                include_files=include_files,
                previous=self.snapshot,
            )
        finally:
            session.on_progress = previous
        self.snapshot = snapshot
        self.signed_in = True
        self.save_cache()
        return self.snapshot

    def index_files(self, session: BlackboardSession) -> Snapshot:
        target = self.snapshot
        index_course_files(session, target)
        if target is self.snapshot:
            self.save_cache()
        return self.snapshot

    def load_cache(self) -> bool:
        if not SNAPSHOT_PATH.exists():
            return False
        try:
            data, recovery = read_json(SNAPSHOT_PATH, validate=validate_snapshot)
            if data is None:
                return False
            self.snapshot = Snapshot.from_dict(data)
            normalize_calendar_assignments(self.snapshot)
            self.signed_in = True
            return True
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            return False

    def save_cache(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        validate_snapshot(self.snapshot.to_dict())
        write_json(SNAPSHOT_PATH, self.snapshot.to_dict())
        remove_json(SNAPSHOT_PATH.with_name("dashboard.json"))
        remove_json(SNAPSHOT_PATH.with_name('content-checkpoint.json'))

    def save_content_checkpoint(self, previous=None) -> None:
        """Persist verified courses without replacing grades or failed scopes."""
        from copy import deepcopy
        from accounts import school_origin
        origin = school_origin(load_settings().get('base_url') or '')
        cache = self.snapshot.content_cache
        if not self.snapshot.user_id or cache.get('origin') != origin or cache.get('user_id') != self.snapshot.user_id:
            return
        prior = previous if previous and previous.user_id == self.snapshot.user_id and previous.content_cache.get('origin') == origin else Snapshot()
        verified = {cid for cid, value in cache.get('courses', {}).items() if value.get('complete') is True}
        if not verified:
            return
        merged = deepcopy(prior.content_cache or cache)
        merged['courses'] = deepcopy(prior.content_cache.get('courses', {}))
        for cid in verified:
            merged['courses'][cid] = deepcopy(cache['courses'][cid])
        merged.pop('stats', None)
        nodes = [n for n in prior.content_nodes if n.course_id not in verified]
        nodes += [n for n in self.snapshot.content_nodes if n.course_id in verified]
        courses = {c.id: c for c in prior.courses}
        courses.update({c.id: c for c in self.snapshot.courses})
        checkpoint = Snapshot(user_id=self.snapshot.user_id, courses=list(courses.values()),
                              content_nodes=nodes, content_cache=merged)
        write_json(SNAPSHOT_PATH.with_name('content-checkpoint.json'), checkpoint.to_dict())

    def apply_content_checkpoint(self, origin, user_id) -> bool:
        from accounts import school_origin
        path = SNAPSHOT_PATH.with_name('content-checkpoint.json')
        if not path.exists() or (SNAPSHOT_PATH.exists() and path.stat().st_mtime_ns <= SNAPSHOT_PATH.stat().st_mtime_ns):
            return False
        payload, _ = read_json(path, {}, validate=validate_snapshot)
        try:
            saved = Snapshot.from_dict(payload)
            if not user_id or saved.user_id != user_id or saved.content_cache.get('user_id') != user_id or saved.content_cache.get('origin') != school_origin(origin):
                return False
            if self.snapshot.user_id and self.snapshot.user_id != user_id:
                return False
            self.snapshot.user_id = user_id
            self.snapshot.content_nodes = saved.content_nodes
            self.snapshot.content_cache = saved.content_cache
            if not self.snapshot.courses:
                self.snapshot.courses = saved.courses
            return True
        except (ValueError, TypeError, AttributeError):
            return False

    def save_crawl_cache(self) -> None:
        """Retain file indexing only; no grades, session cookies or credentials."""
        from accounts import school_origin
        cache = self.snapshot.content_cache
        origin = school_origin(load_settings().get('base_url') or '')
        if not self.snapshot.user_id or not cache or cache.get('user_id') != self.snapshot.user_id or cache.get('origin') != origin:
            return
        payload = Snapshot(user_id=self.snapshot.user_id, courses=self.snapshot.courses,
                           content_nodes=self.snapshot.content_nodes, content_cache=cache).to_dict()
        write_json(SNAPSHOT_PATH.with_name('crawl-cache.json'),
                   {'version': 1, 'origin': origin, 'user_id': self.snapshot.user_id, 'snapshot': payload})

    def load_crawl_cache(self, origin: str, user_id: str) -> bool:
        """Called only after school authentication selects the account profile."""
        from accounts import school_origin
        record, _ = read_json(SNAPSHOT_PATH.with_name('crawl-cache.json'), {})
        try:
            if (record.get('version') != 1 or not user_id or record.get('user_id') != user_id
                    or record.get('origin') != school_origin(origin)):
                return False
            payload = record['snapshot']
            validate_snapshot(payload)
            snapshot = Snapshot.from_dict(payload)
            if (snapshot.user_id != user_id or snapshot.content_cache.get('user_id') != user_id
                    or snapshot.content_cache.get('origin') != school_origin(origin)):
                return False
            self.snapshot = snapshot
            return True
        except (KeyError, TypeError, ValueError, AttributeError):
            return False

    def save_dashboard(self) -> None:
        """Keep a first-run checkpoint without replacing the last complete cache."""
        if SNAPSHOT_PATH.exists() or self.snapshot.errors:
            return
        payload = self.snapshot.to_dict()
        payload["errors"]["indexing"] = "Dashboard saved. Refresh to finish verifying assignments and indexing files."
        validate_snapshot(payload)
        write_json(SNAPSHOT_PATH.with_name("dashboard.json"), payload)

    def clear_disk_cache(self) -> None:
        remove_json(SNAPSHOT_PATH)
        remove_json(SNAPSHOT_PATH.with_name("dashboard.json"))
        remove_json(SNAPSHOT_PATH.with_name("crawl-cache.json"))
        remove_json(SNAPSHOT_PATH.with_name('content-checkpoint.json'))

    def clear_cache(self) -> None:
        self.clear_disk_cache()
        self.snapshot = Snapshot()
        self.signed_in = False


_UI_FONTS = {
    "system",
    "segoe",
    "calibri",
    "candara",
    "constantia",
    "cambria",
    "georgia",
    "verdana",
    "trebuchet",
    "arial",
}


def _ui_font(value: object) -> str:
    font = str(value or "system")
    return font if font in _UI_FONTS else "system"


def _page_opener(value: object) -> str:
    # Old browser-specific preferences migrate to the automatic priority order.
    return 'builtin' if value == 'builtin' else 'auto'


def load_settings() -> dict:
    defaults = {
        "base_url": "https://shs.blackboardchina.cn",
        "username": "",
        "inactivity": "all",
        "sidebar_collapsed": False,
        "motion_effects": False,
        "favorite_courses": [],
        "custom_filters": [],
        "active_custom_filter": "",
        "hide_overdue": "off",
        "assignment_history": "off",
        "assignment_history_date": "",
        "ignored_assignments": [],
        "marked_submitted_assignments": [],
        "hide_filtered_assignments": False,
        "load_filter_courses_only": False,
        "load_course_ids": [],
        "contents_view_mode": "tree",
        "shortcut_prompt_done": False,
        "hide_calendar_events": False,
        "list_page_size": 10,
        "deadline_colors": {},
        "course_colors": {},
        "google_sync_enabled": False,
        "ui_font": "system",
        "page_opener": "auto",
    }
    if not SETTINGS_PATH.exists():
        return dict(defaults)
    try:
        data, _ = read_json(SETTINGS_PATH, {})
        if not isinstance(data, dict):
            return dict(defaults)
        merged = dict(defaults)
        merged.update(data)
        if not isinstance(merged.get("custom_filters"), list):
            merged["custom_filters"] = []
        if not isinstance(merged.get("ignored_assignments"), list):
            merged["ignored_assignments"] = []
        if not isinstance(merged.get("marked_submitted_assignments"), list):
            merged["marked_submitted_assignments"] = []
        if not isinstance(merged.get("load_course_ids"), list):
            merged["load_course_ids"] = []
        history = str(merged.get("assignment_history") or "off")
        merged["assignment_history"] = (
            history if history in {"off", "1w", "1m", "3m", "6m", "1y", "date"} else "off"
        )
        history_date = str(merged.get("assignment_history_date") or "").strip()
        merged["assignment_history_date"] = history_date if len(history_date) == 10 else ""
        merged["hide_filtered_assignments"] = bool(merged.get("hide_filtered_assignments"))
        merged["load_filter_courses_only"] = bool(merged.get("load_filter_courses_only"))
        merged["shortcut_prompt_done"] = bool(merged.get("shortcut_prompt_done"))
        merged["hide_calendar_events"] = bool(merged.get("hide_calendar_events"))
        try:
            page_size = int(merged.get("list_page_size") or 10)
        except (TypeError, ValueError):
            page_size = 10
        merged["list_page_size"] = page_size if page_size in (10, 20, 50) else 10
        merged["deadline_colors"] = _clean_color_map(
            merged.get("deadline_colors"),
            allowed=("overdue", "today", "soon", "week", "later"),
        )
        merged["course_colors"] = _clean_color_map(merged.get("course_colors"))
        merged["google_sync_enabled"] = bool(merged.get("google_sync_enabled"))
        merged["ui_font"] = _ui_font(merged.get("ui_font"))
        merged["page_opener"] = _page_opener(merged.get("page_opener"))
        merged.pop("browser_auto_signin", None)
        mode = str(merged.get("contents_view_mode") or "tree")
        merged["contents_view_mode"] = mode if mode in {"tree", "folder", "columns"} else "tree"
        merged["username"] = str(merged.get("username") or "")
        merged.pop("browser_notice_until", None)
        merged.pop("password", None)
        return merged
    except (OSError, json.JSONDecodeError):
        return dict(defaults)


_settings_lock = threading.RLock()


def update_settings(mutator) -> dict:
    """Load, edit, and save settings as one step so two saves cannot drop each other."""
    with _settings_lock:
        settings = load_settings()
        mutator(settings)
        save_settings(settings)
        return settings


def save_settings(settings: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "base_url": settings.get("base_url", "https://shs.blackboardchina.cn"),
        "username": str(settings.get("username") or ""),
        "inactivity": settings.get("inactivity", "all"),
        "sidebar_collapsed": bool(settings.get("sidebar_collapsed")),
        "motion_effects": bool(settings.get("motion_effects")),
        "favorite_courses": [str(x) for x in (settings.get("favorite_courses") or [])][:200],
        "custom_filters": settings.get("custom_filters") or [],
        "active_custom_filter": settings.get("active_custom_filter") or "",
        "hide_overdue": settings.get("hide_overdue") or "off",
        "assignment_history": (
            settings.get("assignment_history")
            if settings.get("assignment_history") in {"off", "1w", "1m", "3m", "6m", "1y", "date"}
            else "off"
        ),
        "assignment_history_date": str(settings.get("assignment_history_date") or "")[:10],
        "ignored_assignments": settings.get("ignored_assignments") or [],
        "marked_submitted_assignments": settings.get("marked_submitted_assignments") or [],
        "hide_filtered_assignments": bool(settings.get("hide_filtered_assignments")),
        "load_filter_courses_only": bool(settings.get("load_filter_courses_only")),
        "load_course_ids": [
            str(item) for item in (settings.get("load_course_ids") or []) if item
        ],
        "contents_view_mode": (
            settings.get("contents_view_mode")
            if settings.get("contents_view_mode") in {"tree", "folder", "columns"}
            else "tree"
        ),
        "shortcut_prompt_done": bool(settings.get("shortcut_prompt_done")),
        "hide_calendar_events": bool(settings.get("hide_calendar_events")),
        "list_page_size": (
            int(settings.get("list_page_size"))
            if str(settings.get("list_page_size")) in {"10", "20", "50"}
            else 10
        ),
        "deadline_colors": _clean_color_map(
            settings.get("deadline_colors"),
            allowed=("overdue", "today", "soon", "week", "later"),
        ),
        "course_colors": _clean_color_map(settings.get("course_colors")),
        "google_sync_enabled": bool(settings.get("google_sync_enabled")),
        "ui_font": _ui_font(settings.get("ui_font")),
        "page_opener": _page_opener(settings.get("page_opener")),
    }
    write_json(SETTINGS_PATH, payload)


def _clean_hex(value: object) -> str:
    text = str(value or "").strip().lower()
    if len(text) == 6 and all(char in "0123456789abcdef" for char in text):
        text = f"#{text}"
    if (
        len(text) == 7
        and text.startswith("#")
        and all(char in "0123456789abcdef" for char in text[1:])
    ):
        return text
    return ""


def _clean_color_map(raw: object, *, allowed: tuple[str, ...] | None = None) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, str] = {}
    for key, value in raw.items():
        name = str(key or "").strip()
        if not name or (allowed is not None and name not in allowed):
            continue
        color = _clean_hex(value)
        if color:
            cleaned[name] = color
        if len(cleaned) >= 200:
            break
    return cleaned
