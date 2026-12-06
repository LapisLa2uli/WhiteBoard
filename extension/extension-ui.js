/* Browser-specific chrome; the desktop renderer and page interactions are shared. */
loginView = function() {
  return `<div class="login"><div class="card"><h2>WhiteBoard for Blackboard</h2>
    <p>${escapeHtml(jobError || 'Sign in on Blackboard, then WhiteBoard will open automatically.')}</p>
    <button class="fill-btn" id="extension-native">Open Original Blackboard</button>
    <button class="outline-btn" id="extension-retry">Retry connection</button></div></div>`;
};
const desktopSettingsView = settingsView;
settingsView = function() {
  const container=document.createElement('div');container.innerHTML=desktopSettingsView();
  // Hide unavailable desktop-only capabilities, rather than display inert controls.
  for(const id of ['page-opener','google-signin']) {
    const card=container.querySelector('#'+id)?.closest('.card');
    if(card){if(card.previousElementSibling?.matches('h2'))card.previousElementSibling.remove();card.remove();}
  }
  const storage=container.querySelector('#inspect-storage')?.closest('.card');
  if(storage)storage.remove();
  const refresh=container.querySelector('#full-refresh')?.closest('.card');
  if(refresh)refresh.innerHTML=`<p>Course data is stored locally in this browser profile. Refresh reuses unchanged records; Full refresh checks all details. No school passwords are collected.</p><button class="outline-btn" id="full-refresh" ${loading?'disabled':''}>Full refresh</button><button class="outline-btn" id="extension-clear" ${loading?'disabled':''}>Clear cached course data</button><p>Native Blackboard handles submissions, tests and downloads. Google Calendar sync and folder ZIP downloads are not included in this extension preview.</p>`;
  const loadFilter=container.querySelector('#load-filter');if(loadFilter)loadFilter.closest('label').remove();
  return container.innerHTML;
};
const desktopShellFrame=shellFrame;
shellFrame=function(){const container=document.createElement('div');container.innerHTML=desktopShellFrame();container.querySelector('#load-filter')?.closest('label')?.remove();return container.innerHTML;};
const desktopContentsView=contentsView;
contentsView=function(){
  const container=document.createElement('div');container.innerHTML=desktopContentsView();
  container.querySelector('#contents-download')?.remove();
  const intro=container.querySelector('h2 + p');
  if(intro)intro.textContent='Double-click a file or use Open to view it in Blackboard. Use your browser to save it. Folder ZIP downloads are available in the desktop app.';
  return container.innerHTML;
};
const desktopSelectionSummary=contentsSelectionSummary;
contentsSelectionSummary=function(){return desktopSelectionSummary().replace('download or open','open');};
document.addEventListener('click',event=>{
  const button=event.target.closest('button');if(!button)return;
  if(button.id==='logout'||button.id==='extension-native') {
    event.stopImmediatePropagation();api('/api/native',{}).catch(showError);
  } else if(button.id==='extension-retry') {
    event.stopImmediatePropagation();location.reload();
  } else if(button.id==='extension-clear') {
    event.stopImmediatePropagation();
    if(confirm('Clear this account’s cached courses, grades and file index? Your Blackboard session and preferences will remain.'))
      api('/api/storage/clear',{}).then(()=>location.reload()).catch(showError);
  }
},true);
const desktopPaintChrome=paintChrome;
paintChrome=function(){desktopPaintChrome();const logout=document.getElementById('logout');if(logout)logout.textContent='Original Blackboard / sign out';};
async function extensionStart(){
  await boot();
  await api('/api/ready',{});
  const job=await api('/api/progress');
  if(job.busy){beginLoading('refresh',job.message);pollJob();}
  else if(!state.auth_required)refreshNow();
}
extensionStart().catch(error=>{jobError=error.message;state={has_snapshot:false};render();api('/api/ready',{}).catch(()=>{});});
