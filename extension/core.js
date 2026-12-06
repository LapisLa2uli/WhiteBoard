/* Browser-native normalization. Keep raw school HTML out of the privileged UI. */
globalThis.WBCore = (()=>{
  const colors=['#2563eb','#7c3aed','#059669','#c2410c','#be185d','#0e7490'];
  const pick=(obj,...keys)=>keys.map(k=>obj?.[k]).find(v=>v!==undefined&&v!==null&&v!=='');
  function rows(data){
    if(Array.isArray(data))return data;
    for(const key of ['results','items','courses','memberships','calendarItems','grades','contents','attachments'])if(Array.isArray(data?.[key]))return data[key];
    return null;
  }
  function safeURL(value,origin){
    if(typeof value!=='string'||!value.trim()||/[\x00-\x1f\\]/.test(value))return '';
    try{const url=new URL(value.replace(/^@x@embeddedfile.requesturlstub@x@/i,'/'),origin);
      return ['https:','http:'].includes(url.protocol)&&!url.username&&!url.password?url.href:'';
    }catch{return '';}
  }
  const stamp=value=>{if(!value)return 0;const n=typeof value==='number'?(value<1e12?value*1000:value):Date.parse(value);return Number.isFinite(n)?Math.floor(n/1000):0;};
  const date=ts=>ts?new Date(ts*1000).toLocaleString():'No date';
  const handler=raw=>String(typeof raw?.contentHandler==='object'?raw.contentHandler.id||'':raw?.contentHandler||'');
  const isWork=(url,type='')=>/assignment|assessment|asmt|forumlink|test-link/i.test(type)||/\/webapps\/(assignment|assessment)|\/assessment\/|\/discussionboard\//i.test(url||'');
  const revision=raw=>raw.modified?[raw.modified,raw.parentId||'',raw.created||'',!!raw.hasChildren]:null;
  function textHTML(value){
    const raw=typeof value==='object'?pick(value,'rawText','displayText','text')||'':value||'';
    const doc=new DOMParser().parseFromString(String(raw),'text/html');
    doc.querySelectorAll('script,style,template,noscript').forEach(n=>n.remove());
    doc.querySelectorAll('br,p,div,li').forEach(n=>n.append('\n'));
    return (doc.body.textContent||'').replace(/[ \t]+/g,' ').replace(/\n\s*\n/g,'\n').trim();
  }
  function resources(value,origin){
    const raw=typeof value==='object'?pick(value,'rawText','displayText','text')||'':value||'';
    const doc=new DOMParser().parseFromString(String(raw),'text/html'),seen=new Set(),found=[];
    for(const element of doc.querySelectorAll('a[href],iframe[src],embed[src],object[data],video[src],audio[src],source[src],img[src]')){
      const url=safeURL(element.getAttribute('href')||element.getAttribute('src')||element.getAttribute('data'),origin);
      if(!url||seen.has(url))continue;seen.add(url);
      found.push({url,name:(element.textContent||element.getAttribute('title')||element.getAttribute('alt')||decodeName(url)||'Embedded resource').trim()});
    }return found;
  }
  function decodeName(url){try{return decodeURIComponent(new URL(url).pathname.split('/').pop());}catch{return '';}}
  function courseList(payload){return (rows(payload)||[]).map((raw,i)=>{
    const c=raw.course||raw,id=String(pick(c,'id','courseId','uuid')||raw.courseId||'');
    return {id,name:String(pick(c,'name','displayName','courseName')||'Untitled course'),term:typeof c.term==='object'?c.term.name||'':c.term||'',instructor:typeof c.instructor==='string'?c.instructor:'',activity:stamp(pick(c,'lastAccessed','modified')),ink:colors[i%colors.length],fill:colors[i%colors.length]+'15'};
  }).filter(c=>c.id);}
  function launch(origin,cid,iid,type='',explicit=''){
    const safe=safeURL(explicit,origin);if(safe&&!/\/learn\/api\//.test(safe))return safe;
    const query=new URLSearchParams({course_id:cid,content_id:iid});
    if(/assignment/i.test(type))return origin+'/webapps/assignment/uploadAssignment?'+query;
    if(/asmt|assessment|test-link/i.test(type))return origin+'/webapps/assessment/take/launchAssessment.jsp?'+query;
    return origin+'/webapps/blackboard/content/listContent.jsp?'+query+'&mode=reset';
  }
  function explicitURL(raw){return pick(raw,'url','launchUrl','itemUrl','href')||raw.links?.find?.(l=>['alternate','launch'].includes(l.rel))?.href||'';}
  function calendar(payload,courses,origin){return (rows(payload)||[]).filter(r=>r&&typeof r==='object').map(raw=>{
    const title=String(pick(raw,'title','name','subject')||'Untitled');
    const cid=String(pick(raw,'courseId','rawCourseId','contentHandlerCourseId')||courses.find(c=>c.id===raw.calendarId||c.name.toLowerCase()===String(raw.calendarName||'').toLowerCase())?.id||raw.calendarId||'');
    const iid=String(pick(raw,'contentId','content_id','courseContentId')||raw.dynamicCalendarItemProps?.contentId||'');
    const type=handler(raw),explicit=explicitURL(raw),ts=stamp(pick(raw,'startDate','start','dueDate','endDate','date'));
    const work=isWork(explicit,type)||/assignment|assessment|test|due.?date/i.test(String(pick(raw,'type','itemType','calendarType')||''));
    return {id:String(pick(raw,'id','itemId','uuid')||cid+':'+title+':'+ts),course_id:cid,content_id:iid,title,ts,
      kind:work?'assignment':'other',classification_pending:!work&&!!cid&&!/personal|event|calendar/i.test(String(raw.type||'')),
      handler:type,url:work?launch(origin,cid,iid,type,explicit):safeURL(explicit,origin),
      status:/submitted|completed|graded/i.test(String(raw.status||''))?'submitted':'todo',description:textHTML(raw.description||raw.body),attachments:resources(raw.description||raw.body,origin)};
  });}
  function node(raw,cid,origin){
    const iid=String(raw.id||raw.contentId||''),type=handler(raw),h=typeof raw.contentHandler==='object'?raw.contentHandler:{};
    const name=String(raw.title||raw.name||h.fileName||'Untitled'),explicit=explicitURL(raw)||h.url||'';
    const folder=!!raw.hasChildren||/folder|lesson/.test(type),work=isWork(explicit,type);
    const ext=(String(h.fileName||raw.fileName||name).match(/\.([a-z0-9]{1,8})$/i)||[])[1]||'';
    let url=launch(origin,cid,iid,type,explicit),kind=work?'assignment':folder?'folder':/x-bb-file/.test(type)||h.fileName||raw.fileName?'file':'link';
    if(kind==='file'&&!safeURL(explicit,origin))url=origin+'/webapps/blackboard/execute/content/file?'+new URLSearchParams({cmd:'view',course_id:cid,content_id:iid});
    const size=Number(pick(raw,'size','sizeBytes','fileSize')??pick(h,'size','sizeBytes','fileSize'));
    return {id:cid+':'+iid,source_id:iid,course_id:cid,parent_id:raw.parentId?cid+':'+raw.parentId:'',name,kind,handler:type,extension:ext.toLowerCase(),url,
      size:Number.isFinite(size)&&size>=0?size:null,date_ts:stamp(raw.created||raw.modified),description:textHTML(raw.body),attachments:resources(raw.body,origin),due:stamp(raw.dueDate||raw.availability?.adaptiveRelease?.endDate)};
  }
  function attachment(raw,parent,origin){
    const aid=String(raw.id||''),name=String(raw.fileName||raw.name||'Attachment');
    const link=raw.links?.find?.(l=>l.rel==='download')?.href||raw.downloadUrl||raw.url||
      (aid?origin+'/learn/api/public/v1/courses/'+encodeURIComponent(parent.course_id)+'/contents/'+encodeURIComponent(parent.source_id)+'/attachments/'+encodeURIComponent(aid)+'/download':'');
    const url=safeURL(link,origin);if(!url)return null;
    const size=Number(pick(raw,'size','sizeBytes','fileSize'));
    return {id:parent.id+':attachment:'+aid+':'+name,source_id:parent.source_id,course_id:parent.course_id,parent_id:parent.kind==='folder'?parent.id:parent.parent_id,
      name,kind:'file',url,extension:(name.split('.').length>1?name.split('.').pop():'').toLowerCase(),size:Number.isFinite(size)&&size>=0?size:null,date_ts:parent.date_ts};
  }
  function grades(payload,cid,origin){return (rows(payload)||[]).filter(r=>r&&typeof r==='object').map(raw=>{
    const item=raw.item||raw.column||raw,course=String(raw.courseId||item.courseId||cid||''),score=pick(raw,'displayGrade','grade','score','text')??pick(item,'displayGrade','grade','score');
    const value=score&&typeof score==='object'?pick(score,'displayGrade','score','value'):score;
    return {id:course+':'+String(item.id||raw.id||item.title||item.name),course_id:course,title:String(pick(item,'title','name','displayName','columnName')||'Grade'),
      label:value===undefined||value===null?'Not graded':String(value),note:textHTML(raw.feedback||raw.feedbackToLearner||''),assignment_id:String(raw.contentId||item.contentId||''),
      posted:stamp(raw.posted||raw.modified||raw.lastModified),url:origin+'/webapps/bb-mygrades-BBLEARN/myGrades?course_id='+encodeURIComponent(course)};
  });}
  function htmlGrades(html,cid,origin){
    const doc=new DOMParser().parseFromString(html,'text/html'),result=[];
    doc.querySelectorAll('.hideoff,.offscreen,.sr-only,script,style').forEach(n=>n.remove());
    const seen=new Set();
    for(const row of doc.querySelectorAll('.gradableRow,.itemRow,.sortable_item_row,.graded_item_row,.gradeRow')){
      if(row.classList.contains('calculatedRow'))continue;
      const anchors=[...row.querySelectorAll('.gradable a')].filter(a=>!/^(assignment|test|quiz|discussion|journal|survey|作业|测验|讨论)$/i.test(a.textContent.trim()));
      const title=(anchors.sort((a,b)=>b.textContent.length-a.textContent.length)[0]||row.querySelector('.gradable'))?.textContent?.trim();
      if(!title||seen.has(title)||/^(total|weighted total|running total|overall grade|总分|加权总分|总计|总成绩)$/i.test(title))continue;seen.add(title);
      const feedback=[...row.querySelectorAll('.feedback,.comments,.comment,.instructorcomment,.gradecomment,.itemcomments,.usercomment')].map(n=>{const text=n.textContent.trim();n.remove();return text;}).filter(Boolean).join('\n');
      const scores=[...row.querySelectorAll('.grade')].map(n=>(n.textContent.trim()||n.querySelector('img')?.getAttribute('alt')||'').replace(/^(grade|成绩)\s*[:：]?\s*/i,'')).filter(Boolean);
      let score=scores.find(s=>/^\d+(\.\d+)?(\s*\/\s*\d+(\.\d+)?)?$/.test(s))||scores.at(-1)||'Not graded';
      if(/needs\s*grading|submitted|已提交|需要评分|待评分|待批改/i.test(score))score='Submitted';
      if(/^[-—]+$|^(n\/a|none|未提交|未评分)$/i.test(score))score='Not graded';
      const possible=(row.querySelector('.pointsPossible')?.textContent||'').match(/\d+(?:\.\d+)?/)?.[0];
      const numeric=/^\d+(\.\d+)?$/.test(score);
      result.push({id:cid+':'+title,course_id:cid,title,label:score+(possible&&numeric?' / '+possible:''),note:feedback,
        posted:stamp(row.querySelector('.lastActivityDate')?.textContent),url:safeURL(row.querySelector('.gradable a')?.getAttribute('href'),origin)||origin+'/webapps/bb-mygrades-BBLEARN/myGrades?course_id='+encodeURIComponent(cid)});
    }return result;
  }
  function classify(deadlines,nodes){return deadlines.map(raw=>{
    const matches=nodes.filter(n=>n.course_id===raw.course_id&&(raw.content_id?n.source_id===raw.content_id:n.name.toLowerCase()===raw.title.toLowerCase()));
    const work=matches.find(n=>n.kind==='assignment');
    if(work)return {...raw,kind:'assignment',classification_pending:false,content_id:work.source_id,handler:work.handler,url:work.url,description:work.description||raw.description,attachments:work.attachments||raw.attachments};
    if(matches.length&&raw.classification_pending)return {...raw,classification_pending:false};
    return raw;
  });}
  function presentation(model,settings,job,origin){
    const now=Date.now()/1000,courses=(model.courses||[]).map(c=>({...c,ink:settings.course_colors?.[c.id]||c.ink,fill:(settings.course_colors?.[c.id]||c.ink)+'15',custom:!!settings.course_colors?.[c.id]}));
    const byId=new Map(courses.map(c=>[c.id,c])),marked=new Set(settings.marked||[]),ignored=new Set(settings.ignored||[]);
    const palette={overdue:'#9f1239',today:'#ea580c',soon:'#eab308',week:'#22c55e',later:'#2563eb',...settings.deadline_colors};
    const decorate=row=>{
      const c=byId.get(row.course_id)||{},d=row.ts?new Date(row.ts*1000):null,days=(row.ts-now)/86400;
      const grade=(model.grades||[]).find(g=>g.course_id===row.course_id&&(g.assignment_id&&g.assignment_id===row.content_id||g.title.toLowerCase()===row.title.toLowerCase()));
      const confirmed=row.kind==='assignment'&&grade&&!/^(not graded|in progress|[-—]+|n\/a|未提交|未评分|)$/i.test(grade.label);
      const base=confirmed?'submitted':row.status||'todo',manual=marked.has(row.id),status=manual?'submitted':base;
      return {...row,course:c.name||'',fill:c.fill||'#f1f5f9',ink:c.ink||'#2563eb',border:palette[days<0?'overdue':days<1?'today':days<3?'soon':days<7?'week':'later'],
        when:date(row.ts),when_date:d?d.toLocaleDateString():'No date',day:d?`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`:'',
        day_label:d?d.toLocaleDateString(undefined,{weekday:'long',month:'long',day:'numeric'}):'',iso:d?d.toISOString():'',time:d?d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'}):'',all_day:d?d.getHours()===0&&d.getMinutes()===0:false,
        assignment_id:row.kind==='assignment'?row.id:'',status,base_status:base,manual,ignored:ignored.has(row.id),finished:status==='submitted',countdown:'',submitted_ts:0,details_available:!!row.description||!!row.attachments?.length};
    };
    const calendar=classify(model.deadlines||[],model.nodes||[]).map(decorate),assignments=calendar.filter(r=>r.kind==='assignment');
    const grades=(model.grades||[]).map(g=>{
      const c=byId.get(g.course_id)||{},a=assignments.find(a=>a.course_id===g.course_id&&(a.content_id===g.assignment_id&&g.assignment_id||a.title.toLowerCase()===g.title.toLowerCase()));
      return {...g,course:c.name||'',fill:c.fill,ink:c.ink,url:a?.url||g.url,open_label:a?'Open in Blackboard':'Open course grades',deadline_ts:a?.ts||0,deadline:a?.ts?'Due '+date(a.ts):'Deadline unavailable',due:g.posted?'Posted '+date(g.posted):'Posted date unavailable'};
    });
    const graded=grades.filter(g=>!/^not graded|submitted|needs grading|in progress|^—$|^-$|^$/i.test(g.label)),pending=grades.filter(g=>!graded.includes(g));
    const nodes=(model.nodes||[]).map(n=>({...n,type_label:n.kind==='assignment'?'Assignment link':n.kind==='link'?'Page link':'',size_label:n.kind!=='file'||n.size==null?'—':n.size<1024?n.size+' B':n.size<1024**2?(n.size/1024).toFixed(1)+' KB':(n.size/1024**2).toFixed(1)+' MB',size_title:n.size==null?'Size unavailable from Blackboard':n.size.toLocaleString()+' bytes',date:n.date_ts?new Date(n.date_ts*1000).toLocaleDateString():'—'}));
    const coursePages=Object.fromEntries(courses.map(c=>[c.id,{percent:null,fraction:'',upcoming:calendar.filter(d=>d.course_id===c.id&&!d.finished&&!d.ignored&&d.ts>now&&d.ts<now+21*86400),grades:grades.filter(g=>g.course_id===c.id).map(g=>({...g,due:g.deadline}))}]));
    const failed=Object.entries(model.cache||{}).filter(([,v])=>v.complete===false).map(([id,v])=>({id,name:byId.get(id)?.name||id,reasons:v.reasons||['Course could not be verified.']}));
    return {extension:true,user_name:model.user_name||'',username:model.username||'',base_url:origin,has_snapshot:!!model.user,auth_required:false,fetched_at:model.fetched_at?date(model.fetched_at):'Not yet refreshed',
      ...settings,page_size:settings.list_page_size||10,ui_font:settings.ui_font||'system',page_opener:'auto',offline:false,inactivity:settings.inactivity||'all',custom_filters:settings.custom_filters||[],active_custom_filter:settings.active_custom_filter||'',favorite_courses:settings.favorite_courses||[],contents_view_mode:settings.contents_view_mode||'tree',assignment_history:settings.assignment_history||'off',
      courses,assignments,calendar,graded,pending,home_due:calendar.filter(d=>!d.finished&&!d.ignored&&(!d.ts||d.ts<now+7*86400)&&(d.kind!=='other'||d.ts>now||d.classification_pending)),home_grades:graded.slice(0,5),score_lines:[],course_pages:coursePages,content_nodes:nodes,content_count:nodes.length,content_loaded:true,files_indexed:!!model.files_indexed,partial:job.busy||failed.length>0,revision:job.revision||0,
      content_health:{complete:!!model.files_indexed&&!failed.length,stats:{...model.stats,incomplete_courses:failed.length,unknown_sizes:nodes.filter(n=>n.kind==='file'&&n.size==null).length},courses:failed},content_notice:job.busy?'Saved links remain available while Blackboard is checked for changes.':failed.length?'Some course sections could not be verified. Saved files were retained.':'',
      errors:model.errors||{},deadline_colors:palette,google:{signed_in:false,sync_enabled:false,status:''},build:{version:WB_CONFIG.version,revision:'extension-preview',platform:'Chrome extension'},job};
  }
  return {pick,rows,safeURL,stamp,date,handler,isWork,revision,textHTML,resources,courseList,launch,calendar,node,attachment,grades,htmlGrades,classify,presentation};
})();
if(typeof module!=='undefined')module.exports=WBCore;
