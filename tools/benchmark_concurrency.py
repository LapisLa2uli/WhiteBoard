"""Bounded, read-only Blackboard trials in a disposable native Windows profile.

No coursework, URLs, credentials, or cookies are written to the result file.
Run with --live --base-url HTTPS_ORIGIN --credentials credentials.txt.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
import shutil
import statistics
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', required=True)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--credentials', type=Path, required=True)
    parser.add_argument('--limits', default='8,16,24,32,40')
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--pipeline', action='store_true', help='Compare complete incremental refreshes after one full in-memory crawl')
    parser.add_argument('--evaluation', action='store_true', help='Use only current defaults; round-trip snapshots and probe conditional GET on at most six endpoints')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/concurrency-results.json')
    args = parser.parse_args()
    limits = [int(value) for value in args.limits.split(',')]
    if sys.platform != 'win32' or not all(1 <= n <= 40 for n in limits) or not 1 <= args.repeats <= 5:
        parser.error('Requires Windows; limits must be 1–40 and repeats 1–5.')
    with tempfile.TemporaryDirectory(prefix='whiteboard-benchmark-', ignore_cleanup_errors=True) as profile:
        os.environ['WHITEBOARD_DATA_DIR'] = profile
        import data
        data.install()
        import host
        from host import _windows as backend
        import session as session_module
        from session import WebSession
        from blackboard.api import fetch_snapshot, mygrades_path

        # Same native fetch/bridge as the app, with HTTP and Python caches bypassed.
        session_module._FETCH_JS = session_module._FETCH_JS.replace(
            'headers, signal: controller.signal', 'headers, cache:"no-store", signal: controller.signal')
        backend.SW_SHOW = backend.SW_SHOWNOACTIVATE = 0
        report = {'engine': 'Windows WebView2', 'http_cache': False, 'pipeline_quick': False if args.pipeline else None, 'runs': []}
        done = threading.Event()

        def save():
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')

        def new_session(limit):
            session = WebSession(args.base_url)
            session.concurrency = limit
            session._tell = lambda *unused: session._check_cancelled()
            return session

        def worker():
            try:
                host.wait_browser(30)
                discovery = new_session(24)
                credentials = [s.strip() for s in args.credentials.read_text('utf-8-sig').splitlines() if s.strip()]
                print('Signing into temporary benchmark profile', flush=True)
                discovery.login(credentials[0], credentials[1])
                credentials.clear()
                if args.pipeline:
                    print('Preparing an in-memory full crawl for incremental refresh trials', flush=True)
                    baseline = fetch_snapshot(discovery, quick=False, include_files=True, full=True,
                        on_stage=lambda snap, stage: print(json.dumps({'preparation_stage': stage}), flush=True))
                    def inventory(snap):
                        return {key: sorted((getattr(item, 'course_id', ''), item.id) for item in getattr(snap, key))
                                for key in ('courses', 'assignments', 'grades', 'deadlines', 'content_nodes', 'announcements')}
                    expected = inventory(baseline)
                    report['baseline_counts'] = {key: len(value) for key, value in expected.items()}
                    report['baseline_error_sections'] = list(baseline.errors)
                    profiles = [('previous', 24, 8, 16, 24), ('balanced', 32, 24, 24, 24), ('fast', 40, 32, 32, 32)]
                    if args.evaluation:
                        profiles = [profiles[-1]]
                        samples = [(url, row) for (url, accept), row in discovery._responses.items()
                                   if '/contents' in url and accept == 'application/json' and row.get('status') == 200][:6]
                        report['conditional_get'] = {'sampled': len(samples), 'advertised_validators': 0, 'not_modified': 0, 'returned_body': 0}
                        for index, (url, row) in enumerate(samples):
                            validators = row.get('validators') or {}
                            headers = ({'If-None-Match': validators['etag']} if validators.get('etag') else
                                       {'If-Modified-Since': validators['modified']} if validators.get('modified') else {})
                            if not headers:
                                continue
                            report['conditional_get']['advertised_validators'] += 1
                            script = session_module._FETCH_JS.replace('__KEY__', json.dumps('conditional'+str(index))).replace('__URLS__',json.dumps([url])).replace('__LIMIT__','1').replace('__ACCEPT__','"application/json"')
                            script = script.replace('const headers = { Accept:', 'const headers = {...'+json.dumps(headers)+', Accept:')
                            rows = discovery._run_batch_script(script, 'conditional'+str(index))
                            status = rows[0].get('status') if rows else 0
                            report['conditional_get']['not_modified'] += int(status == 304)
                            report['conditional_get']['returned_body'] += int(status == 200)
                    for repeat in range(args.repeats):
                        for name, concurrency, grades, html, assignments in (profiles if repeat % 2 == 0 else profiles[::-1]):
                            session = new_session(concurrency)
                            session.logged_in = True
                            session.grade_batch_size = grades
                            session.html_batch_size = html
                            session.assignment_batch_size = assignments
                            timings = {}
                            start = time.perf_counter()
                            snapshot = fetch_snapshot(session, quick=False, include_files=True, previous=baseline,
                                on_stage=lambda snap, stage: timings.update({stage: round(time.perf_counter()-start, 3)}))
                            result = {'profile': name, 'repeat': repeat+1, 'seconds': round(time.perf_counter()-start, 3),
                                      'stages': timings, 'inventory_matches': inventory(snapshot) == expected,
                                      'error_sections': list(snapshot.errors), 'files_indexed': snapshot.files_indexed,
                                      'metrics': session.metrics, 'final_limit': session.concurrency}
                            report['runs'].append(result)
                            save()
                            print(json.dumps(result), flush=True)
                            if not result['inventory_matches'] or session.metrics.get('throttled_attempts'):
                                raise RuntimeError('Pipeline trial did not preserve inventory or encountered throttling')
                            if args.evaluation:
                                from blackboard.models import Snapshot
                                baseline = Snapshot.from_dict(json.loads(json.dumps(snapshot.to_dict())))
                    return
                print('Discovering request samples', flush=True)
                snapshot = fetch_snapshot(discovery, quick=True, include_files=False)
                api_urls = [url for (url, accept), row in discovery._responses.items()
                            if accept == 'application/json' and '/contents' in url]
                assignments = list(dict.fromkeys(a.blackboard_url for a in snapshot.assignments
                                                if '/webapps/assignment/' in a.blackboard_url))
                grades = [args.base_url.rstrip('/') + mygrades_path(c.id) for c in snapshot.courses]
                rng = random.Random(20261205)
                for values in (api_urls, assignments, grades):
                    rng.shuffle(values)
                workloads = {'content_pages': (api_urls[:48], 'application/json'),
                             'grade_pages': (grades[:40], 'text/html,application/xhtml+xml'),
                             'assignment_pages': (assignments[:48], 'text/html,application/xhtml+xml')}
                # Warm each sampled endpoint equally. Some archived courses have
                # unavailable grade tools even at low concurrency; exclude those
                # from throughput trials and report them separately.
                report['warmup'] = {}
                for name, (urls, accept) in workloads.items():
                    warmup = new_session(8)
                    warmup.logged_in = True
                    rows = warmup._fetch(urls, accept)
                    usable = [r['url'] for r in rows if 200 <= int(r.get('status') or 0) < 300
                              and not r.get('error') and not warmup._login_response(r)]
                    report['warmup'][name] = {'requested': len(urls), 'usable': len(usable),
                                             'statuses': dict(Counter(str(r.get('status') or 0) for r in rows))}
                    workloads[name] = (usable, accept)
                report['sample_sizes'] = {name: len(urls) for name, (urls, _) in workloads.items()}
                print(json.dumps({'sample_sizes': report['sample_sizes']}), flush=True)
                blocked = {name: 41 for name in workloads}
                for repeat in range(args.repeats):
                    order = list(limits)
                    # Low-to-high first to detect saturation; crossover order thereafter.
                    if repeat:
                        rng.shuffle(order)
                    for limit in order:
                        for name, (urls, accept) in workloads.items():
                            if not urls or limit >= blocked[name]:
                                continue
                            session = new_session(limit)
                            session.logged_in = True
                            start = time.perf_counter()
                            rows = session._fetch(urls, accept)
                            seconds = time.perf_counter() - start
                            failures = sum(not 200 <= int(row.get('status') or 0) < 300 or bool(row.get('error')) or session._login_response(row) for row in rows)
                            latencies = sorted(float(row.get('elapsed_ms') or 0) for row in rows)
                            result = {'workload': name, 'limit': limit, 'repeat': repeat + 1,
                                      'seconds': round(seconds, 3), 'responses': len(rows), 'failures': failures,
                                      'statuses': dict(Counter(str(row.get('status') or 0) for row in rows)),
                                      'p95_ms': round(latencies[max(0, int(len(latencies)*.95)-1)], 1),
                                      'requests': session.metrics['requests'],
                                      'throttled_attempts': session.metrics.get('throttled_attempts', 0),
                                      'final_limit': session.concurrency}
                            report['runs'].append(result)
                            save()
                            print(json.dumps(result), flush=True)
                            if failures or result['throttled_attempts']:
                                blocked[name] = min(blocked[name], limit)
                            time.sleep(.25)
                summary = []
                for name in workloads:
                    for limit in limits:
                        rows = [r for r in report['runs'] if r['workload'] == name and r['limit'] == limit]
                        if rows:
                            summary.append({'workload': name, 'limit': limit, 'trials': len(rows),
                                            'median_seconds': round(statistics.median(r['seconds'] for r in rows), 3),
                                            'failures': sum(r['failures'] for r in rows),
                                            'throttled_attempts': sum(r['throttled_attempts'] for r in rows)})
                report['summary'] = summary
            except Exception as exc:
                # Exception text can include account details or authenticated URLs.
                report['error_type'] = type(exc).__name__
                print(json.dumps({'error_type': type(exc).__name__}), flush=True)
            finally:
                save()
                try:
                    host.clear_cookies()
                    report['cookies_cleared'] = True
                except Exception:
                    report['cookies_cleared'] = False
                save()
                done.set()
                backend._queue_call(lambda: backend.user32.PostMessageW(backend._state['hwnd'], backend.WM_CLOSE, 0, 0))

        host.set_bridge(lambda *unused: {})
        threading.Thread(target=worker, daemon=True).start()
        host.open_window('about:blank')
        if not done.is_set():
            raise RuntimeError('Benchmark window closed before completion')
        # WebView2 can release profile locks shortly after its window closes.
        target = Path(profile).resolve()
        if target.parent != Path(tempfile.gettempdir()).resolve() or not target.name.startswith('whiteboard-benchmark-'):
            raise RuntimeError('Unexpected benchmark profile path')
        for attempt in range(20):
            try:
                shutil.rmtree(target)
                break
            except FileNotFoundError:
                break
            except OSError:
                time.sleep(.5)
        if target.exists():
            report['profile_cleanup_pending'] = True
            save()
        return int('error_type' in report)


if __name__ == '__main__':
    raise SystemExit(main())
