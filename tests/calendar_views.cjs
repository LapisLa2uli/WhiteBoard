const fs = require('fs'), vm = require('vm'), assert = require('assert');
const c = vm.createContext({window:{},document:{},location:{hash:''},console,setTimeout,clearTimeout,Date});
vm.runInContext(fs.readFileSync('static/app.js','utf8').replace(/boot\(\);/,''), c);
const run = code => vm.runInContext(code, c);
run(`
state={calendar:[],assignments:[]};pageSize=100;
assignCard=item=>'<article data-event="'+item.id+'"></article>';
paintPage=paintCalendarRoot=()=>{};
const body={scrollTop:125};document.getElementById=()=>body;
function click(selector,dataset={}) {
  const target={dataset,closest:value=>value===selector?target:null};
  onClick({target});
}
function entry(id,year,month,day,hour=0,minute=0) {
  const date=new Date(year,month-1,day,hour,minute);
  return {id,title:id,ts:date.getTime()/1000,day:isoDate(date),day_label:isoDate(date),kind:'other'};
}
calendarAnchor=new Date(2026,11,9);
state.calendar=[entry('before',2026,12,6,23,59),entry('first',2026,12,7),entry('last',2026,12,13,23,59),entry('after',2026,12,14)];
`);
const ids = () => [...run('calendarBody()').matchAll(/data-event="([^"]+)"/g)].map(m => m[1]);
assert.deepEqual(ids(), ['first','last']);
const weekTitle = run('periodTitle()');
run(`click('[data-cal-mode]',{calMode:'calendar'})`);
assert(run('calendarBody()').includes('class="week-grid"'));
assert.equal(run('periodTitle()'), weekTitle);
run(`click('[data-cal-timeframe]',{calTimeframe:'month'})`);
assert(run('calendarBody()').includes('class="cal-grid"'));
assert.equal(run('calendarMode'), 'calendar');
const monthTitle = run('periodTitle()');
run(`click('[data-cal-mode]',{calMode:'list'})`);
assert.equal(run('calendarTimeframe'), 'month');
assert.equal(run('periodTitle()'), monthTitle);
assert.deepEqual(ids(), ['before','first','last','after']);
// Month boundaries include leap day and exclude next month's midnight.
run(`calendarAnchor=new Date(2028,1,20);state.calendar=[entry('before',2028,1,31,23,59),entry('first',2028,2,1),entry('leap',2028,2,29,23,59),entry('after',2028,3,1)]`);
assert.deepEqual(ids(), ['first','leap']);
run(`pages['calendar-list']=4;calendarDay='2028-02-20';click('#cal-next')`);
assert.equal(run('isoDate(calendarAnchor)'), '2028-03-01');
assert.equal(run('calendarDay'), '');
assert.equal(run('pages["calendar-list"]'), 0);
run(`click('#cal-prev')`);
assert.equal(run('isoDate(calendarAnchor)'), '2028-02-01');
run(`calendarAnchor=new Date(2026,11,30);click('[data-cal-timeframe]',{calTimeframe:'week'});click('#cal-next')`);
assert.equal(run('isoDate(calendarAnchor)'), '2027-01-06');
run(`click('#cal-prev')`);
assert.equal(run('isoDate(calendarAnchor)'), '2026-12-30');
// Overflow Back restores both choices and scroll; toolbar navigation exits the day.
run(`calendarMode='calendar';calendarTimeframe='month';click('[data-cal-day]',{calDay:'2026-12-30'});body.scrollTop=0;click('#cal-day-back')`);
assert.equal(run('calendarDay'), '');
assert.equal(run('calendarTimeframe'), 'month');
assert.equal(run('calendarMode'), 'calendar');
assert.equal(run('body.scrollTop'), 125);
run(`click('[data-cal-day]',{calDay:'2026-12-30'});click('[data-cal-timeframe]',{calTimeframe:'week'})`);
assert.equal(run('calendarDay'), '');
run(`pages['calendar-list']=3;click('#cal-today')`);
assert.equal(run('isoDate(calendarAnchor)'), run('isoDate(new Date())'));
assert.equal(run('pages["calendar-list"]'), 0);
const toolbar = run('calendarToolbar()');
assert.equal((toolbar.match(/data-cal-mode=/g)||[]).length, 2);
assert.equal((toolbar.match(/data-cal-timeframe=/g)||[]).length, 2);
assert(toolbar.includes('aria-label="View"') && toolbar.includes('aria-label="Timeframe"'));
assert(!toolbar.includes('data-cal-days'));
console.log('Calendar: independent view/timeframe, matching date ranges, leap month, navigation, overflow Back and Today passed.');
