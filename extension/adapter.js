/* Adapt the existing desktop UI's request contract to MV3 messaging. */
window.chrome ||= {};
const listeners=[];
window.chrome.webview={
  addEventListener(name,fn){if(name==='message')listeners.push(fn);},
  async postMessage(raw){
    let request;
    try {
      request=JSON.parse(raw);
      const response=await chrome.runtime.sendMessage({type:'ui',path:request.path,body:request.body || {}});
      if(!response?.ok)throw Error(response?.error || 'The Blackboard tab disconnected. Reload the page.');
      const result=response.value;
      if(result?.__wbError)throw Error(result.error);
      listeners.forEach(fn=>fn({data:{id:request.id,body:result}}));
    } catch(error){listeners.forEach(fn=>fn({data:{id:request?.id,error:error.message}}));}
  }
};
