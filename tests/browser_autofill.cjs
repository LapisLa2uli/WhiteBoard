// Loaded by test_managed_browser.py with the production function inserted.
const assert = require('assert'), vm = require('vm');
function fixture(overrides = {}) {
  let submits = 0;
  const form = {action:'https://school.example/webapps/login/', method:'post', target:'', requestSubmit(){submits++}};
  const user = {value:'', form, dispatchEvent(){}};
  const pass = {value:'', form, type:'password', dispatchEvent(){}};
  const button = {form, hasAttribute(){return false}, click(){submits++}};
  const location = {href:form.action, origin:'https://school.example', pathname:'/webapps/login/'};
  const document = {readyState:'complete', querySelector(selector){
    if(selector.startsWith('input#user_id'))return user;
    if(selector.startsWith('input#password'))return pass;
    return button;
  }};
  const window={};window.top=window;
  const c=vm.createContext({document,location,window,URL,Event:class Event{},...overrides});
  const run=vm.runInContext('('+__LOGIN_FUNCTION__+')',c);
  return {user,pass,button,form,location,window,run,submits:()=>submits};
}
function submit(f){return f.run('https://school.example','student','test-password')}
let f=fixture();assert.equal(f.run('https://school.example','',''),'form');assert.equal(f.pass.value,'');
assert.equal(submit(f),'submitted');assert.equal(f.submits(),1);assert.equal(f.pass.value,'test-password');
f=fixture();f.location.origin='https://school.example.attacker.test';assert.equal(submit(f),'manual');assert.equal(f.pass.value,'');
f=fixture();f.form.action='https://other.example/login';assert.equal(submit(f),'manual');assert.equal(f.pass.value,'');
f=fixture();f.form.method='get';assert.equal(submit(f),'manual');assert.equal(f.pass.value,'');
f=fixture();f.form.target='_blank';assert.equal(submit(f),'manual');
f=fixture();f.button.hasAttribute=x=>x==='formaction';f.button.formAction='https://other.example/login';assert.equal(submit(f),'manual');
f=fixture();f.user.dispatchEvent=()=>{f.form.action='https://other.example/login'};assert.equal(submit(f),'manual');assert.equal(f.pass.value,'');assert.equal(f.submits(),0);
f=fixture();f.pass.value='manually-entered';assert.equal(submit(f),'manual');assert.equal(f.pass.value,'manually-entered');
f=fixture();f.user.value='someone-else';assert.equal(submit(f),'manual');assert.equal(f.pass.value,'');
f=fixture();f.location.pathname='/webapps/assignment/uploadAssignment';assert.equal(submit(f),'page');assert.equal(f.pass.value,'');
f=fixture();f.window.top={};assert.equal(submit(f),'manual');assert.equal(f.pass.value,'');
