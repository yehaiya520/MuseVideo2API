'use strict';
let updating=false,tabName='studio';
const tabs=$('mainTabs');
const glyphs={
 studio:"M3 5h12v14H3z M15 10l6-4v12l-6-4 M7 9h4",
 chat:"M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4V6a2 2 0 0 1 2-2M8 9h8M8 13h5",
 tasks:"M8 3h9l3 3v14H4V3h4 M8 9h8 M8 13h8 M8 17h4",
 media:"M3 4h18v16H3z M3 17l6-6 5 5 3-3 4 4 M15 9h1",
 pool:"M3 20v-2a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v2M13 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M16 4a3 3 0 0 1 0 6 M18 14q4 1 3 6",
 cookie:"M4 16v4h16v-4M12 15V3M7 8l5-5 5 5",
 docs:"M3 5q5-2 9 1 4-3 9-1v15q-5-2-9 1-4-3-9-1zM12 6v15",
 settings:"M3 6h5m4 0h9M3 12h10m4 0h4M3 18h4m4 0h10M12 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0M17 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0M11 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0"
};
for(const b of tabs.children){
 const name=b.dataset.t;
 b.title=b.textContent;b.setAttribute('aria-label',b.title);
 b.innerHTML='<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+glyphs[name]+'"/></svg><span>'+b.title+'</span>';
}
function navOpen(on){
 document.body.classList.toggle('navOpen',on);
 $('navToggle').setAttribute('aria-expanded',String(on));$('navShade').hidden=!on;
}
$('navToggle').onclick=()=>navOpen(!document.body.classList.contains('navOpen'));
$('navShade').onclick=()=>navOpen(false);
document.addEventListener('keydown',e=>{if(e.key==='Escape')navOpen(false)});
window.matchMedia('(max-width:850px)').addEventListener('change',()=>navOpen(false));
tabs.onclick=e=>{const b=e.target.closest('button[data-t]');if(b){navOpen(false);goTab(b.dataset.t)}};
$('mvLive').onclick=()=>{goTab('studio');$('mvScreen').scrollIntoView({block:'center'})};

