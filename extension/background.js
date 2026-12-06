/* Only extension frames may dispatch UI actions; only the school content script
   may access cached account data. Never bridge arbitrary page postMessages. */
importScripts('config.js');
const ORIGIN = WB_CONFIG.origin;
const UI = chrome.runtime.getURL('ui/index.html');
const UI_ROUTES = new Set(['/api/state','/api/session','/api/progress','/api/refresh','/api/cancel',
  '/api/content','/api/course','/api/settings','/api/assignments','/api/open','/api/storage',
  '/api/storage/clear','/api/native','/api/ready','/api/download','/api/download/cancel']);
let dbPromise;
function database() {
  return dbPromise ||= new Promise((resolve,reject) => {
    const request = indexedDB.open('whiteboard',1);
    request.onupgradeneeded = () => request.result.createObjectStore('accounts');
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(Error('Could not open extension storage.'));
  });
}
async function record(action, key, value) {
  const db = await database();
  return new Promise((resolve,reject) => {
    const tx = db.transaction('accounts',action === 'get' ? 'readonly' : 'readwrite');
    const store = tx.objectStore('accounts');
    const request = action === 'get' ? store.get(key) : action === 'put' ? store.put(value,key) : store.delete(key);
    tx.oncomplete = () => resolve(request.result ?? null);
    tx.onerror = () => reject(Error('Could not save extension data.'));
    tx.onabort = tx.onerror;
  });
}
function school(sender) {
  try {return sender.id === chrome.runtime.id && sender.tab && sender.frameId === 0 && new URL(sender.url).origin === ORIGIN;}
  catch {return false;}
}
function ui(sender) {
  try {return sender.id === chrome.runtime.id && sender.tab && sender.frameId > 0 && sender.url.split(/[?#]/)[0] === UI && new URL(sender.tab.url).origin === ORIGIN;}
  catch {return false;}
}
function keyFor(user) {
  if (typeof user !== 'string' || !user || user.length > 512) throw Error('Invalid account.');
  return ORIGIN + '\n' + user;
}
let queue = Promise.resolve();
function serialize(fn) {const next = queue.then(fn,fn);queue = next.catch(()=>{});return next;}
async function dispatch(message,sender) {
  if (!message || JSON.stringify(message).length > 40 * 1024 * 1024) throw Error('Invalid message size.');
  if (message.type === 'ui' && ui(sender)) {
    if (!UI_ROUTES.has(message.path) || !message.body || typeof message.body !== 'object' || Array.isArray(message.body) || JSON.stringify(message.body).length > 1024 * 1024) throw Error('Invalid action.');
    return chrome.tabs.sendMessage(sender.tab.id, {type:'action',path:message.path,body:message.body}, {frameId:0});
  }
  if (!school(sender)) throw Error('This action requires the school page.');
  if (message.type === 'dashboard') {await chrome.tabs.create({url:ORIGIN+'/webapps/portal/execute/tabs/tabAction?tab_tab_group_id=_1_1'});return {ok:true};}
  if (message.type === 'load') return record('get',keyFor(message.user));
  if (message.type === 'save') {
    if (message.value?.user !== message.user || message.value?.origin !== ORIGIN) throw Error('Account mismatch.');
    return serialize(async()=>{
      const key=keyFor(message.user),previous=await record('get',key),next=message.value;
      // A preference edit in a second tab must not replace the owner's crawl.
      if(message.settingsOnly&&previous){next.model=previous.model;}
      if(previous&&(previous.settingsUpdated||0)>(next.settingsUpdated||0)){
        next.settings=previous.settings;next.settingsUpdated=previous.settingsUpdated;
      }
      await record('put',key,next);
      return {settings:next.settings,settingsUpdated:next.settingsUpdated||0};
    });
  }
  if (message.type === 'clear') return record('delete',keyFor(message.user));
  if (message.type === 'open') {
    const url = new URL(message.url);
    if (!['https:','http:'].includes(url.protocol) || url.username || url.password || /[\x00-\x1f\\]/.test(message.url)) throw Error('Invalid link.');
    // Register the native-only tab BEFORE navigating so its content script cannot
    // replace the destination. Keep the exact URL and fragment intact.
    const tab = await chrome.tabs.create({url:'about:blank',active:true});
    await chrome.storage.session.set({['native:'+tab.id]:true});
    await chrome.tabs.update(tab.id,{url:url.href});
    return {ok:true};
  }
  if (message.type === 'mode') return (await chrome.storage.session.get('native:'+sender.tab.id))['native:'+sender.tab.id] || false;
  if (message.type === 'mode-set') {await chrome.storage.session.set({['native:'+sender.tab.id]:!!message.native});return true;}
  if (message.type === 'lease' || message.type === 'release') return serialize(async()=>{
    const key='lease:'+keyFor(message.user), saved=(await chrome.storage.session.get(key))[key];
    if (message.type === 'release') {
      if (saved?.tab === sender.tab.id) await chrome.storage.session.remove(key);
      return true;
    }
    if (saved && saved.tab !== sender.tab.id) {
      try {
        const status=await chrome.tabs.sendMessage(saved.tab,{type:'lease-status',user:message.user},{frameId:0});
        if (status?.busy) return {acquired:false,tab:saved.tab};
      } catch { /* The old document was closed or navigated; resume from disk. */ }
    }
    await chrome.storage.session.set({[key]:{tab:sender.tab.id}});
    return {acquired:true};
  });
  if (message.type === 'peer-progress') {
    const key='lease:'+keyFor(message.user), saved=(await chrome.storage.session.get(key))[key];
    if (saved?.tab && saved.tab !== sender.tab.id) {
      try {return await chrome.tabs.sendMessage(saved.tab,{type:'peer-progress',user:message.user},{frameId:0});} catch {}
    }
    return null;
  }
  throw Error('Unknown extension action.');
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  dispatch(message,sender).then(value=>reply({ok:true,value}),error=>reply({ok:false,error:error.message || 'Extension action failed.'}));
  return true;
});
chrome.tabs.onRemoved.addListener(tabId=>chrome.storage.session.remove('native:'+tabId));
chrome.action.onClicked.addListener(async tab=>{
  try {
    if (new URL(tab.url).origin === ORIGIN) {await chrome.tabs.sendMessage(tab.id,{type:'show'},{frameId:0});return;}
  } catch {}
  await chrome.tabs.create({url:ORIGIN+'/webapps/portal/execute/tabs/tabAction?tab_tab_group_id=_1_1'});
});
