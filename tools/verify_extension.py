"""Exercise the actual MV3 extension against a synthetic HTTPS Blackboard server.

Requires Playwright Chromium. Uses disposable extension/browser profiles and no
real credentials. No production browser profile or school data is modified.
"""
import json
from pathlib import Path
import tempfile
import time
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright
from build_extension import build

ROOT=Path(__file__).resolve().parents[1]
ORIGIN='https://school.example'

def main():
    with tempfile.TemporaryDirectory(prefix='whiteboard-mv3-test-') as directory:
        base=Path(directory);extension=build(base/'extension',ORIGIN)
        state={'user':'user-a','revision':'2026-12-01T00:00:00Z','name':'Practice.pdf','missing':False,'deny':False}
        calls=[];errors=[]
        def fixture(route):
            request=route.request;url=urlsplit(request.url);query=parse_qs(url.query);path=url.path
            calls.append((path,query,request.method))
            if path.startswith('/learn/api/') or 'myGrades' in path:
                assert 'session=fixture' in request.all_headers().get('cookie',''), 'School cookie missing'
            status=200;data=None
            if path.endswith('/contents') and state.pop('throttle',False):
                route.fulfill(status=429,headers={'Retry-After':'3'},content_type='application/json',body='{}');return
            if path.endswith('/users/me'):
                if state['user'] is None:status=401;data={}
                else:data={'id':state['user'],'userName':'demo','name':{'given':'Test','family':'Student'}}
            elif 'memberships' in path or path.endswith('/courses'):
                data={'results':[{'id':cid,'course':{'id':cid,'name':name}} for cid,name in [('_10_1','Math'),('_20_1','English')]]}
            elif 'calendar' in path:
                data={'results':[{'id':'deadline','courseId':'_10_1','contentId':'_a_1','title':'Essay','startDate':'2027-01-10T10:00:00Z','contentHandler':{'id':'resource/x-bb-assignment'}},
                                 {'id':'event','title':'Assembly','type':'event','startDate':'2027-01-11T10:00:00Z'}]}
            elif 'myGrades' in path:
                route.fulfill(content_type='text/html',body='<div class="itemRow"><div class="gradable"><a>Essay</a><a>Assignment</a></div><span class="grade"><span class="hideoff">Grade:</span>8</span><span class="pointsPossible">/ 10</span><div class="feedback">Well explained</div></div>');return
            elif path.endswith('/download'):
                route.fulfill(status=206,headers={'Content-Type':'application/pdf','Content-Range':'bytes 0-0/2048','Content-Length':'1'},body='x');return
            elif path.endswith('/attachments'):
                data={'results':[] if '/_a_1/' in path else [{'id':'_att_1','fileName':state['name']}]}
            elif path.endswith('/contents'):
                if state['deny']:status=403;data={}
                else:
                    values=[{'id':'_f_1','title':'Exercises','modified':'2026-12-01T00:00:00Z','hasChildren':True,'contentHandler':{'id':'resource/x-bb-folder'}},
                            {'id':'_a_1','title':'Essay','modified':'2026-12-01T00:00:00Z','contentHandler':{'id':'resource/x-bb-assignment'},'body':'<p>Explain your reasoning.</p><a href="/rubric.pdf">Rubric</a>'}]
                    if not state['missing']:values.append({'id':'_p_1','parentId':'_f_1','title':state['name'],'modified':state['revision'],'created':'2026-11-01T00:00:00Z','contentHandler':{'id':'resource/x-bb-file'}})
                    data={'results':values}
            elif path.endswith('/children'):
                data={'results':[]};status=403 if state['deny'] else 200
            elif path.startswith('/learn/api/'):
                status=404;data={}
            if data is not None:route.fulfill(status=status,content_type='application/json',body=json.dumps(data));return
            if path.endswith('.pdf'):
                route.fulfill(content_type='application/pdf',headers={'Content-Length':'1024'},body='x'*1024);return
            route.fulfill(content_type='text/html',headers={'Content-Security-Policy':"default-src 'self'; script-src 'self'; frame-src 'self'; style-src 'self' 'unsafe-inline'"},body='<html><body><h1>Original Blackboard</h1><button id="native-submit">Native submission</button></body></html>')
        with sync_playwright() as p:
            def context():
                ctx=p.chromium.launch_persistent_context(str(base/'profile'),channel='chromium',headless=True,args=[f'--disable-extensions-except={extension}',f'--load-extension={extension}'])
                ctx.route(ORIGIN+'/**',fixture)
                ctx.add_cookies([{'name':'session','value':'fixture','domain':'school.example','path':'/','httpOnly':True,'secure':True}])
                return ctx
            ctx=context();page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(ORIGIN+'/webapps/portal/execute/tabs/tabAction')
            ui=page.frame_locator('#whiteboard-extension-root iframe')
            ui.locator('#shell').wait_for(timeout=20000)
            def frame():return next(f for f in page.frames if f.url.startswith('chrome-extension://'))
            def finished():
                end=time.monotonic()+30
                while time.monotonic()<end:
                    if frame().evaluate("!!(state && state.files_indexed && !loading)"):return
                    page.wait_for_timeout(100)
                raise AssertionError(frame().evaluate('({loading,jobError,state})'))
            finished()
            assert frame().evaluate('state.courses.length')==2
            assert frame().evaluate('state.assignments.length')==1
            assert page.locator('#native-submit').evaluate('(e)=>e.inert || e.closest("[inert]")!==null')
            assert frame().evaluate('state.graded.some(g=>g.label==="8 / 10")')
            assert frame().evaluate('state.assignments[0].status==="submitted"')
            for route in ['/assignments','/calendar','/grades','/contents','/settings','/home']:
                ui.locator('nav [data-go="'+route+'"]').click();assert ui.locator('#page-body').inner_text().strip()
            ui.locator('nav [data-go="/contents"]').click();ui.locator('#contents-search').fill('Practice.pdf')
            ui.locator('.file-row').filter(has_text='Practice.pdf').first.wait_for();assert frame().evaluate('state.content_nodes.filter(n=>n.name==="Practice.pdf").length')==2
            assert frame().evaluate('state.content_nodes.filter(n=>n.name==="Practice.pdf").every(n=>n.size_label==="2.0 KB")')
            (ROOT/'build').mkdir(exist_ok=True)
            page.screenshot(path=str(ROOT/'build/extension-preview.png'))
            print('Initial crawl, session sharing, all pages, search, grades and file sizes passed.',flush=True)
            calls.clear();ui.locator('#refresh').click();finished()
            assert not any(path.endswith('/attachments') for path,_,_ in calls),calls
            assert frame().evaluate('state.content_health.stats.reused')==6
            print('Unchanged refresh reused all six content records without attachment requests.',flush=True)
            # One account refreshes in one tab; another tab reads its checkpoints.
            state['throttle']=True
            frame().evaluate('refreshNow(true)')
            peer=ctx.new_page();peer.goto(ORIGIN+'/webapps/portal/execute/tabs/tabAction')
            peer.frame_locator('#whiteboard-extension-root iframe').locator('#shell').wait_for()
            peer_frame=next(f for f in peer.frames if f.url.startswith('chrome-extension://'))
            peer_job=peer_frame.evaluate("api('/api/refresh')")
            assert peer_job['busy'] and 'Another Blackboard tab' in peer_job['message'],peer_job
            finished();peer.close()
            state['throttle']=True
            frame().evaluate('refreshNow(true)')
            frame().evaluate("api('/api/cancel')")
            end=time.monotonic()+10
            while time.monotonic()<end:
                if not frame().evaluate("api('/api/progress').then(j=>j.busy)"):break
                page.wait_for_timeout(100)
            assert frame().evaluate("api('/api/session').then(s=>!s.auth_required)")
            frame().evaluate("api('/api/settings',{list_page_size:20})")
            frame().evaluate('refreshNow()');finished()
            print('Cross-tab refresh ownership, Retry-After pause and cancel/resume passed.',flush=True)
            state['name']='Changed.pdf';state['revision']='2026-12-02T00:00:00Z'
            ui.locator('#refresh').click();finished()
            assert frame().evaluate('state.content_nodes.some(n=>n.name==="Changed.pdf")')
            state['missing']=True;state['deny']=True
            ui.locator('#refresh').click();finished()
            assert frame().evaluate('state.content_nodes.some(n=>n.name==="Changed.pdf")')
            assert frame().evaluate('state.content_health.courses.length')==2
            state['deny']=False
            ui.locator('#refresh').click();finished();assert frame().evaluate('state.content_nodes.some(n=>n.name==="Changed.pdf")')
            ui.locator('#refresh').click();finished();assert not frame().evaluate('state.content_nodes.some(n=>n.name==="Changed.pdf")')
            print('Changed content, failed-scope retention and two-check removal passed.',flush=True)
            ui.locator('nav [data-go="/assignments"]').click()
            ui.locator('[data-folder="submitted"]').click()
            ui.locator('article[data-go]').first.click()
            assert 'Explain your reasoning.' in ui.locator('#page-body').inner_text()
            assert 'Rubric' in ui.locator('#page-body').inner_text()
            with ctx.expect_page() as opened:ui.locator('[data-open]').first.click()
            native=opened.value;native.wait_for_url('**/webapps/assignment/**');native.wait_for_load_state()
            assert native.locator('#native-submit').is_visible();assert native.locator('#whiteboard-extension-root iframe').count()==0
            native.close()
            page.locator('#whiteboard-extension-root > div > button').click()
            assert page.locator('#native-submit').evaluate('(e)=>!e.inert')
            page.locator('#whiteboard-extension-root > div > button').click();ui.locator('#shell').wait_for()
            print('Exact assignment destinations and Original Blackboard toggle passed.',flush=True)
            # A worker restart must not discard the persisted cache.
            cdp=ctx.new_cdp_session(page);cdp.send('ServiceWorker.enable');cdp.send('ServiceWorker.stopAllWorkers')
            assert frame().evaluate("api('/api/state').then(s=>s.courses.length)")==2
            state['user']='user-b'
            result=frame().evaluate("api('/api/session')")
            assert result['auth_required']
            page.reload();ui.locator('#shell').wait_for();finished()
            assert frame().evaluate('state.user_name')=='Test Student'
            print('Service-worker restart and account-change detection passed.',flush=True)
            ctx.close();state['user']='user-a';calls.clear();ctx=context();page=ctx.new_page();page.goto(ORIGIN+'/webapps/portal/execute/tabs/tabAction')
            ui=page.frame_locator('#whiteboard-extension-root iframe');ui.locator('#shell').wait_for();finished()
            assert not any(path.endswith('/attachments') for path,_,_ in calls),calls
            state['user']=None;page.reload();page.locator('#whiteboard-extension-root').wait_for()
            page.wait_for_function("document.querySelector('#whiteboard-extension-root').textContent.includes('Sign in')")
            assert page.locator('#native-submit').is_visible();assert page.locator('#whiteboard-extension-root iframe').count()==0
            assert not errors,errors
            ctx.close()
            print('Browser restart cache reuse and signed-out native fallback passed.',flush=True)

if __name__=='__main__':main()
