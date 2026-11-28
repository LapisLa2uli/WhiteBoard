const fs=require('fs'),vm=require('vm'),assert=require('assert');
const c=vm.createContext({window:{},document:{},location:{hash:''},console,setTimeout,clearTimeout,Date});
vm.runInContext(fs.readFileSync('static/app.js','utf8').replace(/boot\(\);/,''),c);
vm.runInContext(`
state={has_snapshot:true,assignments:[],course_pages:{},revision:1};route='/assignments';loading={message:'Loading files'};
headerWrites=0;header={set innerHTML(value){headerWrites++;}};
slot={};document.getElementById=id=>id==='topbar'?header:id==='busy-slot'?slot:{classList:{toggle(){}}};
paintChrome();loading.message='More files';paintChrome();
`,c);
assert.equal(vm.runInContext('headerWrites',c),1);
vm.runInContext(`route='/calendar';paintChrome()`,c);
assert.equal(vm.runInContext('headerWrites',c),2);
(async()=>{
 vm.runInContext(`route='/courses/c';calls=0;paintPage=()=>{};
 api=async()=>{calls++;if(calls===1)state.revision++;return {course_pages:{c:{grades:[]}}}};`,c);
 await vm.runInContext('ensureLazyCourse("c")',c);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(vm.runInContext('calls',c),2);
 assert(vm.runInContext('!!state.course_pages.c',c));
 vm.runInContext(`route='/contents';calls=0;paintContentsRoot=()=>{};
 api=async()=>{calls++;if(calls===1)state.revision++;return {content_loaded:true,content_nodes:[]}};`,c);
 await vm.runInContext('ensureLazyContent()',c);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(vm.runInContext('calls',c),2);
 assert(vm.runInContext('state.content_loaded',c));
 console.log('Loading navigation: stable buttons and lazy-page revision retries passed.');
})().catch(e=>{console.error(e);process.exitCode=1});
