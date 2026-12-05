"""Inspect and clear only known cache files, without reading account secrets."""
import re
from datetime import datetime, timezone
import data

CATEGORIES = {
    'course_data': ('Saved course data', ('snapshot.json', 'crawl-cache.json', 'content-checkpoint.json', 'dashboard.json')),
    'preferences': ('Preferences', ('settings.json',)),
    'tokens': ('Protected Google credentials', ('google_calendar.json',)),
}


def _profile(key):
    if not re.fullmatch(r'[a-f0-9]{64}|signed-out', str(key)):
        raise ValueError('Invalid account selection.')
    root = (data.APP_DIR / 'accounts').resolve()
    path = root / key
    if path.is_symlink() or path.resolve().parent != root:
        raise ValueError('Account storage is outside the profile directory.')
    return path


def storage_summary():
    root = data.APP_DIR / 'accounts'
    profiles = []
    for child in sorted(root.iterdir()) if root.exists() else []:
        if not re.fullmatch(r'[a-f0-9]{64}|signed-out', child.name) or child.is_symlink() or not child.is_dir():
            continue
        rows = []
        for key, (label, names) in CATEGORIES.items():
            sizes = []; times = []
            for name in names:
                for suffix in ('', '.bak'):
                    path = child / (name + suffix)
                    if path.is_file() and not path.is_symlink():
                        stat = path.stat(); sizes.append(stat.st_size); times.append(stat.st_mtime)
            rows.append({'id': key, 'label': label, 'bytes': sum(sizes),
                         'updated': datetime.fromtimestamp(max(times), timezone.utc).isoformat() if times else ''})
        profiles.append({'id': child.name, 'current': child.resolve() == data.DATA_DIR.resolve(), 'categories': rows})
    return {'profiles': profiles}


def clear_course_data(key):
    path = _profile(key)
    for name in CATEGORIES['course_data'][1]:
        for suffix in ('', '.bak'):
            candidate = path / (name + suffix)
            if candidate.is_symlink():
                raise ValueError('Cannot clear redirected storage.')
            candidate.unlink(missing_ok=True)
    if path.resolve() == data.DATA_DIR.resolve():
        import present
        present.publish_stage(None)
        present._snapshot_cache.update(key=None, snapshot=None)
    return storage_summary()
