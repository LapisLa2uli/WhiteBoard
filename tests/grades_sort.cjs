const fs=require('fs'),vm=require('vm'),assert=require('assert');
const c=vm.createContext({window:{},document:{},location:{hash:''},console,setTimeout,clearTimeout,Date});
vm.runInContext(fs.readFileSync('static/app.js','utf8').replace(/boot\(\);/,''),c);
vm.runInContext(`
state={courses:[],graded:[
{id:'z',title:'Zulu',course:'Alpha',course_id:'a',deadline_ts:20},
{id:'a',title:'Alpha',course:'Zulu',course_id:'z',deadline_ts:10},
{id:'u',title:'Undated',course:'Beta',course_id:'b',deadline_ts:0}
],pending:[]};
state.pending=state.graded.map(g=>({...g,id:'pending-'+g.id}));
inActiveFilter=(id)=>id!=='hidden';
shownCourses=()=>[];
`,c);
for(const [sort,expected] of [
 ['name-asc','a,u,z'],['name-desc','z,u,a'],
 ['course-asc','z,u,a'],['course-desc','a,u,z'],
 ['deadline-desc','z,a,u'],['deadline-asc','a,z,u']
]){
 vm.runInContext(`gradesSort=${JSON.stringify(sort)}`,c);
 assert.equal(vm.runInContext('sortGrades(state.graded).map(g=>g.id).join(",")',c),expected);
 assert.equal(vm.runInContext('state.graded.map(g=>g.id).join(",")',c),'z,a,u');
 const html=vm.runInContext('gradesLists()',c);
 assert.equal((html.match(/class="grade-course"/g)||[]).length,3);
 assert(html.includes('data-folder="grades-a-graded"'));
 assert(html.includes('data-folder="grades-z-pending"'));
 assert(vm.runInContext('gradesView()',c).includes('value="'+sort+'" selected'));
}
vm.runInContext(`state.graded.push({id:'h',title:'Hidden',course_id:'hidden'});query.grades='Alpha';`,c);
let html=vm.runInContext('gradesLists()',c);
assert(!html.includes('Undated')&&!html.includes('Hidden'));
assert(html.includes('Alpha')&&html.includes('Zulu'));
vm.runInContext(`
query.grades=''; pageSize=1; pages.graded=2;pages.pending=2;
route='/grades'; listRoot={innerHTML:''}; document.getElementById=()=>listRoot;
onChange({target:{id:'grades-sort',value:'deadline-desc'}});
`,c);
assert.equal(vm.runInContext('pages.graded',c),0);
assert.equal(vm.runInContext('pages.pending',c),0);
html=vm.runInContext('listRoot.innerHTML',c);
assert(html.includes('Zulu</strong>')&&html.includes('Undated</strong>'));
assert(html.indexOf('<h3>Alpha</h3>')<html.indexOf('<h3>Zulu</h3>'));
assert(vm.runInContext('gradeCard({course_id:"a",title:"Essay",due:"Posted 8 Oct",deadline:"Due 1 Oct"})',c).includes('Due 1 Oct'));
console.log('Grades regression: six sort orders, missing deadlines, filters, pagination, and date labels passed.');

html=vm.runInContext(`gradeCard({id:'grade',course_id:'a',title:'Essay <one>',url:'https://school.example/work?a=1&b=2',note:'Feedback'})`,c);
assert(html.includes('data-open="https://school.example/work?a=1&amp;b=2"'));
assert(html.includes('data-title="Essay &lt;one&gt;"'));
assert(html.includes('Open in Blackboard') && html.includes('data-feedback="grade"'));
assert(!html.includes('data-id="grade"'), 'Grade IDs must not be interpreted as assignment IDs');
assert(vm.runInContext(`gradeCard({url:'https://school.example/grades',open_label:'Open course grades'})`,c).includes('Open course grades'));
assert(!vm.runInContext(`gradeCard({title:'No URL'})`,c).includes('data-open='));

vm.runInContext(`state.graded=[{id:'one',title:'First',course_id:'a',course:'Alpha',deadline_ts:1},{id:'two',title:'Second',course_id:'a',course:'Alpha',deadline_ts:2}];state.pending=[];pageSize=10;gradesSort='deadline-desc';`,c);
html=vm.runInContext('gradesLists()',c);
assert(html.indexOf('Second</strong>')<html.indexOf('First</strong>'));
vm.runInContext("gradesSort='deadline-asc'",c);
html=vm.runInContext('gradesLists()',c);
assert(html.indexOf('First</strong>')<html.indexOf('Second</strong>'));
