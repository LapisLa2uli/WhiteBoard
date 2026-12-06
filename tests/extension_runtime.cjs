/* Regression checks for MV3 message boundaries and refresh lifecycle. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {webcrypto} = require('node:crypto');
const origin = 'https://school.example';
const files = ['config','core','crawler','content','background','adapter','extension-ui'];
for (const name of files) new vm.Script(fs.readFileSync(`extension/${name}.js`, 'utf8'));

async function main() {
  const stored = {}, opened = [], forwarded = [];
  const chrome = {
    runtime: {id:'fixture', getURL:path=>`chrome-extension://fixture/${path}`, onMessage:{addListener(){}}},
    storage: {session: {
      get:async key=>({[key]:stored[key]}), set:async value=>Object.assign(stored,value),
      remove:async key=>{delete stored[key];},
    }},
    tabs: {
      create:async value=>{opened.push(value);return {id:42};},
      update:async (id,value)=>{assert.equal(stored['native:'+id],true);opened.push(value);},
      sendMessage:async (id,value)=>{forwarded.push(value);return {ok:true};},
      onRemoved:{addListener(){}},
    }, action:{onClicked:{addListener(){}}},
  };
  const worker = vm.createContext({chrome, URL, WB_CONFIG:{origin}, importScripts(){}});
  vm.runInContext(fs.readFileSync('extension/background.js','utf8'),worker);
  const school = {id:'fixture',tab:{id:1,url:origin+'/'},url:origin+'/',frameId:0};
  const ui = {...school,frameId:1,url:'chrome-extension://fixture/ui/index.html'};
  await worker.dispatch({type:'ui',path:'/api/state',body:{}},ui);
  assert.equal(forwarded.length,1);
  for (const sender of [{...ui,id:'other'}, {...ui,url:origin+'/'}, {...ui,frameId:0}, {...ui,tab:{id:1,url:'https://evil.example'}}])
    await assert.rejects(worker.dispatch({type:'ui',path:'/api/state',body:{}},sender));
  await assert.rejects(worker.dispatch({type:'ui',path:'/api/arbitrary',body:{}},ui));
  await assert.rejects(worker.dispatch({type:'load',user:'victim'},ui));
  await assert.rejects(worker.dispatch({type:'save',user:'a',value:{user:'b',origin}},school));
  for(const url of ['javascript:alert(1)','file:///secret','https://user:password@school.example','https://school.example/\nsecret'])
    await assert.rejects(worker.dispatch({type:'open',url},school));
  const url=origin+'/webapps/assignment/uploadAssignment?course_id=_1_1&content_id=_2_1#attempt';
  await worker.dispatch({type:'open',url},school);
  assert.equal(opened[1].url,url);
  assert.equal((await worker.dispatch({type:'lease',user:'a'},school)).acquired,true);
  await worker.dispatch({type:'release',user:'a'},school);

  const context=vm.createContext({URL,URLSearchParams,performance,crypto:webcrypto,structuredClone,AbortController,setTimeout,clearTimeout,WB_CONFIG:{version:'test'}});
  vm.runInContext(fs.readFileSync('extension/core.js','utf8'),context);
  vm.runInContext(fs.readFileSync('extension/crawler.js','utf8'),context);
  const Engine=context.WBCrawler, core=context.WBCore;
  assert.equal(core.safeURL('javascript:alert(1)',origin),'');
  assert.equal(core.safeURL('/rubric.pdf#page=2',origin),origin+'/rubric.pdf#page=2');
  assert.equal(core.revision({title:'no revision'}),null);
  const calls=[];let finish;
  const engine=new Engine(origin,async message=>{calls.push(message.type);return {acquired:true};});
  engine.user='a';engine.identity=async()=>({id:'a'});
  engine.run=()=>new Promise(resolve=>{finish=resolve;});
  const [a,b]=await Promise.all([engine.refresh(),engine.refresh()]);
  assert.equal(a.id,b.id);assert.equal(calls.filter(c=>c==='lease').length,1);
  engine.cancel();assert.throws(()=>engine.check());finish();await engine.running;
  assert.doesNotThrow(()=>engine.check());
  engine.cancel();assert.doesNotThrow(()=>engine.check()); // Idle cancel must not poison settings/session requests.
  await engine.action('/api/settings',{course_color:{id:'math',color:'#abcdef'}});
  assert.equal(engine.settings.course_colors.math,'#abcdef');
  engine.model.courses=[{id:'math'}];
  await engine.action('/api/settings',{add_custom_filter:{name:'Current',course_ids:['math','unknown']}});
  assert.equal(engine.settings.custom_filters[0].course_ids.length,1);
  await engine.action('/api/assignments',{action:'submitted',ids:['essay']});
  await engine.action('/api/assignments',{action:'unsubmit',ids:['essay']});
  assert.equal(engine.settings.marked.length,0);
  engine.identity=async()=>({id:'b'});engine.model.nodes=[{name:'private'}];
  await assert.rejects(engine.verify(),e=>e.auth===true);
  assert.equal(engine.model.nodes.length,0);assert.equal(engine.job.auth_required,true);
  const auth=new Engine(origin,async()=>{});let scheduled=0;
  await assert.rejects(auth.parallel([1,2,3,4,5],async()=>{scheduled++;const error=Error('expired');error.auth=true;throw error;},1));
  assert.equal(scheduled,1);
  console.log('Extension sender validation, native links, account isolation, refresh mutex, cancellation and preferences passed.');
}
main().catch(error=>{console.error(error);process.exitCode=1;});
