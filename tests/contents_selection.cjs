const fs = require('fs'), vm = require('vm'), assert = require('assert');
const c = vm.createContext({window:{}, document:{}, location:{hash:''}, console, setTimeout, clearTimeout, Date});
vm.runInContext(fs.readFileSync('static/app.js', 'utf8').replace(/boot\(\);/, ''), c);
const run = code => vm.runInContext(code, c);
run(`
state={courses:[{id:'a',name:'Alpha course'},{id:'z',name:'Zulu course'}],content_nodes:[
  {id:'folder',name:'Unit',course_id:'a',kind:'folder'},
  {id:'empty',name:'Empty',course_id:'a',parent_id:'folder',kind:'folder'},
  {id:'one',name:'Zebra.pdf',course_id:'a',parent_id:'folder',kind:'file',extension:'pdf',date_ts:30},
  {id:'two',name:'Apple.docx',course_id:'z',kind:'file',extension:'docx',date_ts:10},
  {id:'three',name:'Middle.txt',course_id:'z',kind:'file',extension:'txt',date_ts:20},
  {id:'unused',name:'Unselected.pdf',course_id:'z',kind:'file'},
  {id:'assignment',name:'Essay',course_id:'a',parent_id:'folder',kind:'assignment'}]};
shownCourses=()=>[];paintPage=()=>{};
contentsOnlySelected=true;contentsSelected=new Set(['one','two','three']);
`);
let html = run('contentsBody()');
assert(html.includes('Alpha course / Unit') && html.includes('Zulu course'));
assert(!html.includes('Unselected.pdf') && !html.includes('Essay'));
for (const key of ['name','course','type','date']) assert(html.includes(`data-sort="${key}"`));
// Check actual rendered file order, in both directions, across courses.
for (const [key, ascending] of [
  ['name', ['two','three','one']], ['course', ['one','two','three']],
  ['type', ['two','one','three']], ['date', ['two','three','one']],
]) {
  for (const dir of [1, -1]) {
    run(`contentsSort={key:'${key}',dir:${dir}}`);
    html = run('contentsBody()');
    const ids = [...html.matchAll(/data-row-id="([^"]+)"/g)].map(match => match[1]).filter(id => ['one','two','three'].includes(id));
    assert.deepEqual(ids, dir === 1 ? ascending : ascending.slice().reverse(), `${key} ${dir}`);
  }
}
run(`query.contents='pdf';contentsCourseMode='include';contentsCourseIds=new Set(['a']);`);
html = run('contentsBody()');
assert(html.includes('Zebra.pdf') && !html.includes('Apple.docx'));
assert(!run('contentsSearchControls()').includes('Only this folder'));
run(`contentsCourseIds=new Set(['z'])`);
assert(run('contentsBody()').includes('No selected items match'));
run(`query.contents='';pageSize=2;contentsSort={key:'name',dir:1};pages['contents-selected']=99;`);
html = run('contentsBody()');
assert(html.includes('data-page="contents-selected:-1"'));
assert.equal(run('pages["contents-selected"]'), 1);
// Explicit empty folders stay checked. Folder deselection clears nested selections.
run(`toggleContentSelected('empty',true);toggleContentSelected('folder',true);`);
assert(run(`folderSelected(ensureContentIndex().byId.get('empty'))`));
assert(!run(`contentsSelected.has('assignment')`));
run(`pageSize=20;html=contentsBody()`);
assert(run(`html.includes('aria-label="Select Empty" checked')`));
run(`toggleContentSelected('folder',false)`);
assert(!run(`contentsFolders.has('empty') || contentsFolders.has('folder') || contentsSelected.has('one')`));
run(`toggleContentSelected('folder',true);toggleContentSelected('one',false)`);
assert(!run(`contentsFolders.has('folder')`));
// Opening a selected folder exits the list; Back restores its search and page.
run(`query.contents='Unit';pages['contents-selected']=1;revealContent('folder')`);
assert.equal(run('contentsOnlySelected'), false);
run('contentsBack()');
assert.equal(run('contentsOnlySelected'), true);
assert.equal(run('query.contents'), 'Unit');
assert.equal(run('pages["contents-selected"]'), 1);
run(`query.contents='';contentsSelected.clear();contentsFolders.clear();`);
assert(run('contentsBody()').includes('Nothing is selected.'));
console.log('Selected Contents: cross-course list, sort directions, search, pagination, folder removal and Back passed.');
