"""Reconcile visible content and reuse enrichment for verified revisions.

Stored inside the account's atomic snapshot. Failed inventories cannot remove
cached items; absence must be confirmed by two complete course inventories.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlparse

from blackboard.models import ContentNode

VERSION = 1
PARSER_VERSION = 3
FIELDS = 'id,parentId,created,modified,hasChildren'
MAX_ITEMS = 5000
MAX_PAGES = 30


def _failure_reason(status):
    if status in (401, 403):
        return 'Blackboard denied access to part of this course.'
    if status in (429, 503):
        return 'Blackboard is busy or temporarily limiting requests.'
    if status == 0 or status >= 500:
        return 'A network or server error prevented verification.'
    if status == 404:
        return 'A course section is no longer available at its saved address.'
    return 'The content listing is incomplete or uses an unsupported format.'


def _check(session):
    check = getattr(session, '_check_cancelled', None)
    if check:
        check()


def _verified(value):
    """Successful checks remain reusable while the manifest revision matches."""
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt.tzinfo is not None
    except (TypeError, ValueError):
        return False


def _revision(item):
    from blackboard.api import parse_dt
    modified = item.get('modified')
    if not modified or parse_dt(modified) is None:
        return None
    return [modified, item.get('parentId') or item.get('_parentId') or '',
            item.get('created'), bool(item.get('hasChildren'))]


def _listings(session, requests):
    """Batch independent pagination chains, preserving explicit completeness."""
    from blackboard.api import _json_rows_for, _bb_pk
    result = {key: {'items': [], 'complete': False, 'status': 0} for key in requests}
    pending = dict(requests)
    seen = {key: set() for key in requests}
    ids = {key: set() for key in requests}
    for _ in range(MAX_PAGES):
        _check(session)
        batch = {}
        for key, path in pending.items():
            url, origin = urlparse(path), urlparse(session.base_url)
            if (url.netloc and (url.scheme, url.netloc) != (origin.scheme, origin.netloc)) or path in seen[key]:
                continue
            seen[key].add(path)
            batch[key] = path
        if not batch:
            break
        rows = _json_rows_for(session, list(batch.values()))
        _check(session)
        pending = {}
        for key, row in zip(batch, rows):
            state = result[key]
            state['status'] = int(row.get('status') or 0)
            data = row.get('data')
            if state['status'] != 200 or not isinstance(data, (dict, list)):
                continue
            page = data if isinstance(data, list) else data.get('results')
            if page is None and isinstance(data, dict):
                page = data.get('items', data.get('contents'))
            if not isinstance(page, list):
                continue
            # Overlaps can signal a changing inventory. Never prune from it.
            valid = True
            for item in page:
                iid = _bb_pk(item.get('id')) if isinstance(item, dict) else ''
                if not iid or iid in ids[key]:
                    valid = False
                    continue
                ids[key].add(iid)
                state['items'].append(item)
            if not valid or len(state['items']) > MAX_ITEMS:
                state['items'] = state['items'][:MAX_ITEMS]
                continue
            paging = (data.get('paging') or {}) if isinstance(data, dict) else {}
            if not isinstance(paging, dict):
                continue
            nxt = paging.get('nextPage') or paging.get('next') or ''
            if nxt:
                pending[key] = str(nxt)
            else:
                state['complete'] = True
    for state in result.values():
        state['reason'] = '' if state['complete'] else _failure_reason(state['status'])
    return result


def _inventory(session, course_ids, compact, *, fields=FIELDS):
    """Prefer recursive listing; traverse accessible folders on fallback."""
    from blackboard.api import _is_folder_item

    def path(cid, folder='', recursive=False, internal=False):
        prefix = '/learn/api/v1' if internal else '/learn/api/public/v1'
        p = f'{prefix}/courses/{quote(cid, safe="")}/contents'
        if folder:
            p += f'/{quote(folder, safe="")}/children'
        p += '?limit=200&includeInActivityTracking=false'
        if recursive:
            p += '&recursive=true'
        if compact[cid]:
            p += '&fields=' + fields
        return p

    roots = _listings(session, {c: path(c, recursive=True) for c in course_ids})
    fallback = [c for c in course_ids if not roots[c]['complete']]
    if fallback:
        plain = _listings(session, {c: path(c) for c in fallback})
        internal = [c for c in fallback if not plain[c]['complete']]
        if internal:
            alt = _listings(session, {c: path(c, internal=True) for c in internal})
            for c in internal:
                if alt[c]['complete']:
                    plain[c] = alt[c]
        for c in fallback:
            roots[c] = plain[c]
    visited = {c: set() for c in fallback}
    queue = {(c, x['id']) for c in fallback for x in roots[c]['items'] if _is_folder_item(x)}
    while queue:
        _check(session)
        batch = {}
        for c, folder in sorted(queue):
            if folder in visited[c]:
                continue
            if len(roots[c]['items']) >= MAX_ITEMS:
                roots[c]['complete'] = False
                continue
            visited[c].add(folder)
            batch[(c, folder)] = path(c, folder)
        if not batch:
            break
        scopes = _listings(session, batch)
        failed = [key for key, state in scopes.items() if not state['complete']]
        if failed:
            alt = _listings(session, {key: path(*key, internal=True) for key in failed})
            for key in failed:
                if alt[key]['complete']:
                    scopes[key] = alt[key]
        queue = set()
        for (c, folder), scope in scopes.items():
            roots[c]['complete'] &= scope['complete']
            if not scope['complete']:
                roots[c]['reason'] = scope['reason']
            known = {x['id'] for x in roots[c]['items']}
            for item in scope['items']:
                if item['id'] in known:
                    continue
                if len(roots[c]['items']) >= MAX_ITEMS:
                    roots[c]['complete'] = False
                    break
                item.setdefault('parentId', folder)
                roots[c]['items'].append(item)
                known.add(item['id'])
                if _is_folder_item(item):
                    queue.add((c, item['id']))
    return roots


def _upgrade_cached_nodes(record, course_id, base_url):
    """Apply parser fixes even when optional attachment discovery is denied."""
    from blackboard.api import content_nodes_from_items
    fresh = content_nodes_from_items([record['raw']], course_id, base_url)
    saved = [ContentNode.from_dict(n) for n in record.get('nodes', [])]
    if not fresh:
        return saved
    primary = fresh[0]
    known_paths = {n.download_path for n in fresh if n.download_path}
    old_by_path = {n.download_path: n for n in saved if n.download_path}
    for node in fresh:
        old = old_by_path.get(node.download_path)
        if old:
            node.size_bytes, node.size_known = old.size_bytes, old.size_known
            node.size_checked_at = old.size_checked_at
    for node in saved:
        if node.id == primary.id:
            if node.download_path and node.download_path not in known_paths:
                if primary.kind == 'assignment':
                    node.id += ':cached-attachment'
                    node.parent_id = primary.parent_id
                    node.handler = ''
                    fresh.append(node)
                elif primary.kind != 'folder':
                    fresh[0] = node
            elif node.kind == 'folder' and primary.kind != 'assignment':
                primary.kind = 'folder'
            continue
        if any(n.id == node.id for n in fresh) or (node.download_path and node.download_path in known_paths):
            continue
        if primary.kind == 'assignment' and node.parent_id == primary.id:
            node.parent_id = primary.parent_id
        fresh.append(node)
    return fresh


def restore_visible_content(session, snapshot, previous):
    """Expose only this authenticated account's saved index during refresh."""
    cache = previous.content_cache if previous else {}
    if (not snapshot.user_id or cache.get('user_id') != snapshot.user_id
            or cache.get('origin') != session.base_url.rstrip('/').lower()):
        return
    courses = {c.id for c in snapshot.courses}
    if snapshot.sync_scope and snapshot.sync_scope != 'all':
        courses &= set(snapshot.sync_scope.split(','))
    snapshot.content_cache = deepcopy(cache)
    snapshot.content_nodes = []
    for cid in courses:
        saved = cache.get('courses', {}).get(cid, {})
        nodes = [n for r in saved.get('records', {}).values() for n in r.get('nodes', [])]
        nodes.extend(saved.get('legacy_nodes', []))
        snapshot.content_nodes.extend(ContentNode.from_dict(n) for n in nodes if n.get('course_id') == cid)
    snapshot.completeness['content_links'] = False


