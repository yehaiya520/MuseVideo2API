'use strict';
// Appearance is local to this browser and independent of generation defaults.
(()=>{
 const key='mv.theme',system=matchMedia('(prefers-color-scheme: dark)');
 const modes=[
   ['light','白色背景','<circle cx="12" cy="12" r="4.5"/><path d="M12 1v2m0 18v2M1 12h2m18 0h2M4.2 4.2l1.5 1.5m12.6 12.6 1.5 1.5m0-15.6-1.5 1.5M5.7 18.3l-1.5 1.5"/>'],
   ['dark','黑色背景','<path d="M20.8 14.8A9.3 9.3 0 0 1 9.2 3.2a9.3 9.3 0 1 0 11.6 11.6Z"/>'],
   ['system','跟随系统','<rect x="2" y="3.5" width="20" height="14" rx="2.6"/><path d="M12 17.5v3.4M8.4 21h7.2"/>']
 ];
 const card=document.createElement('div');
 card.id='mvAppearance';
 card.innerHTML='<h2>外观</h2><div class="mv-theme-row"><div><strong>模式</strong><span aria-live="polite"></span></div><div role="radiogroup" aria-label="背景模式"></div></div>';
 const group=card.querySelector('[role=radiogroup]'),caption=card.querySelector('span');
 let selected;
 function apply(value){
   const mode=modes.find(([id])=>id===value)||modes[2];
   selected=mode[0];
   const theme=selected==='system'?(system.matches?'dark':'light'):selected;
   document.documentElement.dataset.theme=theme;
   caption.textContent=mode[1];
   for(const b of group.children){
     const active=b.value===selected;
     b.setAttribute('aria-checked',String(active));b.tabIndex=active?0:-1
   }
 }
 function choose(value){
   apply(value);
   try{localStorage.setItem(key,selected)}
   catch{caption.textContent+=' · 仅本页生效'}
 }
 for(const [id,label,shape] of modes){
   const b=document.createElement('button');
   b.type='button';b.value=id;b.title=label;b.setAttribute('aria-label',label);b.setAttribute('role','radio');
   b.innerHTML='<svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+shape+'</svg>';
   b.onclick=()=>choose(id);
   group.append(b)
 }
 group.onkeydown=e=>{
   const n=modes.length,i=modes.findIndex(([id])=>id===selected);
   const next={ArrowLeft:(i+n-1)%n,ArrowUp:(i+n-1)%n,ArrowRight:(i+1)%n,ArrowDown:(i+1)%n,Home:0,End:n-1}[e.key];
   if(!Number.isInteger(next))return;
   e.preventDefault();choose(modes[next][0]);group.children[next].focus()
 };
 let saved;
 try{saved=localStorage.getItem(key)}catch{}
 apply(saved);
 system.addEventListener('change',()=>{if(selected==='system')apply(selected)});
 window.addEventListener('storage',e=>{if(e.key===key||e.key===null)apply(e.newValue)});
 const settings=document.getElementById('settings')||document.getElementById('tab-settings');
 if(settings)settings.querySelector(':scope > .pair')?.before(card);
 if(settings&&!card.parentNode)settings.prepend(card)
})();

