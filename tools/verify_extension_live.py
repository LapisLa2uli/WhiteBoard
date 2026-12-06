"""Opt-in, read-only school smoke test of the actual unpacked extension.

Credentials stay in memory and a disposable browser profile. Only aggregate
counts/statuses are printed. No submissions or production browser data are used.
"""
import argparse
from collections import Counter
from pathlib import Path
import tempfile
import time
from playwright.sync_api import sync_playwright
from build_extension import build


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', required=True)
    parser.add_argument('--credentials', type=Path, required=True)
    parser.add_argument('--origin', default='https://shs.blackboardchina.cn')
    parser.add_argument('--timeout', type=int, default=360)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='whiteboard-extension-live-',ignore_cleanup_errors=True) as directory:
        base=Path(directory);extension=build(base/'extension',args.origin)
        with sync_playwright() as p:
            ctx=p.chromium.launch_persistent_context(str(base/'profile'),channel='chromium',headless=True,
                args=[f'--disable-extensions-except={extension}',f'--load-extension={extension}'])
            page=ctx.new_page()
            page.goto(args.origin+'/webapps/login/',wait_until='domcontentloaded',timeout=60000)
            consent=page.get_by_role('button',name='Agree and Continue',exact=False)
            if consent.count():consent.first.click()
            credentials=[s.strip() for s in args.credentials.read_text('utf-8-sig').splitlines() if s.strip()]
            page.locator('input#user_id, input[name="username"]').first.fill(credentials[0])
            page.locator('input#password, input[name="password"]').first.fill(credentials[1]);credentials.clear()
            page.locator('input#password, input[name="password"]').first.press('Enter')
            page.wait_for_timeout(3000)
            # After login, disallow writes from the extension or native page.
            ctx.route(args.origin+'/**',lambda route:route.continue_() if route.request.method in ('GET','HEAD','OPTIONS') else route.abort())
            page.goto(args.origin+'/webapps/portal/execute/tabs/tabAction?tab_tab_group_id=_1_1',wait_until='domcontentloaded')
            ui=page.frame_locator('#whiteboard-extension-root iframe')
            ui.locator('#shell').wait_for(timeout=40000)
            frame=next(f for f in page.frames if f.url.startswith('chrome-extension://'))
            counts=Counter()
            ctx.on('response',lambda res:counts.update([res.status]) if '/learn/api/' in res.url or 'myGrades' in res.url else None)
            started=time.monotonic();last=None
            while time.monotonic()-started<args.timeout:
                result=frame.evaluate('''({loading,error:!!jobError,courses:state.courses.length,
                    assignments:state.assignments.length,grades:state.graded.length,
                    files:state.content_nodes.length,indexed:state.files_indexed,
                    incomplete:state.content_health.courses.length,
                    unknown_sizes:state.content_health.stats.unknown_sizes,
                    stage:state.job.stage,stats:state.content_health.stats})''')
                if result!=last:print(result,flush=True);last=result
                if not result['loading']:break
                page.wait_for_timeout(5000)
            print('HTTP status counts:',dict(counts),flush=True)
            assert result['courses']>0 and result['assignments']>0 and result['files']>0 and result['grades']>0,result
            assert not result['loading'] and not result['error'],result
            for route in ['/assignments','/calendar','/grades','/contents','/settings']:
                ui.locator('nav [data-go="'+route+'"]').click()
                assert ui.locator('#page-body').inner_text().strip()
            print('Live school extension navigation and crawl passed.',flush=True)
            ctx.close()


if __name__=='__main__':main()
