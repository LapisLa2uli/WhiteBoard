/* Mount on browsing routes only. Never remove the real Blackboard document. */
(()=>{
  if(window.top!==window||location.origin!==WB_CONFIG.origin)return;
  let root,frame,ready=false,timeout,shown=false,wanted=false,engine,originalOverflow,changed=[];
  const remote=async message=>{const result=await chrome.runtime.sendMessage(message);if(!result?.ok)throw Error(result?.error||'The extension was reloaded. Reload this Blackboard tab.');return result.value;};
  function supported(){
    const p=location.pathname;
    if(/login|logout|assessment|assignment|discussion|attempt|grade|bbcswebdav|\/learn\/api\//i.test(p))return false;
    return p==='/'||/^\/webapps\/portal\//.test(p)||p==='/ultra'||p==='/ultra/'||/^\/ultra\/(stream|course$|calendar$)/.test(p)||
      /^\/webapps\/blackboard\/(content\/listContent.jsp|execute\/(launcher|modulepage\/view))$/.test(p);
  }
  function restore(){
    shown=false;if(frame){frame.hidden=true;frame.style.display='none';}
    for(const [element,inert] of changed)element.inert=inert;changed=[];
    if(originalOverflow!==undefined)document.documentElement.style.overflow=originalOverflow;
    if(root){root.style.height='38px';root.querySelector('button').textContent='Open WhiteBoard';}
  }
  async function native(){wanted=false;engine?.cancel();restore();await remote({type:'mode-set',native:true});}
  function cover(){
    if(!frame||!ready||!wanted||!supported()||engine?.job.auth_required)return;
    if(!shown){changed=[...document.body.children].filter(e=>e!==root).map(e=>[e,e.inert]);for(const [element]of changed)element.inert=true;}
    originalOverflow??=document.documentElement.style.overflow;document.documentElement.style.overflow='hidden';
    root.style.height='100vh';frame.hidden=false;frame.style.display='block';root.querySelector('button').textContent='Original Blackboard';shown=true;
  }
  async function show(){
    if(!supported()){await remote({type:'dashboard'});return;}
    if(!engine){await start(true);return;}
    if(engine.job.auth_required){location.reload();return;}
    wanted=true;
    await remote({type:'mode-set',native:false});
    if(!frame){frame=document.createElement('iframe');frame.src=chrome.runtime.getURL('ui/index.html');frame.title='WhiteBoard dashboard';frame.hidden=true;frame.style.cssText='width:100%;height:calc(100% - 38px);border:0;background:white;display:none;';root.append(frame);
      timeout=setTimeout(()=>{if(!ready){frame.remove();frame=null;restore();root.querySelector('span').textContent='WhiteBoard could not start. Original Blackboard is available.';}},20000);
    }else cover();
  }
  function toolbar(message='WhiteBoard · browser preview'){
    if(root)return;root=document.createElement('div');root.id='whiteboard-extension-root';
    root.style.cssText='position:fixed;top:0;left:0;width:100%;height:38px;z-index:2147483647;background:#0f172a;color:#fff;font:13px system-ui;box-shadow:0 1px 8px #0003;';
    const bar=document.createElement('div');bar.style.cssText='display:flex;align-items:center;justify-content:space-between;height:38px;padding:0 12px;';
    const text=document.createElement('span');text.textContent=message;
    const button=document.createElement('button');button.type='button';button.textContent='Open WhiteBoard';button.style.cssText='border:1px solid #64748b;background:#1e293b;color:white;border-radius:6px;padding:4px 12px;font:13px system-ui;cursor:pointer';button.addEventListener('click',()=>{(shown?native():show()).catch(error=>text.textContent=error.message);});
    bar.append(text,button);root.append(bar);document.body.append(root);
  }
  let starting;
  async function start(force=false){
    if(starting)return starting;
    starting=(async()=>{
      if(!supported()&&!force)return;
      toolbar();
      const candidate=new WBCrawler(WB_CONFIG.origin,remote);
      try{await candidate.initialize();engine=candidate;const nativeOnly=await remote({type:'mode'});if((!nativeOnly||force)&&supported())await show();}
      catch(error){restore();root.querySelector('span').textContent=error.message;}
    })().finally(()=>starting=null);return starting;
  }
  chrome.runtime.onMessage.addListener((message,sender,reply)=>{
    if(sender.id!==chrome.runtime.id)return;
    if(message.type==='lease-status'){reply({busy:engine?.user===message.user&&!!(engine?.running||engine?.starting)});return;}
    if(message.type==='peer-progress'){reply(engine?.user===message.user?engine.job:null);return;}
    if(message.type==='show'){show().catch(()=>{});reply(true);return;}
    if(message.type!=='action')return;
    (async()=>{
      if(message.path==='/api/ready'){ready=true;clearTimeout(timeout);cover();return {ok:true};}
      if(message.path==='/api/native'){await native();return {ok:true};}
      if(!engine)throw Error('Sign in on Blackboard first.');
      try{return await engine.action(message.path,message.body||{});}
      catch(error){if(error.auth){wanted=false;engine.expire();restore();if(root)root.querySelector('span').textContent=error.message;if(message.path==='/api/session')return {auth_required:true,message:error.message};}throw error;}
    })().then(reply,error=>reply({__wbError:true,error:error.message}));return true;
  });
  let lastURL=location.href;
  setInterval(()=>{
    if(location.href===lastURL)return;lastURL=location.href;
    if(!supported()){engine?.cancel();restore();}else if(!shown)start().catch(()=>{});
  },1000);
  window.addEventListener('pagehide',()=>engine?.cancel());
  start().catch(()=>{});
})();
