"""Sign in and refresh WhiteBoard's Blackboard snapshot."""

from __future__ import annotations

import threading
import uuid
import time

from blackboard.api import fetch_snapshot
from blackboard.auth import AuthExpiredError, SessionError
from blackboard.store import Store, load_settings, save_settings

from session import WebSession

_lock = threading.RLock()
_done = threading.Event()
_done.set()
_session = None
progress = {
    "busy": False,
    "kind": "",
    "message": "",
    "percent": 0.0,
    "error": "",
    "auth_required": False,
    "google": "",
    "detail": "",
    "log": [],
    "counts": {"courses": 0, "folders": 0, "files": 0},
}
_seen_courses: set[str] = set()
_cancel = threading.Event()


def _set(message: str, percent: float | None = None, *, error: str = "") -> None:
    progress["message"] = message
    if percent is not None:
        progress["percent"] = max(0.0, min(1.0, float(percent)))
    if error:
        progress["error"] = error


def _push_log(line: str) -> None:
    text = (line or "").strip()
    if not text:
        return
    log = list(progress.get("log") or [])
    if log and log[-1] == text:
        return
    log.append(text)
    progress["log"] = log[-8:]


def _on_progress(message: str, percent: float | None = None) -> None:
    if _cancel.is_set():
        raise SessionError("Cancelled.")
    _set(message, percent)
    _push_log(message)


def _on_detail(course: str, title: str, kind: str, folders: int = 0, files: int = 0) -> None:
    label = "Folder" if kind == "folder" else "File"
    line = f"{label} · {course} · {title}" if course else f"{label} · {title}"
    progress["detail"] = line
    _push_log(line)
    counts = progress.setdefault("counts", {"courses": 0, "folders": 0, "files": 0})
    if course and course not in _seen_courses:
        _seen_courses.add(course)
        counts["courses"] = int(counts.get("courses") or 0) + 1
    counts["folders"] = int(counts.get("folders") or 0) + int(folders or 0)
    counts["files"] = int(counts.get("files") or 0) + int(files or 0)


def _title(text: str) -> None:
    try:
        import host

        host.set_title(text)
    except Exception:
        return


def _save_session() -> None:
    """Keep the signed-in Blackboard session for the next launch.

    Only macOS needs this: its web host saves cookies itself, so the backend
    has to put them somewhere. Failures are ignored, costing one sign-in.
    """
    try:
        import host

        saver = getattr(host, "save_cookies", None)
        if callable(saver):
            saver()
    except Exception:
        return


def start_login(username: str, password: str, base_url: str, interactive=False) -> dict:
    with _lock:
        if progress["busy"]:
            return dict(progress)
        _title("WhiteBoard — Signing in…")
        settings = load_settings()
        from accounts import school_origin
        settings["base_url"] = school_origin(base_url or settings.get("base_url") or "")
        settings["username"] = username.strip()
        from browser_credentials import forget
        forget()
        _launch("interactive" if interactive else "login", username.strip(), password, settings["base_url"])
        return dict(progress)


def start_refresh(*, full=False, retry_failed=False) -> dict:
    with _lock:
        if progress["busy"]:
            return dict(progress)
        settings = load_settings()
        _launch("refresh", str(settings.get("username") or ""), "", str(settings.get("base_url") or ""), full=full, retry_failed=retry_failed)
        return dict(progress)


