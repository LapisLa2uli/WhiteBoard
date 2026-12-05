"""Synthetic interaction checks; Playwright required. No school login.

Use --browser chromium for Playwright's bundled browser, or chrome/msedge.
"""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
parser = argparse.ArgumentParser()
parser.add_argument('--browser', choices=['msedge', 'chrome', 'chromium'], default='msedge')
choice = parser.parse_args().browser
with sync_playwright() as p:
 b=p.chromium.launch(**({} if choice == 'chromium' else {'channel': choice}),headless=True);page=b.new_page()
 page.add_init_script(r'''window.chrome ||= {};window.calls=[];window.signed=false;
 const course={id:'c',name:'Math',fill:'#eef',ink:'#227'};
 const assignment={id:'a',assignment_id:'a',course_id:'c',course:'Math',title:'Practice',kind:'assignment',ts:Date.now()/1000+3600,status:'todo',fill:'#eef',ink:'#227',url:'https://school.example/assignment'};
 assignment.description='Read the handout.\nWrite an explanation.';assignment.details_available=true;assignment.attachments=[{name:'Rubric.pdf',url:'https://school.example/rubric.pdf'}];
 const nodes=[{id:'folder',name:'Exercises',kind:'folder',course_id:'c'},{id:'pdf',parent_id:'folder',course_id:'c',name:'Practice.pdf',kind:'file',extension:'pdf',url:'https://school.example/file',size_label:'2 KB',date:'Today',date_ts:20},{id:'doc',course_id:'art',name:'Another.docx',kind:'file',extension:'docx',url:'https://school.example/doc',size_label:'1 KB',date:'Yesterday',date_ts:10}];
 const fixture={has_snapshot:true,auth_required:false,assignments:[assignment],calendar:[assignment],home_due:[assignment],home_grades:[],courses:[course,{id:'art',name:'Art',fill:'#eef',ink:'#227'}],graded:[],pending:[],score_lines:[],course_pages:{},content_nodes:[],revision:1,content_loaded:false,files_indexed:false,partial:true,page_opener:'builtin',base_url:'https://school.example',job:{error:''}};
 const grade={id:'grade',course_id:'c',course:'Math',title:'Practice',label:'8 / 10',note:'Good explanation',url:assignment.url,open_label:'Open in Blackboard',due:'Posted today',deadline:'Due today',fill:'#eef'};
 fixture.graded=[grade,{...grade,id:'exam',title:'Exam',note:'',url:'https://school.example/webapps/bb-mygrades-BBLEARN/myGrades?course_id=c',open_label:'Open course grades'}];
 fixture.pending=[{...grade,id:'pending',title:'Pending essay',label:'Submitted',note:'',url:'https://school.example/pending'}];
 window.chrome.webview={addEventListener(_,cb){this.receive=cb},postMessage(raw){const {id,path,body}=JSON.parse(raw);window.calls.push({path,body});let result={};
 if(path==='/api/state') result=window.signed?fixture:{has_snapshot:false,base_url:'https://school.example'};
 if(path==='/api/login')window.signed=true;
 if(path==='/api/progress')result={id:'job',busy:true,stage:'deadlines',revision:1,percent:.2,message:'Loading grades and files',kind:'login'};
 if(path==='/api/content')result={content_nodes:nodes,content_loaded:true,revision:1};
 if(path==='/api/course')result={course_pages:{c:{upcoming:[assignment],grades:[]}}};
 if(path==='/api/open')result={ok:true};
 if(path==='/api/storage')result={profiles:[{id:'a'.repeat(64),current:true,categories:[{id:'course_data',label:'Saved course data',bytes:2048,updated:'2026-12-05T10:00:00Z'}]}]};
 if(path==='/api/storage/clear')result={profiles:[]};
 queueMicrotask(()=>this.receive({data:{id,body:result}}));}};
 ''')
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto((Path(__file__).resolve().parents[1] / 'static/index.html').as_uri())
 page.locator('#user').fill('demo');page.locator('#pass').fill('fixture');page.locator('#pass').press('Enter')
 page.locator('#shell').wait_for()
 assert page.evaluate("window.calls.filter(c=>c.path==='/api/login').length")==1
 print('Return submits exactly once; first deadline stage opens dashboard',flush=True)
 for route in ['/assignments','/calendar','/grades','/contents','/settings','/home']:
  page.locator('nav [data-go="'+route+'"]').click()
  page.wait_for_function('location.hash==='+repr('#'+route))
  assert page.locator('#page-body').inner_text().strip()
 print('All six primary pages navigate while job stays busy',flush=True)
 page.locator('nav [data-go="/calendar"]').click()
 page.locator('[data-cal-mode="list"]').wait_for()
 assert page.locator('[data-cal-mode]').count()==2
 assert page.locator('[data-cal-timeframe]').count()==2
 week_title=page.locator('#cal-period').inner_text()
 page.locator('[data-cal-mode="calendar"]').click()
 assert page.locator('.week-grid').is_visible()
 assert page.locator('#cal-period').inner_text()==week_title
 page.locator('[data-cal-timeframe="month"]').click()
 assert page.locator('.cal-grid').is_visible()
 month_title=page.locator('#cal-period').inner_text()
 page.locator('[data-cal-mode="list"]').click()
 assert page.locator('.cal-grid').count()==0
 assert page.locator('#cal-period').inner_text()==month_title
 assert page.locator('[data-cal-timeframe="month"]').get_attribute('aria-pressed')=='true'
 page.get_by_role('button',name='Next month',exact=True).click()
 assert page.locator('#cal-period').inner_text()!=month_title
 page.locator('#cal-today').click()
 assert page.locator('#cal-period').inner_text()==month_title
 page.locator('[data-cal-timeframe="week"]').click()
 assert page.locator('#cal-period').inner_text()==week_title
 assert page.locator('[data-cal-mode="list"]').get_attribute('aria-pressed')=='true'
 print('Calendar: all four view/timeframe combinations and period navigation passed',flush=True)
 page.locator('nav [data-go="/grades"]').click()
 page.get_by_role('button',name='Open in Blackboard: Practice',exact=True).click()
 assert page.evaluate("window.calls.filter(c=>c.path==='/api/open').at(-1).body.url")=='https://school.example/assignment'
 page.get_by_role('button',name='Open in Blackboard: Pending essay',exact=True).focus()
 page.keyboard.press('Enter')
 page.wait_for_function("window.calls.filter(c=>c.path==='/api/open').at(-1).body.url==='https://school.example/pending'")
 page.get_by_role('button',name='Open course grades: Exam',exact=True).click()
 assert '/webapps/bb-mygrades-BBLEARN/myGrades?' in page.evaluate("window.calls.filter(c=>c.path==='/api/open').at(-1).body.url")
 before_feedback=page.evaluate("window.calls.filter(c=>c.path==='/api/open').length")
 page.get_by_role('button',name='View feedback',exact=True).click()
 page.get_by_text('Good explanation',exact=True).wait_for()
 page.locator('#close-feedback').click()
 assert page.evaluate("window.calls.filter(c=>c.path==='/api/open').length")==before_feedback
 assert page.evaluate('location.hash')=='#/grades'
 print('Grades: graded/pending Blackboard links, keyboard opening, course-grades fallback and separate feedback passed',flush=True)
 page.locator('nav [data-go="/assignments"]').click()
 page.locator('article.assign[data-go="/assignments/a"]').first.click()
 page.get_by_text('Read the handout.', exact=False).wait_for()
 assert 'Read the handout.' in page.locator('#page-body').inner_text()
 page.locator('[data-open="https://school.example/rubric.pdf"]').click()
 assert page.evaluate("window.calls.filter(c=>c.path==='/api/open').at(-1).body.url")=='https://school.example/rubric.pdf'
 page.evaluate('window.calls=[]')
 print('Assignment instructions and resource opening passed during loading',flush=True)
 page.locator('nav [data-go="/settings"]').click()
 page.locator('#page-opener').wait_for()
 assert page.locator('#page-opener option').count()==2
 assert page.locator('#page-opener option[value="auto"]').count()==1
 assert page.locator('#browser-auto-signin').count()==0
 page.locator('nav [data-go="/contents"]').click();page.locator('[data-contents-mode=folder]').click()
 page.locator('#contents-search').fill('Practice.pdf')
 page.locator('[data-row-id=pdf]').wait_for()
 assert page.evaluate('state.files_indexed') is False
 page.locator('#contents-search-clear').click()
 print('Partial Contents index is searchable before completion',flush=True)
 page.locator('button[data-contents-open="course:c"]').focus();page.keyboard.press('Enter')
 assert page.evaluate('document.activeElement.dataset.contentsOpen')=='folder'
 page.keyboard.press('Space')
 page.locator('#contents-back').focus();page.keyboard.press('Enter')
 assert page.evaluate('document.activeElement.dataset.contentsOpen')=='folder'
 page.locator('[data-contents-open="folder"]').first.click()
 page.locator('[data-row-id=pdf] .name').dblclick()
 assert page.evaluate("window.calls.filter(c=>c.path==='/api/open').length")==1
 print('Folder Back and file double-click passed',flush=True)
 page.locator('[data-row-id=pdf] .name').focus();page.keyboard.press('Enter')
 assert page.evaluate("window.calls.filter(c=>c.path==='/api/open').length")==2
 print('Keyboard file activation passed',flush=True)
 page.locator('[data-select="pdf"] input').check()
 page.locator('#contents-search').fill('Another.docx')
 page.locator('[data-select="doc"] input').check()
 page.locator('#contents-view-selected').click()
 assert page.get_by_role('heading',name='Selected items (3)',exact=True).is_visible()
 assert page.locator('#contents-search').input_value()==''
 assert 'Math / Exercises' in page.locator('#contents-root').inner_text()
 for key, first, reverse in [('name','doc','pdf'),('course','doc','pdf'),('type','doc','pdf'),('date','doc','pdf')]:
  # Name is initially ascending; selecting another key starts ascending.
  if key!='name': page.locator('[data-sort="'+key+'"]').click()
  rows=page.locator('#contents-root [data-row-id="doc"], #contents-root [data-row-id="pdf"]')
  assert rows.first.get_attribute('data-row-id')==first,key
  page.locator('[data-sort="'+key+'"]').click()
  assert rows.first.get_attribute('data-row-id')==reverse,key
 page.locator('#contents-search').fill('Practice.pdf')
 page.locator('[data-row-id="doc"]').wait_for(state='detached')
 assert page.locator('#contents-view-selected').get_attribute('aria-pressed')=='true'
 page.locator('#contents-search-clear').click()
 page.locator('.name[data-reveal="folder"]').click()
 assert page.locator('#contents-view-selected').get_attribute('aria-pressed')=='false'
 page.locator('#contents-back').click()
 assert page.locator('#contents-view-selected').get_attribute('aria-pressed')=='true'
 page.locator('[data-select="folder"] input').click()
 assert page.locator('[data-row-id="pdf"]').count()==0
 assert page.locator('[data-row-id="doc"]').count()==1
 page.locator('[data-select="doc"] input').click()
 assert 'Nothing is selected.' in page.locator('#contents-root').inner_text()
 print('Selected items: cross-course selection, four sort keys, reverse order, search, folder browsing, Back and removal passed',flush=True)
 for width,height in [(800,600),(640,480),(1280,840)]:
  page.set_viewport_size({'width':width,'height':height})
  assert page.locator('nav.primary-nav').evaluate('(n)=>n.scrollWidth<=n.clientWidth+1')
  for button in page.locator('nav.primary-nav button').all():
   box=button.bounding_box(); assert box and box['x']>=0 and box['x']+box['width']<=width
  page.locator('nav [data-go="/settings"]').click()
  page.get_by_role('heading',name='Settings',exact=True).wait_for()
 print('Narrow navigation: every primary button visible at 640, 800 and 1280 pixels',flush=True)
 page.evaluate('pollGen++;loading=null;busy=false;paintPage()')
 page.locator('#inspect-storage').click()
 page.get_by_text('Current account',exact=True).click()
 assert '2.0 KB' in page.locator('#page-body').inner_text()
 page.locator('[data-clear-storage]').click()
 assert page.locator('#confirm-clear-storage').is_visible()
 page.locator('#cancel-clear-storage').click()
 assert not page.evaluate("window.calls.some(c=>c.path==='/api/storage/clear')")
 page.evaluate("loading={kind:'refresh'};state.content_health={complete:false,stats:{reused:3,incomplete_courses:1},courses:[{id:'c',name:'Math',reasons:['Blackboard denied access.']}]};route='/contents';contentsOnlySelected=false;contentsMode='tree';contentsExpanded=new Set();query.contents='';paintPage()")
 page.get_by_text('Refresh coverage needs attention',exact=True).click()
 assert 'Blackboard denied access.' in page.locator('#page-body').inner_text()
 assert page.locator('#retry-failed-courses').is_disabled()
 page.locator('[data-expand="course:c"]').focus();page.keyboard.press('Enter')
 page.locator('[data-expand="folder"]').focus();page.keyboard.press('Space')
 page.locator('[data-row-id="pdf"] .name').wait_for()
 page.locator('#contents-back').focus();page.keyboard.press('Enter')
 assert page.evaluate('document.activeElement.dataset.expand')=='folder'
 page.evaluate("contentsMode='columns';contentsPath=[];paintPage()")
 page.locator('button[data-contents-open="course:c"]').focus();page.keyboard.press('Enter')
 page.locator('button[data-contents-open="folder"]').focus();page.keyboard.press('Space')
 page.locator('[data-row-id="pdf"] .name').wait_for()
 print('Storage confirmation, course health and keyboard Tree/Columns navigation passed',flush=True)

 assert not errors,errors
 b.close()