def crawl(session, snapshot, courses, *, previous=None, full=False, include_html=True, now=None, on_stage=None):
    from blackboard.api import (
        ContentEntry, _entry_from_content_item, content_nodes_from_items,
        _enrich_attachments_parallel, _merge_parallel_html, _json_rows_for, parse_dt,
    )
    now = now or datetime.now(timezone.utc)
    origin = session.base_url.rstrip('/').lower()
    old_cache = previous.content_cache if previous else {}
    if (old_cache.get('version') != VERSION or old_cache.get('origin') != origin
            or not snapshot.user_id or old_cache.get('user_id') != snapshot.user_id):
        old_cache = {}
    old_courses = old_cache.get('courses') or {}
    all_courses = courses
    retry_ids = getattr(session, 'retry_course_ids', None)
    if retry_ids is not None:
        courses = [course for course in courses if course.id in retry_ids]
    untouched = {course.id for course in all_courses} - {course.id for course in courses}
    kept_nodes = [deepcopy(node) for node in (previous.content_nodes if previous else []) if node.course_id in untouched]
    # Older app versions have nodes but no revision manifest. Preserve their
    # unobserved nodes until this school's course inventory confirms absence.
    legacy_allowed = bool(previous and previous.user_id == snapshot.user_id and
                          previous.courses and all(c.blackboard_url and
                          urlparse(c.blackboard_url).netloc.lower() == urlparse(origin).netloc
                          and urlparse(c.blackboard_url).scheme == 'https'
                          for c in previous.courses))
    # Preserve unselected courses when the user changes a load filter.
    cache = {'version': VERSION, 'origin': origin, 'user_id': snapshot.user_id,
             'courses': deepcopy(old_courses)}
    compact = {c.id: not full and old_courses.get(c.id, {}).get('parser_version') == PARSER_VERSION and bool(old_courses.get(c.id)) and
               _verified(old_courses[c.id].get('checked')) for c in courses}
    session._tell('Checking course content for changes…', .34)
    inventories = _inventory(session, [c.id for c in courses], compact)
    stats = dict(reused=0, fetched=0, added=0, changed=0, removed=0, pending_removal=0, incomplete_courses=0)
    states = {}
    details = []
    for course in courses:
        cid = course.id
        old = old_courses.get(cid) or {}
        records = deepcopy(old.get('records') or {})
        inv = inventories[cid]
        seen = {x['id'] for x in inv['items']}
        dirty = not compact[cid] or old.get('html') != include_html
        for iid in list(records):
            if iid in seen:
                records[iid]['missing'] = 0
            elif inv['complete']:
                records[iid]['missing'] = int(records[iid].get('missing') or 0) + 1
                if records[iid]['missing'] >= 2:
                    del records[iid]
                    stats['removed'] += 1
                    dirty = True
                else:
                    stats['pending_removal'] += 1
        states[cid] = {'records': records, 'complete': inv['complete'], 'dirty': dirty, 'groups': {},
                       'reasons': [] if inv['complete'] else [inv.get('reason') or _failure_reason(inv.get('status', 0))]}
        for item in inv['items']:
            iid = item['id']
            record = records.get(iid)
            rev = _revision(item)
            # Keep failed enrichment visible, but avoid re-requesting the same
            # unchanged item on every immediate restart. Full refresh bypasses this.
            retry = record.get('retry_after') if record else None
            try:
                deferred = now < datetime.fromisoformat(retry) <= now + timedelta(minutes=30)
            except (TypeError, ValueError):
                deferred = False
            if (retry_ids is None and compact[cid] and record and rev is not None
                    and record.get('attempted_revision') == rev and deferred):
                state = states[cid]
                state['complete'] = False
                state['reasons'].append('Attachment verification is deferred after an earlier failure. Retry to check now.')
                stats['reused'] += 1
                continue
            if (compact[cid] and record and rev is not None and record.get('revision') == rev
                    and _verified(record.get('checked'))):
                stats['reused'] += 1
                continue
            details.append((cid, iid, item))
    paths = [f'/learn/api/public/v1/courses/{quote(c, safe="")}/contents/{quote(i, safe="")}?includeInActivityTracking=false'
             for c, i, item in details if 'title' not in item]
    fetched = iter(_json_rows_for(session, paths))
    _check(session)
    for cid, iid, manifest in details:
        item = manifest
        if 'title' not in item:
            row = next(fetched)
            item = row.get('data') if row.get('status') == 200 else None
        if not isinstance(item, dict) or item.get('id') != iid or 'title' not in item:
            states[cid]['complete'] = False
            states[cid]['reasons'].append('Some changed content details could not be verified.')
            continue
        item = deepcopy(item)
        if manifest.get('parentId') and not item.get('parentId'):
            item['parentId'] = manifest['parentId']
        state = states[cid]
        state['dirty'] = True
        nodes = content_nodes_from_items([item], cid, session.base_url)
        state['records'][iid] = {'raw': item, 'revision': _revision(item),
                                  'checked': now.isoformat(), 'missing': 0}
        state['groups'][iid] = nodes
        stats['fetched'] += 1
        stats['changed' if iid in old_courses.get(cid, {}).get('records', {}) else 'added'] += 1
    groups = [(cid, nodes) for cid, state in states.items() for nodes in state['groups'].values()]
    session._tell(f"Reusing {stats['reused']} unchanged items; loading {stats['fetched']} items…", .58)
    session._content_bodies_loaded = {
        (cid, iid) for cid, state in states.items() for iid in state['groups']
        if 'body' in state['records'][iid]['raw']
    }
    failed = _enrich_attachments_parallel(session, groups, session.base_url)
    for cid, iid in failed:
        state = states[cid]
        state['complete'] = False
        state['reasons'].append('Some attachment details could not be verified; previously saved links are retained.')
        attempted_revision = state['records'][iid]['revision']
        old = (old_courses.get(cid) or {}).get('records', {}).get(iid)
        if old:
            state['records'][iid] = deepcopy(old)
            state['groups'][iid] = (_upgrade_cached_nodes(old, cid, session.base_url)
                if old_courses[cid].get('parser_version') != PARSER_VERSION
                else [ContentNode.from_dict(n) for n in old.get('nodes', [])])
            state['records'][iid]['checked'] = ''
        else:
            state['records'][iid]['checked'] = ''
        state['records'][iid]['attempted_revision'] = attempted_revision
        state['records'][iid]['retry_after'] = (now + timedelta(minutes=30)).isoformat()
    _check(session)
    built = []
    for cid, state in states.items():
        records = state['records']
        if not state['complete']:
            # An inventory alone cannot confirm deletion if later enrichment
            # failed: roll back absence counters for the whole course scope.
            for iid, old_record in old_courses.get(cid, {}).get('records', {}).items():
                if iid not in records:
                    records[iid] = deepcopy(old_record)
                    stats['removed'] -= 1
                else:
                    if records[iid].get('missing', 0) > old_record.get('missing', 0):
                        stats['pending_removal'] -= 1
                    records[iid]['missing'] = old_record.get('missing', 0)
        for iid, record in records.items():
            if iid not in state['groups']:
                state['groups'][iid] = [ContentNode.from_dict(x) for x in record.get('nodes', [])]
        nodes = [n for group in state['groups'].values() for n in group]
        if state['dirty']:
            entries = [_entry_from_content_item(r['raw'], cid, session.base_url) for r in records.values()]
        else:
            entries = []
            for data in old_courses[cid].get('entries', []):
                data = dict(data)
                data['due_at'] = parse_dt(data.get('due_at'))
                entries.append(ContentEntry(**data))
        old = old_courses.get(cid) or {}
        legacy = old.get('legacy_nodes', [])
        if not old and legacy_allowed:
            legacy = [n.to_dict() for n in previous.content_nodes if n.course_id == cid]
        legacy = [n for n in legacy if n['id'].split(':')[0] not in records]
        missing = int(old.get('legacy_missing') or 0) + int(state['complete'])
        state['legacy_nodes'] = legacy if missing < 2 else []
        state['legacy_missing'] = missing
        nodes.extend(ContentNode.from_dict(n) for n in state['legacy_nodes'])
        built.append((cid, entries, nodes))
    if include_html:
        _merge_parallel_html(session, [b for b in built if states[b[0]]['dirty']])
    _check(session)
    snapshot.content_nodes = kept_nodes + [n for _, _, nodes in built for n in nodes]
    for cid, entries, nodes in built:
        state = states[cid]
        legacy_ids = {n['id'] for n in state['legacy_nodes']}
        state['legacy_nodes'] = [n.to_dict() for n in nodes if n.id in legacy_ids]
        for iid, group in state['groups'].items():
            state['records'][iid]['nodes'] = [n.to_dict() for n in group]
        serialized = []
        for entry in entries:
            obj = asdict(entry)
            obj['due_at'] = entry.due_at.isoformat() if entry.due_at else None
            serialized.append(obj)
        cache['courses'][cid] = {'records': state['records'], 'entries': serialized,
                                  'checked': (old_courses[cid].get('checked') if compact[cid] else now.isoformat()), 'html': include_html,
                                  'legacy_nodes': state['legacy_nodes'], 'legacy_missing': state['legacy_missing'],
                                  'parser_version': PARSER_VERSION, 'complete': bool(state['complete']),
                                  'reasons': sorted(set(state['reasons']))}
    stats['incomplete_courses'] = sum(cache['courses'].get(c.id, {}).get('complete') is False for c in all_courses)
    stats['unknown_sizes'] = sum(n.kind == 'file' and not n.size_known for n in snapshot.content_nodes)
    cache['stats'] = stats
    snapshot.content_cache = cache
    snapshot.completeness['files'] = not stats['incomplete_courses']
    # Save a complete link manifest before optional size checks so cancellation
    # during metadata does not discard successfully verified course links.
    snapshot.completeness['content_links'] = not stats['incomplete_courses']
    if on_stage:
        on_stage(snapshot, 'file_links')
    from blackboard.file_sizes import enrich_file_sizes
    enrich_file_sizes(session, [n for _, _, nodes in built for n in nodes], now=now,
                      on_batch=(lambda: on_stage(snapshot, 'file_sizes')) if on_stage else None)
    _check(session)
    for cid, entries, nodes in built:
        state = states[cid]
        for iid, group in state['groups'].items():
            state['records'][iid]['nodes'] = [n.to_dict() for n in group]
        legacy_ids = {n['id'] for n in state['legacy_nodes']}
        cache['courses'][cid]['legacy_nodes'] = [n.to_dict() for n in nodes if n.id in legacy_ids]
    stats['unknown_sizes'] = sum(n.kind == 'file' and not n.size_known for n in snapshot.content_nodes)
    if on_stage:
        on_stage(snapshot, 'content_checkpoint')
    getattr(session, 'metrics', {}).update({'content_' + k: v for k, v in stats.items()})
    session._tell('Finished checking course content…', .75)
    return [e for _, entries, _ in built for e in entries], snapshot.content_nodes
