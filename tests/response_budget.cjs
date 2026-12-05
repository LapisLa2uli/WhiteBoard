const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync('src/session.py','utf8').match(/_FETCH_JS = r"""([\s\S]*?)"""/)[1];
(async()=>{
 let reads=0,cancelled=false;
 const c=vm.createContext({window:{},document:{cookie:''},AbortController,TextDecoder,performance,setTimeout,clearTimeout,
  fetch:async()=>({url:'https://school.example/a',status:200,headers:{get:()=> 'text/html'},body:{getReader:()=>({
   read:async()=>{reads++;return {value:new Uint8Array(1024*1024),done:false};},cancel:async()=>{cancelled=true;}})}})});
 vm.runInContext(source.replace('__KEY__','"r"').replace('__URLS__','["https://school.example/a"]').replace('__LIMIT__','1').replace('__ACCEPT__','"text/html"'),c);
 for(let i=0;!c.window.r&&i<100;i++)await new Promise(r=>setTimeout(r,5));
 assert.equal(reads,17);assert(cancelled);assert.match(c.window.r[0].error,/budget/);
 console.log('Response budget: oversized streaming body cancelled before full buffering.');
})().catch(e=>{console.error(e);process.exitCode=1;});