$('mvOnline').onclick=()=>goTab('pool');
const api=window.mvAPI;
const apiRoot=location.origin+'/v1';
const post=(path,data={},method='POST')=>api(path,{method,body:JSON.stringify(data)});
const copy=async value=>{await navigator.clipboard.writeText(value);toast('已复制')};
const stamp=s=>s?new Date(s*1000).toLocaleString('zh-CN',{hour12:false}):'—';
function make(tag,text='',css=''){
 const el=document.createElement(tag);el.textContent=text;el.className=css;return el
}
function bind(el,action){
 el.onclick=async event=>{
  event.preventDefault();
  if(el.disabled)return;
  el.disabled=true;
  try{await action()}catch(e){toast(e.message)}finally{el.disabled=false}
 };
 return el
}
const control=(label,action)=>bind(make('button',label),action);
const note=t=>{$('feedback').textContent=t};
let jobs=[],people=[],works=[],epoch=0;
const runState={completed:'已完成',cancelled:'已取消',failed:'失败',queued:'等待账号',error:'失败'};
function row(title,subtitle){
 const panel=make('article','','card'),top=make('div','','row'),text=make('div'),tools=make('div','','actions');
 text.append(make('strong',title),make('small',subtitle));top.append(text,tools);panel.append(top);return {panel,tools}
}
function drawJobs(){
 const query=$('findTask').value.toLowerCase().trim(),status=$('filterTask').value;
 const list=jobs.filter(t=>(!status||mvTaskState(t.status)===status)&&(t.id+' '+t.prompt+' '+(t.account?mvOwners.text(t.account):'')).toLowerCase().includes(query));
 const box=$('jobRows');box.replaceChildren();
 if(!list.length)box.append(make('p','没有符合条件的任务'));
 for(const t of list){
  const active=mvActive(t.status);
  const title=(t.kind==='video'?'视频':'图片')+' · '+(active?mvStage(t)[0]:(runState[mvTaskState(t.status)]||t.status));
  const {panel,tools}=row(title,[stamp(t.created_at),t.account&&mvOwners.text(t.account),'第 '+(t.attempt||1)+' 次尝试',t.total_elapsed?mvElapsed(t.total_elapsed):''].filter(Boolean).join('   ·   '));
  panel.append(make('p',t.prompt),make('small',t.id));
  if(t.error)panel.append(make('p',String(t.error)));
  if(active||t.result?.url||t.data?.[0]?.url||t.video?.url||t.url)tools.append(control(active?'继续查看':'预览作品',()=>{goTab('studio');window.openJob(t)}));
  tools.append(control('复制提示词',()=>copy(t.prompt)));
  if(!active&&mvTaskState(t.status)!=='unknown')tools.append(control('删除记录',async()=>{
   if(!confirm('仅删除此条记录，保留媒体文件？'))return;
   await api('/admin/tasks/'+encodeURIComponent(t.id),{method:'DELETE'});await refresh()
  }));
  box.append(panel)
 }
}
function drawPeople(){
 const q=$('findAccount').value.trim().toLowerCase();
 const box=$('users');box.replaceChildren();
 $('summary').textContent='共 '+people.length+' 个账号 · '+people.filter(a=>a.enabled).length+' 个启用 · '+people.filter(a=>a.video_cooldown_left>0).length+' 个视频冷却中';
 for(const a of people.filter(a=>mvOwners.text(a.id).toLowerCase().includes(q))){
  const path='/admin/accounts/'+encodeURIComponent(a.id);
  const state=!a.enabled?'暂停':a.video_cooldown_left?'视频冷却':a.ok===false?'需检查':a.ok?'正常':'未验证';
  const {panel,tools}=row(mvOwners.text(a.id)+' · '+state,'租约至 '+stamp(a.expires_at)+(a.expires_estimated?'（估算）':''));
  panel.append(make('small','24 小时内生成 '+(a.video_24h_count||0)+' 条视频 · 周用量 '+(a.quota?.weekly_used_pct!=null?a.quota.weekly_used_pct+'%':'待查询')));
  if(a.video_cooldown_left)panel.append(make('p','冷却至 '+stamp(a.video_cooldown_until)));
  if(a.note)panel.append(make('p',String(a.note).slice(0,220)));
  const patch=async data=>{await post(path,data,'PATCH');await refresh()};
  for(const [label,end] of [['测试','test'],['保活','keepalive'],['额度','quota']]){
   tools.append(control(label,async()=>{
    const r=await post(path+'/'+end);toast(r.message||r.reason||(r.ok===false?'请检查账号':'查询完成'));await refresh()
   }))
  }
  tools.append(control(a.enabled?'暂停':'启用',()=>patch({enabled:!a.enabled})),
   control('改名',()=>{const name=prompt('账号别名（留空可清除）',mvOwners.alias(a));if(name!==null)return patch({label:name.trim()||a.id})}),
   control('移除',async()=>{if(confirm('从本机移除 '+mvOwners.text(a.id)+' 及其会话？')){await api(path,{method:'DELETE'});await refresh()}}));
  box.append(panel)
 }
 if(!box.childElementCount)box.append(make('p',people.length?'未匹配到账号':'添加你自己的 Muse 账号即可开始创作。'))
}
function drawWorks(){
 const box=$('works'),filter=$('filterMedia').value;box.replaceChildren();
 for(const m of works.filter(m=>!filter||m.kind===filter)){
  const panel=make('article','','card'),v=m.kind==='video',preview=make(v?'video':'img');
  const url='/v1/media/'+encodeURIComponent(m.name);
  if(v){preview.controls=true;preview.preload='none';if(m.thumbnail_url){try{const path=new URL(m.thumbnail_url,location.origin).pathname;if(path.startsWith('/v1/media/'))preview.poster=path}catch{}}}
  else{preview.loading='lazy';preview.alt=m.name}
  preview.src=url;
  const tools=make('div','','actions'),a=make('a','下载');a.href=url;a.download=m.name;
  tools.append(a,control('用作参考',async()=>{goTab('studio');await window.mvReuse({...m,url:location.origin+url})}),
   control('删除',async()=>{if(confirm('从本机永久删除此作品？')){await api('/admin/media/'+encodeURIComponent(m.name),{method:'DELETE'});await refresh()}}));
  panel.append(preview,make('small',stamp(m.mtime)+' · '+fmtBytes(m.bytes)),tools);box.append(panel)
 }
 if(!box.childElementCount)box.append(make('p','完成生成后，作品会出现在这里。'))
}
let refreshing=0;
async function refresh(){
 const id=++epoch,page=tabName;
 const request={pool:'/admin/accounts',tasks:'/admin/tasks?limit=200',media:'/admin/media',settings:'/admin/generation-queue',cookie:'/readyz',docs:'/openapi.json'}[page];
 if(!request)return;
 if(page==='tasks')mvOwners.refresh();
 refreshing=id;
 try{
  const data=await api(request,{cache:'no-store',signal:AbortSignal.timeout(15000)});
  if(id!==epoch)return;
  note('');
  if(page==='pool'){people=data.accounts.filter(a=>a?.id);drawPeople()}
  if(page==='tasks'){jobs=data.tasks.filter(t=>t?.id);drawJobs()}
  if(page==='media'){works=data.media;drawWorks()}
  if(page==='cookie')$('accountTotal').textContent='本机已启用 '+data.accounts+' 个账号';
  if(page==='docs')$('endpoints').textContent=Object.entries(data.paths||{}).filter(([k])=>k.startsWith('/v1/')).map(([k,m])=>Object.keys(m).join(' / ').toUpperCase()+'   '+k).join('\n');
  if(page==='settings'){
   $('queueWait').value=data.queue_timeout;
   const info=await api('/studio-id',{signal:AbortSignal.timeout(8000)});
   if(id!==epoch)return;
   $('engineInfo').textContent='MuseVideo2API '+info.studio+' · '+(info.delivery==='v2'?'送达检测已开启':'原生兼容模式')+' · '+(info.ffmpeg?'媒体工具就绪':'未检测到 FFmpeg')
  }
 }catch(e){if(id===epoch)note(e.name==='TimeoutError'?'读取超时，可点击刷新重试。':e.message)}
 finally{if(refreshing===id)refreshing=0}
}
window.addEventListener('mv-owners-updated',()=>{if(tabName==='tasks')drawJobs()});
window.addEventListener('mv-pool-changed',()=>{
 if(tabName==='pool')refresh();
 if(tabName==='tasks')mvOwners.refresh(true)
});
function goTab(name){
 const nav=tabs.querySelector('[data-t="'+name+'"]');if(!nav)return;
 navOpen(false);tabName=name;note('');epoch++;
 for(const b of tabs.children){b.classList.toggle('current',b===nav);if(b===nav)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')}
 const studio=name==='studio';
 $('studioMain').hidden=!studio;$('operations').hidden=studio;
 for(const pane of document.querySelectorAll('#operations>section'))pane.hidden=pane.id!==name;
 $('heading').textContent=nav.title;document.title='MuseVideo2API · '+nav.title;
 $('reloadView').hidden=name==='chat';
 document.querySelectorAll('video').forEach(v=>v.pause());
 if(studio){window.mvRecent();window.mvStatus()}else refresh();
 window.mvConversation?.(name==='chat');
 scrollTo(0,0)
}
bind($('reloadView'),refresh);
$('findAccount').oninput=drawPeople;$('findTask').oninput=drawJobs;$('filterTask').onchange=drawJobs;$('filterMedia').onchange=drawWorks;
$('addUser').onclick=$('startImport').onclick=()=>goTab('cookie');
$('viewPool').onclick=()=>goTab('pool');
bind($('keepAll'),async()=>{await post('/admin/accounts/keepalive');await refresh();toast('已完成本轮检查')});
bind($('extFolder'),async()=>{const d=await api('/studio-extension-path');if(!d.path)throw Error('未找到扩展目录');await copy(d.path)});
bind($('extPage'),()=>copy(navigator.userAgent.includes('Edg/')?'edge://extensions/':'chrome://extensions/'));
bind($('base'),()=>copy(location.origin));bind($('copyApi'),()=>copy(apiRoot));
$('address').textContent=apiRoot;
for(const b of document.querySelectorAll('[data-copy-key]'))bind(b,async()=>copy((await api('/admin/apikey')).api_key));
bind($('rotate'),async()=>{
 if(!confirm('旧密钥会立即失效，其他客户端需要重新连接。继续吗？'))return;
 const d=await post('/admin/apikey/rotate');localStorage.setItem('muse2api_key',d.api_key);toast('本机密钥已重置')
});
const pref=mvPreferences();
$('prefKind').value=pref.kind||'video';$('prefRatio').value=pref.aspectRatio||'auto';$('prefTime').value=pref.timeMode?pref.time:'';$('prefMode').value=pref.mode||'ref';
$('preferences').onsubmit=e=>{
 e.preventDefault();
 localStorage.setItem('mv.preferences',JSON.stringify({kind:$('prefKind').value,aspectRatio:$('prefRatio').value,timeMode:true,time:$('prefTime').value||'',mode:$('prefMode').value}));
 window.applyPrefs();toast('已保存创作偏好')
};
$('queueForm').onsubmit=async e=>{
 e.preventDefault();
 try{await post('/admin/generation-queue',{queue_timeout:+$('queueWait').value},'PUT');toast('已保存排队时限')}catch(ex){note(ex.message)}
};
$('exampleCode').textContent="import os, requests\nbase = '"+apiRoot+"'\nheaders = {'Authorization': 'Bearer ' + os.environ['MUSE_API_KEY']}\nr = requests.post(base + '/videos', headers=headers,\n    json={'prompt':'一只纸船漂过湖面', 'duration':5}, timeout=60)\nr.raise_for_status()\njob = r.json()['id']\nprint(requests.get(base + '/videos/' + job, headers=headers, timeout=20).json())";
bind($('copyExample'),()=>copy($('exampleCode').textContent));
setInterval(()=>{if(!document.hidden&&!updating&&refreshing!==epoch&&['tasks','cookie'].includes(tabName))refresh()},5000);