const $=id=>document.getElementById(id);
function fmtBytes(n){return (n/1048576).toFixed(2)+' MiB'}
function mvPreferences(){
 let pref;
 try{pref=JSON.parse(localStorage.getItem('mv.preferences'))}catch{}
 const time=Number(pref?.time);
 return {kind:pref?.kind==='image'?'image':'video',mode:pref?.mode==='frame'?'frame':'ref',
   aspectRatio:Array.from($('prefRatio').options).find(o=>o.value===pref?.aspectRatio)?.value||'auto',timeMode:true,time:pref?.timeMode&&Number.isInteger(time)&&time>=4&&time<=30?time:''}
}
function mvTaskState(status){
 switch(status){
   case 'completed':case 'succeeded':case 'success':case 'done':return 'completed';
   case 'error':case 'failed':return 'failed';
   case 'cancelled':case 'canceled':return 'cancelled';
   case 'running':case 'in_progress':case 'processing':return 'processing';
   case 'pending':case 'queued':return 'queued';
   default:return 'unknown'
 }
}
function mvActive(status){return ['queued','processing'].includes(mvTaskState(status))}
function mvStage(t){
 if(t.quota_wait)return ['当前账号额度已用完',0,'正在检查其他可用账号，保留本次要求和素材'];
 if(t.progress===97)return ['正在检查续拍成片',3,'核对原片、合并新增镜头并检查音画'];
 const v=t.kind==='video', p=Number(t.progress||0);
 if(t.status==='queued')return ['等待空闲账号',0,'排队时间单独计算'];
 if(p===14)return ['正在检查重试条件',0,'上次尝试未完成'];
 if(p<16)return ['正在准备工作区',0,'检查账号连接及参考素材'];
 if(p===17)return ['Muse 正在预热',1,'连接就绪后自动发送，尚未提交提示词'];
 if(p===23)return ['等待 Muse 恢复连接',1,'正在核对原消息，不会重复提交'];
 if(p===16)return ['正在发送提示词',1,'等待页面提交'];
 if(p===21)return ['Muse 尚未确认送达',1,'正在复核送达状态，请勿重复提交'];
 if(p===22)return ['正在核对发送状态',1,'提示词仍在输入框内'];
 if(p<25)return ['等待 Muse 确认送达',1,'收到回复后会自动更新'];
 if(p<40)return ['Muse 正在处理请求',2,'等待 Muse 回复'];
 if(p<50)return ['已收到 Muse 回复',2,v?'等待视频结果':'等待图片结果'];
 if(p<80)return v?['视频卡片已出现',2,'等待可播放的视频文件']:['图片卡片已出现',2,'等待原图文件'];
 return ['正在取回作品',3,'检查文件并保存到本地媒体库'];
}
function mvElapsed(n){
 n=Math.max(0,Math.floor(n));return n>=60?Math.floor(n/60)+' 分 '+String(n%60).padStart(2,'0')+' 秒':n+' 秒'
}
let toastTimer;
function toast(message){
 const box=$('notice');box.textContent=message;box.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>box.hidden=true,4500)
}
(()=>{
 const el=id=>$('mv'+id), node=(tag,cls,txt)=>{let n=document.createElement(tag);if(cls)n.className=cls;if(txt)n.textContent=txt;return n};
 const paths={latest:'M4 6l6 6-6 6M11 6l6 6-6 6M21 5v14',video:'M3 5h13v14H3z M16 10l6-4v12l-6-4',image:'M3 3h18v18H3z M3 17l6-6 6 6 3-3 3 3 M15 7h1v1h-1z',upload:'M12 16V3m-6 6 6-6 6 6M3 15v6h18v-6',down:'M12 3v13m-6-6 6 6 6-6M3 15v6h18v-6',library:'M3 4v16M8 4v16M13 4v16m3-15 5 14',bulb:'M9 17h6c0-5 4-4 4-9a7 7 0 0 0-14 0c0 5 4 4 4 9M10 21h4',spark:'M10 3Q10 12 1 13Q10 14 10 23Q11 14 20 13Q11 12 10 3M19 1v7m-3.5-3.5h7',arrow:'M4 12h16m-7-7 7 7-7 7',left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',full:'M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6',plus:'M4 12h16M12 4v16',history:'M3 4v6h6M3 10a9 9 0 1 1 1 7M12 7v6l4 2',audio:'M9 18V5l11-2v13M9 18a3 3 0 1 1-3-3h3m11 1a3 3 0 1 1-3-3h3',document:'M5 2h10l5 5v15H5z M9 12h7M9 16h5',close:'M6 6l12 12M6 18L18 6'};
 function icon(k){const i=node('i');i.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>';return i}
 document.querySelectorAll('[data-ic]').forEach(i=>i.replaceWith(icon(i.dataset.ic)));
 function button(label,ic,cb,cls){let b=node('button',cls);b.title=label;b.setAttribute('aria-label',label);b.append(ic?icon(ic):label);b.onclick=cb;return b}
 const mime={jpg:'image/jpeg',jpeg:'image/jpeg',png:'image/png',webp:'image/webp',gif:'image/gif',avif:'image/avif',heic:'image/heic',heif:'image/heif',mp4:'video/mp4',mov:'video/quicktime',webm:'video/webm','3gp':'video/3gpp',mp3:'audio/mpeg',wav:'audio/wav',m4a:'audio/mp4',flac:'audio/flac',aac:'audio/aac',ogg:'audio/ogg',opus:'audio/opus',pdf:'application/pdf',doc:'application/msword',docx:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'};
 el('Files').accept=Object.keys(mime).map(x=>'.'+x).join(',');
 const p=el('Prompt'),modal=el('Modal'),MiB=1048576,refs=[],codes={image:'图',audio:'音频',video:'视频',document:'文档'},tag={image:'Image',audio:'Audio',video:'Video'};
 let kind='video',mode='ref',ratio='auto',drag=null,selected=null,busy=false,pending=0,revision=0;
 const video=()=>kind==='video',active=()=> !$('studioMain').hidden;
 const err=msg=>{el('Error').hidden=!msg;el('Error').textContent=msg||'';if(msg)toast(msg.slice(0,110),'warn')};
 const show=(name,on)=>el(name).hidden=!on;
 const examples={video:'落日下，一艘红帆船缓缓穿过群山间的湖面。镜头贴着水面向前推进，微风吹动船帆，远处飞鸟掠过金色的太阳。保留水声和风声，细腻的胶片质感。',image:'晴朗的傍晚，一艘红帆船漂在紫色群山环抱的湖心，远处是金色落日和掠过水面的飞鸟。细腻的纸张颗粒，层叠的山峦，复古旅行海报构图。'};
 function updatePrompt(){el('Len').textContent=Array.from(p.value).length+' 字';syncUndo()}
 function insert(s){p.setRangeText(s,p.selectionStart,p.selectionEnd,'end');updatePrompt();p.focus()}
 p.oninput=updatePrompt;
 const suggest=el('Example'),undo=el('UndoIdea');
 let previous='',lastIdea='',thinking=false;
 function syncUndo(){undo.hidden=!lastIdea||p.value!==lastIdea}
 undo.onclick=()=>{
   if(p.value!==lastIdea)return;
   p.value=previous;lastIdea='';updatePrompt();persist();p.focus()
 };
 suggest.onclick=async()=>{
   if(thinking||pending||busy)return;
   const original=p.value,requested=kind;
   thinking=true;lock();err('');
   try{
     const data=await api('/studio-prompt?kind='+requested,{method:'POST',signal:AbortSignal.timeout(8000)});
     if(!data.prompt)throw Error('未收到示例');
     if(p.value!==original||kind!==requested)return toast('已保留当前编辑。');
     previous=original;lastIdea=data.prompt;p.value=data.prompt;p.scrollTop=0;updatePrompt();persist()
   }catch(e){err('获取示例失败。'+e.message)}
   finally{thinking=false;lock()}
 };
 el('Use').onclick=()=>{p.value=examples[kind];updatePrompt();p.focus()};
 // These controls are separate from the text editor and travel with the draft.
 const directions={
   Shot:{label:'镜头',symbol:'video',choices:[
     ['缓慢推近','平稳靠近主体','push'],
     ['环绕主体','围绕主体运镜','orbit'],
     ['平移跟拍','横向跟随动作','track'],
     ['俯拍拉远','由近及远展现场景','pull'],
     ['固定机位','锁定视角与构图','fixed'],
     ['轻微手持','自然的呼吸感','hand']
   ]},
   Style:{label:'风格',symbol:'palette',choices:[
     ['电影胶片','暖调与细腻颗粒','film'],
     ['写实摄影','自然光与真实质感','photo'],
     ['日系水彩','轻盈的透明叠色','wash'],
     ['复古像素','低分辨率色块','pixel'],
     ['黏土定格','立体手作质感','clay'],
     ['黑白高反差','鲜明的光影层次','mono']
   ]}
 };
 Object.assign(paths,{
   palette:'M12 3a9 9 0 1 0 0 18c3 0 2-2 2-3.5S15 15 17 15h1c5 0 4-12-6-12ZM7 13h.1M9 8h.1M14 7h.1M17 10h.1',
   downSmall:'m6 9 6 6 6-6', tick:'m5 12 5 5L20 7',
   push:'M3 9V4h5M16 4h5v5M21 15v5h-5M8 20H3v-5M7 12h10m-4-4 4 4-4 4',
   orbit:'M15 9a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM5 10C-1 14 5 18 12 18s13-4 7-8m-10 5 3 3-3 3',
   track:'M3 7h18M3 17h18M6 12h12m-3-3 3 3-3 3',
   pull:'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5M4 4l5 5m11-5-5 5m5 11-5-5M4 20l5-5',
   fixed:'M4 5h16v10H4zM12 15v6m-5 0 3-6m7 6-3-6M14 10a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
   hand:'M4 6l13-2 2 12-13 2zM2 11l1 7m18-12 1 7M9 10l5-1'
 });
 const tools=el('Tools'),picker=el('DirectionMenu');
 let selectedTags={Shot:'',Style:''},menuKey=null;
 function currentTags(){
   return {Shot:video()?selectedTags.Shot:'',Style:selectedTags.Style}
 }
 function hydrateTags(saved={}){
   for(const [key,group] of Object.entries(directions)){
     selectedTags[key]=group.choices.some(([name])=>name===saved?.[key])?saved[key]:'';
     paintTag(key)
   }
 }
 function paintTag(key){
   const group=directions[key],value=selectedTags[key],wrap=el(key),trigger=wrap.firstElementChild;
   const item=group.choices.find(([name])=>name===value);
   const label=group.label+(value?'，'+value:'');
   trigger.replaceChildren(item?tagSymbol(key,item[2]):icon(group.symbol),node('span','',group.label));
   if(value)trigger.append(node('strong','',value));
   else trigger.append(icon('downSmall'));
   trigger.title=value?'更换'+label:'选择'+label;
   trigger.setAttribute('aria-label',trigger.title);
   wrap.classList.toggle('chosen',!!value);
   wrap.lastElementChild.hidden=!value
 }
 function tagSymbol(key,symbol){
   return key==='Style'?node('i','mvSample '+symbol):icon(symbol)
 }
 function dismissTags(focus=false){
   if(!menuKey)return;
   const trigger=el(menuKey).firstElementChild;
   trigger.setAttribute('aria-expanded','false');picker.hidden=true;menuKey=null;
   if(focus)trigger.focus({preventScroll:true})
 }
 function placeTags(){
   if(!menuKey)return;
   const r=tools.getBoundingClientRect();
   const above=r.top-(innerWidth<=850?68:12),below=innerHeight-r.bottom-12;
   const up=below<266&&above>below;
   picker.classList.toggle('up',up);
   picker.style.maxHeight=Math.max(100,(up?above:below)-6)+'px'
 }
 function showTags(key){
   if(menuKey===key)return dismissTags(true);
   dismissTags();
   menuKey=key;
   const group=directions[key],trigger=el(key).firstElementChild;
   picker.dataset.group=key;picker.setAttribute('aria-label','选择'+group.label);
   trigger.setAttribute('aria-expanded','true');
   const top=node('div','mvPickerTop'),options=node('div','mvTagGrid');
   top.append(node('b','','选择'+group.label),node('small','','单选 · 再点取消'));
   group.choices.forEach(([name,desc,symbol])=>{
     const active=selectedTags[key]===name;
     const choice=button(name,null,()=>{
       selectedTags[key]=active?'':name;paintTag(key);dismissTags(true)
     },'mvTagOption');
     choice.title=desc;choice.type='button';
     choice.setAttribute('role','menuitemradio');choice.setAttribute('aria-checked',String(active));
     const text=node('span');text.append(node('b','',name),node('small','',desc));
     choice.replaceChildren(tagSymbol(key,symbol),text);
     if(active)choice.append(icon('tick'));
     options.append(choice)
   });
   picker.replaceChildren(top,options);picker.hidden=false;placeTags();
   (options.querySelector('[aria-checked=true]')||options.firstChild).focus({preventScroll:true})
 }
 for(const [key,group] of Object.entries(directions)){
   const wrap=el(key),trigger=button(group.label,null,()=>showTags(key),'mvTrigger');
   trigger.type='button';trigger.setAttribute('aria-haspopup','menu');
   trigger.setAttribute('aria-controls',picker.id);trigger.setAttribute('aria-expanded','false');
   trigger.onkeydown=e=>{if(['ArrowDown','ArrowUp'].includes(e.key)){e.preventDefault();showTags(key)}};
   const remove=button('清除'+group.label,'close',()=>{
     dismissTags();selectedTags[key]='';paintTag(key);trigger.focus({preventScroll:true})
   },'mvClearTag');
   remove.type='button';
   wrap.append(trigger,remove);paintTag(key)
 }
 picker.onkeydown=e=>{
   const choices=[...picker.querySelectorAll('button')],i=choices.indexOf(document.activeElement);
   const step={ArrowDown:2,ArrowUp:-2,ArrowLeft:-1,ArrowRight:1,Home:-i,End:choices.length-1-i}[e.key];
   if(step!=null){e.preventDefault();choices[(i+step+choices.length)%choices.length].focus()}
   if(e.key==='Tab'){dismissTags(true)}
 };
 document.addEventListener('pointerdown',e=>{if(!tools.contains(e.target))dismissTags()});
 document.addEventListener('focusin',e=>{if(!tools.contains(e.target))dismissTags()});
 document.addEventListener('keydown',e=>{if(menuKey&&e.key==='Escape'){e.preventDefault();dismissTags(true)}});
 window.addEventListener('resize',placeTags);
 window.addEventListener('scroll',placeTags,{passive:true});

 // Closing a dialog queues a close event. An old event or a slow network
 // response must never empty or replace the next dialog.
 let dialogId=0;
 function open(title,content,cls=''){
   const id=++dialogId;
   el('ModalTitle').textContent=title;el('Body').className=cls;el('Body').replaceChildren(content);modal.showModal();
   return ()=>modal.open&&id===dialogId
 }
 modal.onclose=()=>{if(!modal.open)el('Body').replaceChildren()};el('Close').onclick=()=>modal.close();
 modal.onclick=e=>{const r=modal.getBoundingClientRect();if(e.target===modal&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))modal.close()};
 function player(a,thumb=false){
   if(a.kind==='document')return thumb?icon('document'):node('p','',a.name+' · '+fmtBytes(a.file.size));
   if(thumb&&a.kind==='audio')return icon('audio');
   let m=node(a.kind==='image'?'img':a.kind);
   m.draggable=false;m.src=a.url;m.alt=a.name||'作品';m.playsInline=true;m.controls=!thumb;m.preload='metadata';
   m.onerror=()=>m.replaceWith(node('small','','浏览器无法预览此格式'));return m
 }
 function preview(a){
   const item=player(a);
   open(a.name||'作品预览',item);
   if(a.kind==='video'){
     el('View').querySelector('video')?.pause();
     item.play().catch(()=>{})
   }
 }
 function number(){
  const count={};for(let a of refs){let n=count[a.kind]=(count[a.kind]||0)+1;a.token='['+codes[a.kind]+n+']';a.alias=tag[a.kind]?'@'+tag[a.kind]+n:a.token}
 }
 const tokenRE=/\[(?:图|视频|音频|文档)\d+\]|@(?:Image|Video|Audio)\d+/gi;
 function change(f,batch=false){
   const old=new Map();refs.forEach(a=>{old.set(a.token,a);old.set(a.alias.toLowerCase(),a)});
   f();number();revision++;
   p.value=p.value.replace(tokenRE,s=>{let a=old.get(s.toLowerCase());return !a?s:!refs.includes(a)?'':s[0]==='@'?a.alias:a.token});
   updatePrompt();renderRefs();settings();if(!batch)storeRefs()
 }
 function move(a,i){change(()=>{refs.splice(refs.indexOf(a),1);refs.splice(i,0,a)})}
 function remove(a){URL.revokeObjectURL(a.url);refs.splice(refs.indexOf(a),1)}
 el('Clear').onclick=()=>{if(confirm('清空全部参考素材及对应的提示词标记？'))change(()=>[...refs].forEach(remove))};
 function renderRefs(){
   showMissingRefs()
   el('Count').textContent=refs.length+' / 10';show('Clear',refs.length);show('Add',refs.length<10);
   el('Refs').replaceChildren();
   refs.forEach((a,i)=>{
     const item=node('div','mvref');item.draggable=true;item.title=a.name+' · '+fmtBytes(a.file.size);
     item.ondragstart=e=>{drag=a;e.dataTransfer.setData('text/plain',a.token)};
     item.ondragend=()=>{drag=null;item.classList.remove('over')};
     item.ondragover=e=>{if(drag){e.preventDefault();item.classList.add('over')}};
     item.ondragleave=()=>item.classList.remove('over');
     item.ondrop=e=>{if(drag){e.preventDefault();e.stopPropagation();move(drag,i);drag=null}};
     const thumb=button('预览 '+a.name,null,()=>preview(a),'thumb');thumb.replaceChildren(player(a,true));
     if(a.kind==='video')thumb.append(node('i','mvPlayMark'));
     const tools=node('div','mvline'),left=button('前移','left',()=>move(a,i-1)),right=button('后移','right',()=>move(a,i+1));
     left.disabled=i===0;right.disabled=i===refs.length-1;
     let ref=button(a.token,null,()=>insert(a.token));ref.title='插入提示词 '+a.token;
     tools.append(left,ref,right);item.append(thumb,button('移除','close',()=>change(()=>remove(a)),'del'),tools);el('Refs').append(item)
   })
 }
 async function duration(url){
   return new Promise(resolve=>{const m=node('video');let timer=setTimeout(()=>done(0),7000);
     function done(n){clearTimeout(timer);m.onloadedmetadata=m.onerror=null;m.removeAttribute('src');m.load();resolve(n)}
     m.onloadedmetadata=()=>done(m.duration);m.onerror=()=>done(0);m.preload='metadata';m.src=url})
 }
 let queue=Promise.resolve();
 function add(files){
   const batch=Array.from(files);pending++;lock();
   queue=queue.then(async()=>{
     err('');let failures=[];
     for(const file of batch){
       const type=mime[file.name.split('.').pop().toLowerCase()]||(Object.values(mime).includes(file.type)?file.type:null);
       if(!type||!file.size){failures.push(file.name+' 格式不支持或文件为空');continue}
       if(refs.length>=10){failures.push('最多 10 个素材');break}
       if(file.size>40*MiB||refs.reduce((n,a)=>n+a.file.size,file.size)>100*MiB){failures.push(file.name+' 超出大小限制（单个 40 MiB，合计 100 MiB）');continue}
       const k=type.startsWith('application')?'document':type.split('/')[0],url=URL.createObjectURL(file);
       if(k==='video'&&await duration(url)>120){URL.revokeObjectURL(url);failures.push(file.name+' 超过 120 秒');continue}
       if(k==='image'&&!refs.some(a=>a.kind==='image')&&mode==='ref')mode=mvPreferences().mode||'ref';
       change(()=>refs.push({file,url,name:file.name,type,kind:k}),true)
     }
     if(failures.length)err(failures.join('；'))
   }).catch(e=>err(e.message)).finally(async()=>{
     try{await storeRefs()}finally{pending--;lock()}
   });return queue
 }
 el('Add').onclick=()=>el('Files').click();
 el('Files').onchange=e=>{add(e.target.files);e.target.value=''};
 document.addEventListener('paste',e=>{if(active()&&!modal.open&&e.clipboardData.files.length){e.preventDefault();add(e.clipboardData.files)}});
 const root=document.querySelector('.mv');
 document.addEventListener('dragover',e=>{if(active()&&e.dataTransfer.types.includes('Files')){e.preventDefault();root.classList.add('drag')}});
 document.addEventListener('dragleave',e=>{if(!e.relatedTarget)root.classList.remove('drag')});
 document.addEventListener('drop',e=>{root.classList.remove('drag');if(active()&&e.dataTransfer.files.length){e.preventDefault();if(!modal.open)add(e.dataTransfer.files)}});
 function settings(){
  const v=video(),has=k=>refs.some(a=>a.kind===k);
  dismissTags();show('Time',v);show('Shot',v);show('Quality',v);show('ModeRow',v&&refs.length);
  p.placeholder=v?'描述主体、动作、镜头运动和声音…':'描述画面主体、构图、光线和绘画风格…';
  el('Extra').placeholder=v?'如环境音、台词、需要避免的元素':'如柔和侧光、背景留白、画面中不要出现文字';
  el('Timeout').max=v?'86400':'600';
  const options=[['ref','自由参考','点击素材编号插入提示词，可指定主体、风格或出场时间。']];
  if(has('image'))options.push(['frame','首帧驱动','以第一张图片为起始画面，其他素材作为辅助参考。']);
  if(has('video'))options.push(['edit','视频编辑','修改第一段参考视频的内容，保留镜头节奏。'],['extend','视频续拍','保留第一段原片，参考主体和尾帧接着拍。时长为新增秒数，交付完整合片。']);
  if(!options.some(a=>a[0]===mode))mode='ref';
  el('Mode').replaceChildren(...options.map(([k,t])=>new Option(t,k,false,k===mode)));
  el('Hint').textContent=options.find(a=>a[0]===mode)[2];
  el('Spec').textContent=(v?'Muse Video 2':'Muse Image 2')+'   /   '+(ratio==='auto'?'自动':ratio)+(v?'   /   '+(el('Sec').value?el('Sec').value+'s':'自动时长'):'');
  el('Shape').textContent=({auto:'由 Muse 自动适配','21:9':'电影宽屏','16:9':'横屏','9:16':'竖屏','1:1':'方形','4:3':'经典横幅','3:4':'经典竖幅'})[ratio];
  for(const b of el('Ratios').children)b.setAttribute('aria-pressed',b.dataset.ratio===ratio);
  for(const b of el('Kind').children)b.setAttribute('aria-pressed',b.dataset.kind===kind);
  for(const b of el('Presets').children)b.setAttribute('aria-pressed',b.value===el('Sec').value);
  el('Range').classList.toggle('automatic',!el('Sec').value);el('Range').setAttribute('aria-valuetext',el('Sec').value?el('Sec').value+' 秒':'自动');el('Range').style.setProperty('--fill',((+el('Range').value-4)/26*100)+'%');
  lock()
 }
 function lock(){suggest.disabled=busy||thinking||pending>0;el('Go').disabled=busy||thinking||pending>0;el('Go').querySelector('span').textContent=busy?'任务进行中':thinking?'正在构思提示词':pending?'检查素材中…':video()?'生成视频':'生成图片'}
 const timeoutField=el('Timeout');
 timeoutField.addEventListener('wheel',event=>{
   if(document.activeElement===timeoutField)event.preventDefault()
 },{passive:false});
 el('ResetTimeout').onclick=()=>{
   timeoutField.value='';
   timeoutField.focus({preventScroll:true})
 };
 el('Mode').onchange=e=>{mode=e.target.value;settings()};
 for(const b of el('Kind').children)b.onclick=()=>{kind=b.dataset.kind;settings()};
 function setSeconds(value){
   el('Sec').value=value||'';
   el('Range').value=value||4;
   el('Range').setAttribute('aria-valuetext',value?value+' 秒':'自动');
 }
 function videoSeconds(text,manual){
   if(manual)return Number(manual);
   // Never infer total duration from timestamps such as “第 5 秒” or “前 3 秒”.
   const m=text.match(/(?:^|时长(?:为|约)?|生成|制作|做成|续拍|续接|再拍|接着拍|新增|延长|一个|一段|共计|共)\s*(\d+)\s*秒(?!后|时|处|开始|到|内)/);
   return m?Number(m[1]):null
 }
 for(const n of ['',5,10,15,20,30]){
   const b=button(n?n+'s':'自动',null,()=>{setSeconds(n);settings()});
   b.value=n;b.title=n?n+' 秒':'按提示词指定的时长生成，未指定时由 Muse 决定';el('Presets').append(b)
 }
 const ratioOptions=Array.from($('prefRatio').options);
 const validRatio=value=>ratioOptions.some(o=>o.value===value)?value:'auto';
 for(const option of ratioOptions){
   const r=option.value,b=button(option.text,null,()=>{ratio=r;settings()}),box=node('b');
   b.dataset.ratio=r;
   if(r==='auto'){
     box.append(icon('full'));
     b.title='不指定画面比例，由 Muse 自动适配';
   }else{
     const [w,h]=r.split(':').map(Number),shape=node('em');
     const scale=Math.min(24/w,17/h);
     shape.style.width=w*scale+'px';shape.style.height=h*scale+'px';box.append(shape)
   }
   b.prepend(box);el('Ratios').append(b)
 }
 el('Range').oninput=e=>{setSeconds(e.target.value);settings()};
 el('Sec').oninput=e=>{if(e.target.validity.valid){el('Range').value=e.target.value||4;settings()}};
 el('Sec').onchange=e=>{setSeconds(e.target.value?el('Range').value:'');settings()};
 const shelfKey='mv.savedPrompts';
 function shelf(){
   try{const list=JSON.parse(localStorage.getItem(shelfKey)||'[]');return Array.isArray(list)?list:[]}catch{return []}
 }
 function saveShelf(list){
   try{localStorage.setItem(shelfKey,JSON.stringify(list));return true}catch{toast('本机存储空间不足');return false}
 }
 el('Bookmark').onclick=()=>{
   const text=p.value.trim();if(!text){p.focus();return toast('请先写下提示词')}
   const list=shelf();
   const tags=currentTags();
   if(list.some(item=>item.text===text&&(item.tags?.Shot||'')===tags.Shot&&(item.tags?.Style||'')===tags.Style))return toast('提示词已收藏');
   if(saveShelf([{text,tags},...list]))toast('已收藏到本机提示词库')
 };
 const recipes=[
  ['自然 · 空镜','晨光穿过薄雾，山间小溪流过青苔和落叶，逆光下浮动着细小水珠。','镜头贴近水面缓慢前行，只保留流水和清晨的鸟鸣。'],
  ['城市 · 跟拍','雨后的街道，一辆红色单车穿过暖色橱窗的倒影。深蓝暮色，胶片质感。','低机位侧向跟拍，保持车身稳定，记录轮胎压过水洼的声音。'],
  ['产品 · 微距','深色岩石台面上的透明玻璃香水瓶，一束侧光照亮淡琥珀色液体，背景简洁。','镜头环绕半圈，光影轻轻扫过瓶身，焦点保持在玻璃边缘。'],
  ['手作 · 定格','手工纸雕森林，狐狸和蕨叶有清晰的纸纤维纹理，明亮柔和的棚拍光线。','小狐狸从叶子后面探头，耳朵轻轻动两下，定格动画的节奏。']
 ];
 function prompts(){
  const body=node('div','shelf');
  open('提示词库',body);
  function render(){
   const list=shelf(), filter=search.value.trim().toLowerCase();
   rows.replaceChildren();
   function add(title,text,i){
    if(filter&&!(title+text).toLowerCase().includes(filter))return;
    const row=node('article','job'),tools=node('div','jobbuttons');
    const use=button('使用',null,()=>{
      if(p.value.trim()&&!confirm('替换当前提示词？'))return;
      if(i!=null)hydrateTags(list[i].tags);
      p.value=text;updatePrompt();modal.close();p.focus()
    });
    tools.append(use,button('插入',null,()=>{modal.close();insert((p.value?' ':'')+text)}));
    if(i!=null)tools.append(button('移除收藏',null,()=>{if(confirm('移除这条收藏？')){list.splice(i,1);saveShelf(list);render()}}));
    row.append(node('strong','',title),node('p','',text),tools);rows.append(row)
   }
   list.forEach((item,i)=>add(['我的收藏',item.tags?.Shot,item.tags?.Style].filter(Boolean).join(' · '),item.text,i));
   recipes.forEach(([name,txt,move])=>add(name,txt+(video()?move:'')));
   if(!rows.childElementCount)rows.append(node('p','','未找到匹配的提示词'))
  }
  const search=node('input'),rows=node('div');search.type='text';search.placeholder='搜索本机收藏和灵感示例';search.oninput=render;
  body.append(search,rows);render();search.focus()
 }
 el('Prompts').onclick=prompts;
 const endpoint=location.origin,jobKey='mv.job';
 const connect=(async()=>{
   const ticket=location.hash.slice(1);
   if(ticket){
     history.replaceState(null,'',location.pathname);
     const response=await fetch('/desktop/session',{method:'POST',headers:{'X-Launch':ticket}});
     if(response.ok)localStorage.setItem('muse2api_key',(await response.json()).key)
   }
 })();
 async function request(path,options={}){
   await connect;
   const key=localStorage.getItem('muse2api_key');
   const res=await fetch(path,{...options,redirect:'error',headers:{'Authorization':'Bearer '+(key||''),...(options.body instanceof FormData?{}:{'Content-Type':options.body instanceof Blob?'application/octet-stream':'application/json'})}});
   if(res.status===401&&!path.startsWith('/admin/accounts/'))throw Object.assign(Error('请重新启动 MuseVideo2API 登录。'),{httpStatus:401});
   return res
 }
 // Pool order is authoritative. References always use IDs, never a mutable alias or position.
 window.mvOwners=(()=>{
   let entries=new Map(),legacy=new Map(),revision=0,sequence=0,lastRead=0;
   const short=id=>/^[a-f0-9]{8}$/i.test(id);
   const alias=a=>{
     const name=String(a?.label??'').trim();
     return name===a?.id?'':name
   };
   function id(value,known=''){
     const key=String(value||'');
     if(!short(key)||entries.has(key))return key;
     if(known?.length>8&&known.endsWith(key))return known;
     return legacy.get(key)||key
   }
   function text(value){
     const key=id(value),entry=entries.get(key);
     if(entry)return '账号('+entry.number+') · '+(entry.alias||'未设置别名')+' · '+key;
     return short(key)?'账号 · 完整 ID 未确认':'账号 · '+key
   }
   function accept(rows,request){
     if(!Array.isArray(rows)||sequence!==request)return;
     const next=new Map(),suffixes=new Map();
     for(const a of rows){
       if(!a?.id)continue;
       const key=String(a.id),suffix=key.slice(-8);
       next.set(key,{number:next.size+1,alias:alias(a)});
       suffixes.set(suffix,suffixes.has(suffix)&&suffixes.get(suffix)!==key?null:key)
     }
     lastRead=Date.now();
     if(next.size===entries.size&&[...next].every(([key,a])=>{
       const old=entries.get(key);
       return old?.number===a.number&&old.alias===a.alias
     }))return;
     entries=next;legacy=suffixes;revision++;
     window.dispatchEvent(new Event('mv-owners-updated'))
   }
   async function refresh(force=false){
     if(!force&&Date.now()-lastRead<12000)return;
     try{await api('/admin/accounts',{cache:'no-store',signal:AbortSignal.timeout(5000)})}
     catch{/* Keep the last confirmed labels when the server is temporarily unavailable. */}
   }
   function invalidate(){
     ++sequence;lastRead=0;
     window.dispatchEvent(new Event('mv-pool-changed'))
   }
   const channel=typeof BroadcastChannel==='function'?new BroadcastChannel('mv-account-pool'):null;
   if(channel)channel.onmessage=invalidate;
   return {text,id,alias,refresh,accept,begin:()=>++sequence,get revision(){return revision},
     changed(){invalidate();channel?.postMessage('changed')}}
 })();
 async function api(path,options={}){
   const method=options.method||'GET';
   const lookup=path==='/admin/accounts'&&method==='GET'?mvOwners.begin():0;
   const res=await request(path,options);
   if(res.ok&&((path==='/admin/accounts'&&method==='POST')||
       (/^\/admin\/accounts\/[^/]+$/.test(path)&&['PATCH','DELETE'].includes(method))))mvOwners.changed();
   if(res.status===204)return {};
   const obj=await res.json().catch(()=>null);
   if(!obj||typeof obj!=='object')throw Object.assign(Error('服务响应异常（HTTP '+res.status+'）'),{httpStatus:res.status});
   if(!res.ok)throw Object.assign(Error(Array.isArray(obj.detail)?obj.detail.map(x=>x.msg).join('；'):obj.detail||'请求失败 '+res.status),{httpStatus:res.status});
   if(lookup)mvOwners.accept(obj.accounts,lookup);
   if(path==='/admin/media'&&Array.isArray(obj.media)){
     obj.media=obj.media.filter(m=>typeof m?.name==='string'&&m.name&&!m.name.startsWith('.')&&m.bytes>0);
   }
   return obj
 }
 const safeURL=raw=>{
   let u=new URL(raw,endpoint);
   if(!u.pathname.startsWith('/v1/media/'))throw Error('未找到本地媒体文件');
   return endpoint+u.pathname+u.search
 };
 // The library is newest first. Display the position in chronological order.
 let works=[],previewRevision=0;
 function updateBrowse(){
   const index=works.findIndex(a=>a.name===selected?.name);
   el('Prev').disabled=index<0||index===works.length-1;
   el('Next').disabled=index<=0;
   const position=el('Position');
   position.hidden=index<0;
   if(index>=0){
     position.firstElementChild.textContent=works.length-index;
     position.lastElementChild.textContent=works.length;
     position.title='第 '+(works.length-index)+' 条，共 '+works.length+' 条作品'
   }
 }
 function stepPreview(offset){
   const index=works.findIndex(a=>a.name===selected?.name);
   if(!busy&&index>=0&&works[index+offset]){
     const focused=document.activeElement;
     display(works[index+offset]);
     if(el('Browse').contains(focused)&&focused.disabled)el(offset>0?'Next':'Prev').focus({preventScroll:true})
   }
 }
 el('Prev').onclick=()=>stepPreview(1);
 el('Next').onclick=()=>stepPreview(-1);
 el('Browse').onkeydown=e=>{
   if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
   if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
     e.preventDefault();stepPreview(e.key==='ArrowLeft'?1:-1)
   }
 };
 el('Latest').onclick=async()=>{
   const latest=el('Latest');
   if(busy||latest.getAttribute('aria-busy')==='true')return;
   latest.setAttribute('aria-busy','true');
   try{await recent(null,true)}finally{latest.removeAttribute('aria-busy')}
 };
 function display(a,onError){
   previewRevision++;
   el('View').querySelector('video')?.pause();
   selected=a;show('Art',false);show('Caption',false);show('View',true);show('Actions',!busy);
   const element=player(a);
   if(onError)element.onerror=()=>{if(selected===a&&element.parentNode===el('View'))onError()};
   el('View').replaceChildren(element);
   const name=a.name||'生成结果',suffix=name.match(/\.[a-z0-9]{1,6}$/i)?.[0]||'';
   el('Info').replaceChildren(node('span','',name.slice(0,name.length-suffix.length)),suffix);
   el('Info').title=name;
   el('Title').textContent=a.kind==='video'?'视频预览':'图片预览';
   el('Save').href=a.url;updateBrowse();
 }
 async function fetchBlob(a){
  if(a.bytes>40*MiB)throw Error('文件超过单个参考素材 40 MiB 上限');
  const r=await fetch(a.url,{signal:AbortSignal.timeout(30000)});
  if(!r.ok)throw Error('无法读取作品，请检查媒体库');
  if(Number(r.headers.get('content-length'))>40*MiB)throw Error('文件超过单个参考素材 40 MiB 上限');
  return r.blob()
 }
 const loadingRefs=new Set();
 let referenceQueue=Promise.resolve();
 async function reuse(a){
   if(!a||loadingRefs.has(a.url))return;
   const origin=modal.open?dialogId:null;
   loadingRefs.add(a.url);pending++;lock();
   // Keep click order when the second file is smaller. Do not submit a job
   // while a reference is still being downloaded.
   referenceQueue=referenceQueue.then(async()=>{
     const blob=await fetchBlob(a);
     await add([new File([blob],a.name,{type:blob.type})]);
     if(modal.open&&origin===dialogId)modal.close()
   }).catch(e=>toast(e.name==='TimeoutError'?'读取作品超时，请重试。':e.message))
     .finally(()=>{loadingRefs.delete(a.url);pending--;lock()});
   return referenceQueue
 }
 el('Full').onclick=()=>preview(selected);
 el('Reuse').onclick=()=>reuse(selected);
 el('Save').onclick=async e=>{
   e.preventDefault();let a=selected;
   try{const res=await fetch(a.url);if(!res.ok)throw Error('文件不可用');
     const link=node('a');link.href=URL.createObjectURL(await res.blob());link.download=a.name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000)
   }catch(e){toast(e.message)}
 };
 function tile(a,picking=false){
   const item=node('div','mvTile'),thumb=button(a.name,null,()=>{if(picking)reuse(a);else{display(a);if(modal.open)modal.close()}});
   let img=node('img');img.loading='lazy';img.alt=a.name;img.src=safeURL(a.thumbnail_url||a.url);img.onerror=()=>img.replaceWith(icon(a.kind));
   thumb.replaceChildren(img);
   if(a.kind==='video'){let badge=node('span');badge.append(icon('video'));thumb.append(badge)}
   item.append(thumb,button('添加到参考素材','plus',()=>reuse(a),'take'));return item
 }
 async function media(){
   const {media:items}=await api('/admin/media',{cache:'no-store',signal:AbortSignal.timeout(15000)});
   if(!Array.isArray(items))throw Error('无法读取作品列表。');
   return items.filter(a=>a.kind==='video'||(a.kind==='image'&&
     !/\.(?:mp3|m4a|wav|aac|flac|opus|ogg|pdf|txt|md|json|srt|vtt|zip)$/i.test(a.name)))
     .sort((a,b)=>b.mtime-a.mtime).map(a=>{
     const fallback='/v1/media/'+encodeURIComponent(a.name);
     let url=safeURL(fallback),thumbnail_url;
     try{if(a.url)url=safeURL(a.url)}catch{}
     try{if(a.thumbnail_url)thumbnail_url=safeURL(a.thumbnail_url)}catch{}
     return {...a,url,thumbnail_url}
   })
 }
 function restorePreview(list){
   const candidates=list;
   let index=0;
   function next(){
     if(index<candidates.length)return display(candidates[index++],next);
     previewRevision++;
     el('View').querySelector('video')?.pause();
     selected=null;
     el('View').replaceChildren();
     show('View',false);show('Actions',false);show('Art',true);show('Caption',true);
     el('Title').textContent='画面预览';
     el('Info').textContent=el('Info').title='';
     el('Save').removeAttribute('href')
   }
   next()
 }
 let recentRequest=0;
 function setWorks(list){
   works=list;
   el('Recent').replaceChildren(...(list.length?list.slice(0,4).map(a=>tile(a)):[node('small','mvempty','生成的图片和视频会出现在这里')]));
   updateBrowse()
 }
 async function recent(delivered=null,jump=false){
   const request=++recentRequest,revision=previewRevision;
   try{
     const list=await media();
     if(request!==recentRequest)return;
     const followLatest=!delivered&&!busy&&selected&&selected.name===works[0]?.name&&
       list.length&&list[0].name!==selected.name&&!works.some(a=>a.name===list[0].name)&&
       el('View').querySelector('video')?.paused!==false;
     setWorks(list);
     // Do not let a late refresh steal focus from a newer selection or delivery.
     if(previewRevision!==revision)return;
     const found=selected&&list.some(a=>a.name===selected.name);
     if(jump&&list.length){
       if(selected?.name!==list[0].name||!el('View').querySelector('img,video'))display(list[0]);
       else toast('已是最新作品');
     }else if(selected&&selected===delivered&&!found){
       // A completed task may precede the library index by one refresh.
       works=[selected,...list];updateBrowse()
     }else if(!found||followLatest)restorePreview(list)
   }catch(e){
     if(request!==recentRequest)return;
     if(jump)toast('刷新作品失败，请稍后重试');
     else if(!works.length)el('Recent').replaceChildren(node('small','mvempty',e.message))
   }
 }
 async function library(picking){
   const current=open(picking?'选取参考素材':'全部作品',node('small','','读取中…'),'gallery');
   const request=recentRequest;
   try{
     const list=await media();
     if(!current())return;
     if(!picking&&request===recentRequest){recentRequest++;setWorks(list)}
     el('Body').replaceChildren(...(list.length?list.map(a=>tile(a,picking)):[node('small','mvempty','媒体库为空')]))
   }catch(e){if(current())el('Body').textContent=e.message}
 }
 el('Library').onclick=()=>library(true);el('All').onclick=el('Media').onclick=()=>library(false);
 function result(task,k){
    const it=task.data?.[0]||task.result||task.video||task,url=safeURL(it.url||task.url);
    return {url,name:it.filename||decodeURIComponent(new URL(url).pathname.split('/').pop()),bytes:it.bytes,kind:k}
 }
 async function tasks(){
   const current=open('任务记录 · 最近 50 条',node('small','','查询中…'));
   try{
     const list=(await api('/admin/tasks',{cache:'no-store',signal:AbortSignal.timeout(15000)})).tasks;
     if(!current())return;
     if(!Array.isArray(list))throw Error('任务列表格式有误。');
     el('Body').replaceChildren();
     for(const t of list){
       if(!t?.id)continue;
       const done=mvTaskState(t.status)==='completed',row=node('article','job'),head=node('div','mvline');
       const when=new Date(t.created_at*1000).toLocaleString('zh-CN');
       head.append(node('strong','',(t.kind==='video'?'视频':'图片')+' · '+({queued:'排队中',processing:mvStage(t)[0],failed:'失败',completed:'已完成',cancelled:'已取消'}[mvTaskState(t.status)]||t.status)),node('small','',when));
       row.append(head,node('p','',t.prompt||''));
       if(t.attempt>1)row.append(node('small','','共 '+t.attempt+' 次尝试'+(t.total_elapsed?' · 用时 '+mvElapsed(t.total_elapsed):'')));
       if(t.error)row.append(node('small','bad',String(t.error)));
       const tools=node('div','jobbuttons');
       if(done)tools.append(button('查看作品',null,()=>{try{display(result(t,t.kind));modal.close()}catch{toast('未找到成品，请检查媒体库')}}));
       if(t.prompt)tools.append(button('复用提示词',null,()=>{p.value=t.prompt;kind=t.kind==='video'?'video':'image';settings();updatePrompt();modal.close();p.focus()}));
       if(!busy&&mvActive(t.status))tools.append(button('跟踪进度',null,()=>{modal.close();track({kind:t.kind,id:t.id,start:t.created_at*1000})}));
       row.append(tools);el('Body').append(row)
     }
     if(!el('Body').childElementCount)el('Body').textContent='还没有任务'
   }catch(e){if(current())el('Body').textContent=e.message}
 }
 el('Tasks').onclick=tasks;
 const pathFor=k=>k==='video'?'/v1/videos':'/v1/images/tasks';
 function freeze(on,msg=''){
   busy=on;$('mvLive').hidden=!on;$('mvLive').textContent=msg;lock();show('Busy',on);show('Actions',!on&&!!selected);el('Busy').querySelector('b').textContent=msg;
   if(on){el('Steps').hidden=true;el('Track').hidden=true;el('Detail').textContent='';el('Busy').querySelector('small').textContent='';el('Status').textContent='';el('View').querySelector('video')?.pause()}
 }
 el('TrackOpen').onclick=tasks;
 let volatileJob=null;
 function rememberJob(job){
   try{sessionStorage.setItem(jobKey,JSON.stringify(job));volatileJob=null}
   catch{
     if(!volatileJob)toast('无法保存任务编号，正在继续查询，请勿刷新。','warn');
     volatileJob=job
   }
 }
 function forgetJob(){
   volatileJob=null;
   try{sessionStorage.removeItem(jobKey)}catch{}
 }
 function trace(job,title,sec){
   const rows=job.trace||(job.trace=[]);
   if(rows.at(-1)?.[0]!==title){
    rows.push([title,sec]);if(rows.length>12)rows.shift();
    rememberJob(job)
   }
   el('Track').hidden=false;
   el('Timeline').replaceChildren(...rows.slice(-3).reverse().map(([t,s])=>{
     const row=node('div','mvline');row.append(node('span','',t),node('small','',mvElapsed(s)));return row
   }))
 }
 function savedJob(){
   if(volatileJob)return volatileJob;
   try{
     const job=JSON.parse(sessionStorage.getItem(jobKey));
     if(!job)return null;
     if(['image','video'].includes(job.kind)&&typeof job.id==='string'&&job.id.trim()){
       if(!Array.isArray(job.trace)||!job.trace.every(Array.isArray))job.trace=[];
       if(!Number.isFinite(job.start))job.start=Date.now();
       if(typeof job.signature!=='string')delete job.signature;
       return job
     }
   }catch{}
   forgetJob();return null
 }
 function pauseTracking(job,message){
   freeze(false);
   el('Status').replaceChildren(node('p','',message),button('继续查询',null,()=>track(job)),
     button('停止跟踪',null,()=>{forgetJob();el('Status').textContent='已停止查询，后台任务仍可能运行。';lock()}))
 }
 async function track(job){
   rememberJob(job);freeze(true,'正在查询任务');
   let misses=0;err('');
   while(true){
     let t;
     try{
       t=await api(pathFor(job.kind)+'/'+encodeURIComponent(job.id),{signal:AbortSignal.timeout(12000),cache:'no-store'});
       if(mvTaskState(t.status)==='unknown')throw Error('未能识别任务状态。');
       misses=0
     }catch(e){
       if(++misses>=5||[401,404].includes(e.httpStatus))return pauseTracking(job,'查询暂停，任务可能仍在运行。'+e.message);
       el('Busy').querySelector('b').textContent='查询中断，正在重连…';el('Detail').textContent='仅查询原任务，不会重新提交';await new Promise(r=>setTimeout(r,3500));continue
     }
     let sec=t.total_elapsed??Math.max(0,Math.floor((Date.now()-(t.created_at*1000||job.start))/1000));
     const state=mvTaskState(t.status);
     if(!mvActive(t.status)){
       let asset;
       if(state==='completed'&&!t.error){
         try{asset=result(t,job.kind)}catch{return pauseTracking(job,'已完成，暂未取到成品地址。可继续查询原任务，无需再次生成。')}
       }
       clearSignature(job);forgetJob();freeze(false);
       if(!asset){err(t.error||(state==='cancelled'?'任务已取消':'任务未完成'));return}
       display(asset);
       el('Status').textContent=(Number.isFinite(t.extension?.total)?'完整续拍 '+Number(t.extension.total.toFixed(1))+' 秒 · ':'已完成 · ')+mvElapsed(sec)+' · 已保存至媒体库';recent(asset);
       return
     }
     const [title,step,hint]=mvStage({...t,kind:job.kind});
     const attempt=Number(t.attempt||1);
     trace(job,(attempt>1?'第 '+attempt+' 次 · ':'')+title,sec);
     $('mvLive').textContent=title;
     el('Busy').querySelector('b').textContent=title;el('Busy').setAttribute('aria-label',title);
     el('Steps').hidden=false;
     Array.from(el('Steps').children).forEach((s,i)=>s.className=i<step?'passed':i===step?'now':'');
     el('Busy').querySelector('small').textContent=(attempt>1?'第 '+attempt+' 次尝试 · ':'')+'已用 '+mvElapsed(sec)+(t.queue_elapsed>=1?' · 排队 '+mvElapsed(t.queue_elapsed):'');
     el('Detail').textContent=hint;
     await new Promise(r=>setTimeout(r,document.hidden?4000:step<2?1200:2200))
   }
 }
 function encode(a){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(Error('素材读取失败，请重新选择'));
    reader.readAsDataURL(a.file.slice(0,a.file.size,a.type))
  })
 }
 // Serialize submissions with identical payloads from this browser profile.
 // Only a one-way digest, time, kind, and server job ID are persisted.
 const runKey='mv.active.';
 async function submitOnce(k,data){
   const body=JSON.stringify(data);
   const send=()=>api(pathFor(k),{method:'POST',body,signal:AbortSignal.timeout(120000)});
   if(!navigator.locks||!crypto.subtle)return send();
   const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(body));
   const key=runKey+Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('');
   return navigator.locks.request(key,async()=>{
     let old=null;
     try{old=JSON.parse(localStorage.getItem(key)||'null')}catch{}
     if(old?.id&&Date.now()-old.start<86400000){
       let state;
       try{state=await api(pathFor(k)+'/'+encodeURIComponent(old.id),{signal:AbortSignal.timeout(15000)})}catch(e){
         if(!confirm('未能核实上次提交结果，继续可能重复消耗额度。仍要提交吗？'))throw Error('已停止重复提交')
       }
       if(state&&mvTaskState(state.status)==='completed'){
         // A missed final poll must not turn the same submission into a second charge.
         toast('上次任务已完成，正在取回结果');return old
       }
       if(state&&(mvActive(state.status)||mvTaskState(state.status)==='unknown')){
         toast('相同任务已在处理，已恢复跟踪');return old
       }
     }else if(old&&!old.id&&Date.now()-old.start<180000){
       if(!confirm('上次提交还没有取得任务编号，可能已被接收。确认要重新提交吗？'))throw Error('已停止重复提交')
     }
     const start=Date.now();
     try{localStorage.setItem(key,JSON.stringify({start,kind:k}))}
     catch{throw Error('无法保存防重复提交记录，请释放浏览器存储空间后重试')}
     let job;
     try{job=await send()}catch(e){
       if(e.httpStatus>=400&&e.httpStatus<500)localStorage.removeItem(key);
       throw e
     }
     if(job.id){
       job={id:job.id,start,kind:k,signature:key};
       // A storage failure after acceptance must never discard the server id.
       try{localStorage.setItem(key,JSON.stringify(job))}
       catch{toast('已提交任务，浏览器空间不足，请保留当前页面。','warn')}
     }
     return job
   })
 }
 function clearSignature(job){
   if(!job.signature?.startsWith(runKey))return;
   try{
     const saved=JSON.parse(localStorage.getItem(job.signature)||'null');
     if(saved&&(saved.id===job.id||(!saved.id&&saved.start===job.start)))localStorage.removeItem(job.signature)
   }catch{}
 }
 async function submit(){
   if(busy||pending||updating||thinking)return;
   dismissTags();
   const pendingJob=savedJob();if(pendingJob)return track(pendingJob)
   err('');
   const v=video(),k=kind,rev=revision,files=refs.slice();
   if(v&&!el('Sec').checkValidity())return err('请选择 4 到 30 秒的整数时长');
   if(!p.value.trim()){p.focus();return err('请先输入提示词')}
   if(!el('Timeout').checkValidity()){el('More').open=true;return el('Timeout').reportValidity()}
   if(expectedRefs)return err('草稿还有素材未恢复，请补齐或确认使用当前素材。');
   if(v&&mode==='extend'&&files.filter(a=>a.kind==='video').length!==1)return err('请只保留一段续拍原片，避免接错视频。');
   const missing=(p.value.match(tokenRE)||[]).find(s=>!files.some(a=>a.token===s||a.alias.toLowerCase()===s.toLowerCase()));
   if(missing)return err('缺少对应的参考素材 '+missing);
   let prompt=p.value.trim();
   if(v&&files.length){
     if(mode==='frame'){
       const onlyPictures=files.every(a=>a.kind==='image');
       prompt=(onlyPictures?'以第一张图片':'以[图1]')+'作为第 0 秒的起始帧，保持构图与主体一致。'+prompt;
     }
     if(mode==='ref'&&files.some(a=>a.kind==='image'))prompt='将[图1]和其余素材用作自由参考，不强制设为第一帧。'+prompt
   }
   const data={model:v?'muse-video-2.0':'muse-image-2.0',prompt};
   if(ratio!=='auto')data.aspect_ratio=ratio;
   if(v){
     const seconds=videoSeconds(p.value.trim(),el('Sec').value);
     if(seconds!==null&&(seconds<4||seconds>30))return err('视频时长为 4 到 30 秒。');
     if(seconds)data.duration=seconds;
     if(mode==='edit'||mode==='extend')data.video_mode=mode;
     if(el('Res').value.trim())data.resolution=el('Res').value.trim()
   }
   const tags=currentTags();
   const extra=[el('Extra').value.trim(),tags.Shot&&'镜头运动：'+tags.Shot,tags.Style&&'视觉风格：'+tags.Style].filter(Boolean);
   if(extra.length)data.extra=extra.join('，');
   if(el('Timeout').value)data.timeout=+el('Timeout').value;
   freeze(true,'正在准备素材');
   if(matchMedia('(max-width:780px)').matches)el('Screen').scrollIntoView({behavior:'smooth',block:'center'});
   try{
     // The API accepts mixed data URLs in images and retains their order.
     if(files.length){data.images=[];for(let a of files)data.images.push(await encode(a))}
     if(updating)throw Error('正在更新服务，请稍后再试');
     if(rev!==revision)throw Error('素材已变化，请确认后提交');
     el('Busy').querySelector('b').textContent='正在提交任务';
     const job=await submitOnce(k,data);
     if(!job.id)throw Error('未收到任务编号，请先查看任务记录');
     data.images=null;
     track({kind:k,id:job.id,start:job.start||Date.now(),signature:job.signature})
   }catch(e){freeze(false);err(e.message+'。如已提交，请先检查任务记录，避免重复生成。')}
 }
 el('Go').onclick=submit;
 document.addEventListener('keydown',e=>{if(!e.repeat&&active()&&!modal.open&&!e.isComposing&&(e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();submit()}});
 let statusRequest=0;
 async function status(){
   const id=++statusRequest;
   try{let r=await api('/readyz',{signal:AbortSignal.timeout(8000),cache:'no-store'});if(id!==statusRequest)return;$('onboard').hidden=!!r.accounts;el('Online').textContent=r.accounts?'账号池 · '+r.accounts+' 个启用账号':'账号池 · 未添加账号';el('Online').classList.toggle('ok',!!r.accounts)}
   catch{if(id!==statusRequest)return;el('Online').textContent='未连接 · 点击检查账号';el('Online').classList.remove('ok')}
 }
 function defaults(){
   const pref=mvPreferences();
   kind=pref.kind||'video';ratio=validRatio(pref.aspectRatio);
   setSeconds(pref.timeMode?pref.time:'');
   if(refs.some(a=>a.kind==='image'))mode=pref.mode||'ref';
 }
 defaults();window.applyPrefs=()=>{defaults();settings()};
 const draftKey='mv.draft.v1';
 let savedKeys=[],expectedRefs=0,restoring=false;
 // One immutable blob per file. Reordering the draft only changes its session manifest.
 function draftFiles(action){
   return new Promise((resolve,reject)=>{
     const req=indexedDB.open('mv-studio-drafts',1);
     req.onupgradeneeded=()=>req.result.createObjectStore('files').createIndex('at','at');
     req.onblocked=()=>reject(Error('素材草稿存储被占用'));
     req.onerror=()=>reject(req.error);
     req.onsuccess=()=>{
       const db=req.result;
       try{
         const tx=db.transaction('files','readwrite'),store=tx.objectStore('files');
         const expired=store.index('at').openKeyCursor(IDBKeyRange.upperBound(Date.now()-86400000));
         expired.onsuccess=()=>{const c=expired.result;if(c){store.delete(c.primaryKey);c.continue()}};
         const reads=action(store);
         tx.oncomplete=()=>resolve(reads?.map(op=>op.result));
         tx.onabort=()=>reject(tx.error)
       }catch(e){reject(e)}
       finally{db.close()}
     }
   })
 }
 function persist(){
   if(restoring)return;
   try{
     sessionStorage.setItem(draftKey,JSON.stringify({kind,tags:selectedTags,aspectRatio:ratio,prompt:p.value,timeMode:true,sec:el('Sec').value,
       extra:el('Extra').value,res:el('Res').value,timeout:timeoutField.value,mode,files:refs.length,expectedRefs,keys:savedKeys}))
   }catch{err('无法保存工作台草稿，请在刷新前保留提示词。')}
 }
 async function storeRefs(){
   const fresh=refs.filter(a=>!a.draftId);
   for(const a of fresh)a.draftId=crypto.randomUUID();
   const next=refs.map(a=>a.draftId),removed=savedKeys.filter(id=>!next.includes(id));
   savedKeys=next;
   persist();
   if(!fresh.length&&!removed.length)return;
   try{
     await draftFiles(store=>{
       for(const {draftId,file,name,type} of fresh)store.put({at:Date.now(),file,name,type},draftId);
       for(const id of removed)store.delete(id)
     })
   }catch{
     for(const a of fresh)delete a.draftId;
     err('无法保存素材草稿，刷新后需重新选择素材。')
   }
 }
 function showMissingRefs(){
   document.querySelector('.draftHint')?.remove();
   if(!expectedRefs)return;
   if(refs.length>=expectedRefs){expectedRefs=0;return}
   const tip=node('div','draftHint','草稿有 '+(expectedRefs-refs.length)+' 份素材未恢复，请重新添加并核对顺序。');
   tip.append(button(refs.length?'使用当前素材':'改为纯文字',null,()=>{
     expectedRefs=0;tip.remove();err('');
     if(!refs.length){p.value=p.value.replace(tokenRE,'');updatePrompt()}
     persist()
   }));
   el('Drop').after(tip)
 }
 async function restoreRefs(d){
   restoring=true;pending++;lock();
   try{
     if(!Array.isArray(d.keys)||d.keys.length!==d.files||new Set(d.keys).size!==d.files||
        !d.keys.every(id=>typeof id==='string'&&id.length===36))throw Error();
     const items=await draftFiles(store=>d.keys.map(id=>store.get(id)));
     if(items.some(item=>!item||Date.now()-item.at>=86400000))throw Error();
     let total=0;
     for(const {file,name,type} of items){
       if(!(file instanceof Blob)||!file.size||file.size>40*MiB||(total+=file.size)>100*MiB||
          typeof name!=='string'||!Object.values(mime).includes(type))throw Error()
     }
     savedKeys=d.keys;
     for(const {file,name,type} of items)refs.push({file,name,type,draftId:savedKeys[refs.length],url:URL.createObjectURL(file),
       kind:type.startsWith('application/')?'document':type.split('/')[0]});
     number();mode=d.mode;revision++
   }catch{
     expectedRefs=Math.max(expectedRefs,d.files);savedKeys=[]
   }finally{
     restoring=false;pending--;renderRefs();settings()
   }
 }
 window.addEventListener('pagehide',persist);
 try{
   const d=JSON.parse(sessionStorage.getItem(draftKey)||'null');
   if(d){
     hydrateTags(d.tags);kind=d.kind==='image'?'image':'video';if(d.aspectRatio)ratio=validRatio(d.aspectRatio);
     p.value=typeof d.prompt==='string'?d.prompt:'';el('Extra').value=typeof d.extra==='string'?d.extra:'';
     if(d.timeMode)setSeconds(d.sec);el('Res').value=typeof d.res==='string'?d.res:'';
     timeoutField.value=d.timeout||'';
     updatePrompt();
     expectedRefs=Number.isInteger(d.expectedRefs)&&d.expectedRefs>0&&d.expectedRefs<=10?d.expectedRefs:0;
     if(Number.isInteger(d.files)&&d.files>0&&d.files<=10){
       queue=restoreRefs(d)
     }else showMissingRefs()
   }
 }catch{}
 // Sweep abandoned tabs even when the current tab has no draft.
 if(!restoring)draftFiles(()=>{}).catch(()=>{});
 settings();recent();status();setInterval(status,30000);
 window.openJob=t=>{
   if(busy)return toast('当前正在跟踪另一条任务');
   if(!mvActive(t.status))display(result(t,t.kind));
   else track({kind:t.kind,id:t.id,start:t.created_at*1000})
 };
 window.mvChatTools={videoSeconds,mime,encode,result,pathFor,submitOnce,clearSignature,request};
 window.mvStudioBusy=()=>busy||thinking||pending>0;
 window.mvAPI=api;window.mvReuse=reuse;window.mvRecent=recent;window.mvStatus=status;window.mvToast=toast;
 const last=savedJob();
 if(last)track(last);
 else if(!busy)resumeOffer();
 async function resumeOffer(){
   try{
     const current=(await api('/admin/tasks?limit=50')).tasks?.filter(t=>t?.id&&mvActive(t.status)&&['video','image'].includes(t.kind));
     if(!current?.length||busy||el('Status').textContent)return;
     const t=current[0];
     el('Status').replaceChildren(node('p','',current.length+' 个任务仍在后台运行'),button('继续查看最近任务','history',()=>{if(!busy)track({kind:t.kind,id:t.id,start:t.created_at*1000})}))
   }catch{}
 }
})();
