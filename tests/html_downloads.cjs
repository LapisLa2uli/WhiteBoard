const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('src/session.py','utf8').match(/_STREAM_JS = r"""([\s\S]*?)"""/)[1];
async function run(disposition, final, body) {
 const url='https://school.example/file.html'; let cancelled=false;
 const c=vm.createContext({window:{},URL,AbortController,TextDecoder,setTimeout,btoa:s=>Buffer.from(s,'binary').toString('base64'),
 fetch:async()=>({ok:true,url:final||url,headers:{get:k=>k==='content-type'?'text/html':disposition},body:{cancel:async()=>{cancelled=true},getReader:()=>{let done=false;return {cancel:async()=>{cancelled=true},read:async()=>done?{done:true}:(done=true,{done:false,value:Buffer.from(body)})}}}})});
 vm.runInContext(source.replace('__KEY__','"r"').replace('__URL__',JSON.stringify(url)),c);
 for(let i=0;!c.window.r.done&&i<100;i++)await new Promise(r=>setTimeout(r,5));
 return {...c.window.r,cancelled};
}
(async()=>{
 let r=await run('attachment; filename="lesson.html"',null,'<html>A lesson</html>');assert.equal(r.error,'');assert.equal(r.queue.length,1);
 r=await run('', 'https://school.example/webapps/login/', '<form id="loginForm">');assert.match(r.error,/Sign in again/);assert(r.cancelled);
 r=await run('attachment',null,'<form id="loginForm"><input name="password">');assert.match(r.error,/Sign in again/);assert(r.cancelled);
 r=await run('',null,'<html>Unknown page</html>');assert.match(r.error,/web page/);assert(r.cancelled);
 console.log('HTML downloads: attachment accepted; login and unverified web pages rejected.');
})().catch(e=>{console.error(e);process.exitCode=1});
