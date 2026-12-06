"""Run a disposable MV3 experiment with synthetic school data. Requires Playwright Chromium.

Does not install into the user browser, read credentials, or contact Blackboard.
The original fetch script and frontend are copied into a temporary extension.
The UI uses synthetic API replies; this does not test a ported crawler.
"""
import json, tempfile, shutil, re
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
source=(root/'src/session.py').read_text(encoding='utf8').split('_FETCH_JS = r"""',1)[1].split('"""',1)[0]
source=source.replace('__KEY__','"wbprobe"').replace('__URLS__','["https://school.example/learn/api/v1/users/me"]').replace('__ACCEPT__','"application/json"').replace('__LIMIT__','2')
with tempfile.TemporaryDirectory(prefix='whiteboard-extension-probe-') as directory:
 base=Path(directory);extension=base/'extension';extension.mkdir()
 (extension/'manifest.json').write_text(json.dumps({'manifest_version':3,'name':'WhiteBoard isolated feasibility probe','version':'0.0.1','permissions':['storage'],'host_permissions':['https://school.example/*'],'background':{'service_worker':'worker.js'},'web_accessible_resources':[{'resources':['index.html','app.js','app.css','logo.png','adapter.js'],'matches':['https://school.example/*']}],'content_scripts':[{'matches':['https://school.example/*'],'js':['content.js'],'run_at':'document_idle'}]}))
 for name in ('index.html','app.js','app.css','logo.png'): shutil.copyfile(root/'static'/name,extension/name)
 html=(extension/'index.html').read_text(encoding='utf8').replace('<script src="app.js','<script src="adapter.js"></script><script src="app.js')
 (extension/'index.html').write_text(html,encoding='utf8')
 fixture=(root/'tools/verify_navigation.py').read_text(encoding='utf8').split('page.add_init_script(r'+chr(39)*3,1)[1].split(chr(39)*3+')',1)[0]
 fixture=fixture.replace('window.signed=false','window.signed=true')
 (extension/'adapter.js').write_text(fixture,encoding='utf8')
 (extension/'worker.js').write_text('''chrome.runtime.onMessage.addListener((message,sender,reply)=>{if(message.type!=='probe'||!sender.tab||new URL(sender.url).origin!=='https://school.example')return;chrome.storage.local.set({result:message.result}).then(()=>reply({ok:true}));return true;});''')
 (extension/'content.js').write_text(source+''';(async()=>{for(let i=0;!window.wbprobe&&i<100;i++)await new Promise(r=>setTimeout(r,20));const rows=window.wbprobe;const response=await chrome.runtime.sendMessage({type:'probe',result:{status:rows[0].status,authenticated:JSON.parse(rows[0].text).id==='fixture'}});const host=document.createElement('div');host.id='wb-probe';const shadow=host.attachShadow({mode:'open'});const label=document.createElement('button');label.textContent='WhiteBoard search';shadow.append(label);document.body.append(host);const frame=document.createElement('iframe');frame.id='wb-ui';frame.src=chrome.runtime.getURL('index.html');frame.style.cssText='width:100%;height:700px';document.body.append(frame);host.dataset.result=JSON.stringify({authenticated:JSON.parse(rows[0].text).id==='fixture',bridge:response.ok,httpOnlyHidden:!document.cookie.includes('session=')});})();''')
 with sync_playwright() as p:
  context=p.chromium.launch_persistent_context(str(base/'profile'),channel='chromium',headless=True,args=[f'--disable-extensions-except={extension}',f'--load-extension={extension}'])
  context.add_cookies([{'name':'session','value':'synthetic-session','domain':'school.example','path':'/','httpOnly':True,'secure':True},{'name':'XSRF-TOKEN','value':'synthetic-xsrf','domain':'school.example','path':'/','secure':True}])
  requests=[]
  def route(r):
   if '/learn/api/' in r.request.url:
    headers=r.request.all_headers();requests.append({'session_sent':'session=synthetic-session' in headers.get('cookie',''),'xsrf_sent':headers.get('x-blackboard-xsrf')=='synthetic-xsrf'})
    r.fulfill(content_type='application/json',body='{"id":"fixture"}')
   else:r.fulfill(content_type='text/html',headers={'Content-Security-Policy':"default-src 'self'; script-src 'self'; frame-src 'self'; style-src 'self' 'unsafe-inline'"},body='<html><head><title>School</title></head><body><h1>Original Blackboard fixture</h1><button id="submit">Original submission</button></body></html>')
  context.route('https://school.example/**',route)
  page=context.new_page();page.goto('https://school.example/webapps/portal/');page.locator('#wb-probe').wait_for(timeout=15000)
  result=json.loads(page.locator('#wb-probe').get_attribute('data-result'))
  result.update(requests=requests,page_cannot_read_isolated_fetch=page.evaluate('typeof window.wbprobe')=='undefined',native_page_preserved=page.locator('#submit').is_visible(),shadow_ui=page.get_by_role('button',name='WhiteBoard search').is_visible())
  frame=page.frame_locator('#wb-ui');frame.locator('#shell').wait_for(timeout=15000)
  frame.locator('nav [data-go="/contents"]').click();frame.locator('#contents-search').fill('Practice.pdf');frame.locator('[data-row-id=pdf]').wait_for()
  result['existing_ui_extension_iframe']=True;result['existing_ui_search']=True;result['synthetic_strict_page_csp']=True
  workers=context.service_workers;result['worker_stored_result']=workers[0].evaluate('chrome.storage.local.get("result")')['result']
  context.close()
  assert result['authenticated'] and result['bridge'] and result['httpOnlyHidden'] and result['page_cannot_read_isolated_fetch'] and result['native_page_preserved'] and result['shadow_ui'] and requests==[{'session_sent':True,'xsrf_sent':True}],result
  (root/'build').mkdir(exist_ok=True)
  (root/'build/extension-feasibility-result.json').write_text(json.dumps(result,indent=2))
  print(json.dumps(result,indent=2))