def _launch(kind: str, username: str, password: str, base_url: str, *, full=False, retry_failed=False) -> None:
    with _lock:
        if progress["busy"]:
            return
        progress["busy"] = True
        progress["id"] = uuid.uuid4().hex
        progress["started_at"] = time.monotonic()
        progress["cancelled"] = False
        _done.clear()
        _cancel.clear()
    _seen_courses.clear()
    progress.update(
        busy=True,
        kind=kind,
        message="Starting…",
        percent=0.02,
        error="",
        auth_required=False,
        detail="",
        log=["Starting…"],
        counts={"courses": 0, "folders": 0, "files": 0},
        stage="authentication", revision=0, timings={},
    )

    def work() -> None:
        global _session
        nonlocal password
        secret = password
        password = ''
        keep_partial = False
        try:
            _set("Preparing Blackboard…", 0.04)
            session = WebSession(base_url or "https://shs.blackboardchina.cn", on_progress=_on_progress)
            session.note_loaded = _on_detail
            session.cancel_event = _cancel
            _session = session
            if kind in {"login", "interactive"}:
                if kind == "interactive":
                    session.interactive_login(username)
                else:
                    session.login(username, secret)
                from accounts import activate
                activate(base_url, session.user, username)
                _check_cancelled()
                secret = ''
            else:
                session.prepare()
                session.require_authenticated()
                session._verify_user(username)
                session.logged_in = True
            _set("Loading your dashboard…", 0.08)
            from present import publish_stage
            def staged(snapshot, stage):
                _check_cancelled()
                if stage in {'file_links', 'content_checkpoint'}:
                    checkpoint = Store()
                    checkpoint.snapshot = snapshot
                    with _lock:
                        _check_cancelled()
                        checkpoint.save_content_checkpoint(previous.snapshot)
                if stage == "dashboard":
                    checkpoint = Store()
                    checkpoint.snapshot = snapshot
                    with _lock:
                        _check_cancelled()
                        checkpoint.save_dashboard()
                publish_stage(snapshot)
                progress["stage"] = stage
                progress["revision"] += 1
                progress["timings"][stage] = round(time.monotonic() - progress["started_at"], 3)
            previous = Store()
            if not previous.load_cache():
                previous.load_crawl_cache(session.base_url, str(session.user.get('id') or session.user.get('uuid') or ''))
            previous.apply_content_checkpoint(session.base_url, str(session.user.get('id') or session.user.get('uuid') or ''))
            if retry_failed:
                from copy import deepcopy
                from blackboard.incremental import crawl as retry_content
                snapshot = deepcopy(previous.snapshot)
                if snapshot.user_id != str(session.user.get('id') or session.user.get('uuid') or ''):
                    raise SessionError('Refresh this account before retrying course content.')
                session.retry_course_ids = {cid for cid, info in snapshot.content_cache.get('courses', {}).items() if info.get('complete') is False}
                if not session.retry_course_ids:
                    raise SessionError('There are no failed course sections to retry.')
                retry_content(session, snapshot, snapshot.courses, previous=previous.snapshot, on_stage=staged)
                snapshot.files_indexed = True
            else:
                snapshot = fetch_snapshot(
                    session, quick=False, include_files=True,
                    course_ids=_load_course_ids(), on_stage=staged,
                    previous=previous.snapshot, full=full,
                )
            _check_cancelled()
            session.require_authenticated()
            progress["metrics"] = dict(session.metrics)
            if snapshot.errors:
                keep_partial = True
                checkpoint = Store()
                checkpoint.snapshot = snapshot
                checkpoint.save_content_checkpoint(previous.snapshot)
                publish_stage(snapshot)
                raise SessionError("Refresh is partial. The previous saved copy was preserved; retry to load missing data.")
            store = Store()
            store.snapshot = snapshot
            store.signed_in = True
            with _lock:
                _check_cancelled()
                store.save_cache()
            publish_stage(None)
            progress["stage"] = "complete"
            progress["timings"]["complete"] = round(time.monotonic() - progress["started_at"], 3)
            _save_session()
            _set('Refresh finished; some course sections still need attention.' if snapshot.content_cache.get('stats', {}).get('incomplete_courses') else 'Ready — all requested sections verified.', 1.0)
            _check_cancelled()
            _sync_google()
        except AuthExpiredError as exc:
            from accounts import require_login
            require_login()
            progress["auth_required"] = True
            keep_partial = False
            _set(str(exc), error=str(exc))
        except SessionError as exc:
            _set(str(exc), error=str(exc))
        except Exception as exc:
            text = str(exc) or "Refresh failed."
            _set(text, error=text)
        finally:
            secret = ""
            if kind in {'login', 'interactive'} and _cancel.is_set():
                from browser_credentials import forget
                from secure_storage import SecretStorageError
                try:
                    forget()
                except (OSError, SecretStorageError):
                    _push_log('Could not remove browser credentials. Sign out to retry cleanup.')
            from present import publish_stage
            if not keep_partial or _cancel.is_set():
                publish_stage(None)
            progress["timings"]["elapsed"] = round(time.monotonic() - progress["started_at"], 3)
            _session = None
            progress["busy"] = False
            progress["cancelled"] = _cancel.is_set()
            _done.set()
            try:
                import host

                host.return_to_app()
            except Exception:
                pass

    threading.Thread(target=work, daemon=True, name="bb-refresh").start()


def _check_cancelled():
    if _cancel.is_set():
        raise SessionError("Refresh cancelled. Your previous saved data is available.")


def cancel_job(job_id="", *, wait=False):
    with _lock:
        if job_id and job_id != progress.get("id"):
            return dict(progress)
        if progress["busy"]:
            _cancel.set()
            progress["message"] = "Cancelling…"
    if _session:
        _session.abort()
    if wait and not _done.wait(40):
        raise SessionError("Refresh is still stopping. Try signing out again shortly.")
    return dict(progress)


def reset_progress():
    """Discard the previous account's job only after its worker has stopped."""
    with _lock:
        if progress.get('busy'):
            raise SessionError('Wait for refresh to stop before clearing its state.')
        progress.clear()
        progress.update(busy=False, kind='', message='', percent=0.0, error='',
                        auth_required=False, google='', detail='', log=[],
                        counts={'courses': 0, 'folders': 0, 'files': 0},
                        id='', stage='', revision=0, timings={}, cancelled=False)
        _seen_courses.clear()
        _cancel.clear()
        from present import publish_stage
        publish_stage(None)


def _load_course_ids() -> set[str] | None:
    settings = load_settings()
    if not settings.get("load_filter_courses_only"):
        return None
    ids = {str(item) for item in (settings.get("load_course_ids") or []) if item}
    return ids or None


def _sync_google() -> None:
    settings = load_settings()
    if not settings.get("google_sync_enabled"):
        return
    from app.google_calendar import GoogleCalendarError, events_for_sync, load_account, sync_account, sync_policy

    account = load_account()
    if not account.get("refresh_token"):
        return
    _set("Updating Google Calendar…", 0.98)
    try:
        snapshot = Store()
        snapshot.load_cache()
        if not snapshot.snapshot.courses and not snapshot.snapshot.deadlines:
            progress["google"] = "Sign in and refresh before syncing Google Calendar."
            return
        events = events_for_sync(
            snapshot.snapshot,
            base_url=str(settings.get("base_url") or ""),
            hide_other=bool(settings.get("hide_calendar_events")),
        )
        _account, message = sync_account(account, events, cancelled=_cancel.is_set, **sync_policy(snapshot.snapshot, settings))
        progress["google"] = message
    except GoogleCalendarError as exc:
        progress["google"] = str(exc)
    except Exception as exc:
        progress["google"] = str(exc) or "Google Calendar sync failed."
