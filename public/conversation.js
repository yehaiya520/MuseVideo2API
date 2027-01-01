'use strict';
(()=>{
 const root=document.querySelector('.mc');
 const {mime,encode,result,pathFor,clearSignature,request}=window.mvChatTools;
 const api=window.mvAPI, q=s=>root.querySelector(s);
 root.innerHTML=`
 <div class="mc-top"><button data-act="menu" aria-expanded="false">聊天</button>
 <div class="mc-head"><button type="button" class="mc-avatar" aria-label="打开 Muse 任务动态" aria-controls="mcInspector">
 <i class="mc-disc" aria-hidden="true"><i class="mc-figure"><img src="./nailong.png" alt=""><i class="mc-gaze"></i></i></i>
 <span>Muse</span></button></div><div class="mc-shortcuts"><button data-act="find" aria-label="搜索消息">搜索</button>
 <button data-act="library">作品库</button></div></div>
 <div class="mc-pop" hidden><button data-act="context">对话记忆</button><button data-act="export">导出文字记录</button><button data-act="clear">清空本机记录</button></div>
 <div class="mc-feed"><div class="mc-list" role="log" aria-label="聊天消息"></div></div>
 <div class="mc-dock"><button class="mc-jump" hidden>回到最新 ↓</button>
 <div class="mc-alert" role="status"></div>
 <form class="mc-box">
 <button type="button" class="mc-pin" data-act="memory" hidden></button>
 <div class="mc-quote" hidden></div><div class="mc-strip" hidden></div>
 <div class="mc-opts" hidden>
 <select aria-label="提示词预设" title="全部通过 Muse 对话发送，预设仅补充你选择的要求" id="mcMode"><option value="auto">Muse 原生</option><option value="image">生成图片</option><option value="video">生成视频</option><option value="extend">续拍视频</option></select>
 <select aria-label="画面比例" id="mcRatio"><option value="">自动比例</option><option>16:9</option><option>9:16</option><option>1:1</option><option>4:3</option><option>3:4</option><option>21:9</option></select>
 <select aria-label="视频时长" id="mcSec"></select><span class="mc-hint"></span>
 <span class="mc-reference" hidden><span></span><button type="button" id="mcOmit" aria-label="取消自动引用">×</button></span>
 <button type="button" id="mcReferenceAction" hidden></button>
 </div>
 <div class="mc-bar"><input type="file" multiple hidden><button type="button" data-act="add" aria-label="附加文件"></button>
 <textarea aria-label="消息" rows="1" placeholder="消息"></textarea>
 <button type="button" data-act="tools" aria-label="创作选项"></button>
 <button type="button" data-act="dictate" aria-label="语音输入下一条消息" hidden></button>
 <button disabled type="submit" data-act="send" aria-label="发送"></button></div></form></div>
 <dialog class="mc-light"></dialog>`;
 const icons={playMedia:'M6 4.5Q6 2 8.3 3.4L21 10.8Q23 12 21 13.2L8.3 20.6Q6 22 6 19.5Z',pauseMedia:'M6 4h4v16H6zM15 4h4v16h-4z',save:'M12 2v13m-5-5 5 5 5-5M4 9H3v10q0 2 2 2h14q2 0 2-2V9h-1',dots:'M4 12h.01M12 12h.01M20 12h.01',volume:'M3 9h4l5-4v14l-5-4H3ZM16 8q3 4 0 8M19 5q5 7 0 14',silent:'M3 9h4l5-4v14l-5-4H3Zm13 0 6 6m0-6-6 6',tasks:'M9 6h12M9 12h12M9 18h12M3 6h1M3 12h1M3 18h1',check:'M12 2l8 3v7q0 7-8 10-8-3-8-10V5zM8 12l3 3 5-6',identity:'M4 12a8 8 0 0 1 16 0v3M4 16v-2M7 19v-7a5 5 0 1 1 10 0v5l1 3M11 21l-1-5v-4a2 2 0 0 1 4 0v4l1 5',mail:'M3 5h18v14H3zM3 6l9 7 9-7M3 19l6-8m6 0 6 8',pending:'M20 12a8 8 0 1 1-8-8',find:'M17 17l4 4M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',menu:'M3 6h18M3 12h18M3 18h18',library:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',add:'M12 4v16M4 12h16',sliders:'M3 7h5m4 0h9M3 17h10m4 0h4M8 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0',send:'M12 20V4M4 12l8-8 8 8',mic:'M9 5a3 3 0 1 1 6 0v6a3 3 0 1 1-6 0zM5 10v1a7 7 0 0 0 14 0v-1M12 18v4',stop:'M6 6h12v12H6z',reply:'M10 5l-7 6 7 6v-4c6 0 9 1 11 6-1-8-4-10-11-10z',copy:'M8 8h12v13H8zM4 16V3h12',close:'M6 6l12 12M6 18L18 6'};
 Object.assign(icons,{
   panel:'M4 3h16q2 0 2 2v14q0 2-2 2H4q-2 0-2-2V5q0-2 2-2Zm3 4v10M5 7v10',
   bold:'M6 4h8a4 4 0 0 1 0 8H6Zm0 8h9a4 4 0 0 1 0 8H6Z',
   italic:'M10 4h9M5 20h9M14.5 4l-5 16',
   numbers:'M9 6h12M9 12h12M9 18h12M3 4h1v4M3 11q2-2 2 0l-2 2h2M3 16h2l-1 2q2 0 1 2H3',
   pdf:'M14 2H5v20h14V7Zm0 0v6h5M3 17l4-6 3 5 3-2 6 2',
   printer:'M6 9V3h12v6M6 17H2V9h20v8h-4M6 14h12v7H6Zm12-2h.2',
   trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
   source:'M7 7l-5 5 5 5m10-10 5 5-5 5M14 3l-4 18',
   chevron:'M4.5 8.5 12 16l7.5-7.5',
   clockHands:'M12 5v7H6',
   bell:'M5 16Q4 16 5 14L6 12L6.5 8A5.5 5.5 0 0 1 17.5 8L18 12L19 14Q20 16 19 16ZM10 18a2 2 0 0 0 4 0',
   scheduled:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 6v6l4 2',
   note:'M7 2h10q3 0 3 3v14q0 3-3 3H7q-3 0-3-3V5q0-3 3-3ZM8 8h8m-8 5h5',
   screen:'M5 3h14q3 0 3 3v9q0 3-3 3H5q-3 0-3-3V6q0-3 3-3ZM10 18v3m4-3v3m-7 0h10',
   pencil:'m4 20 1.4-5.2L16.7 3.5a2.7 2.7 0 0 1 3.8 3.8L9.2 18.6 4 20Zm10.7-14.5 3.8 3.8',
   bolt:'M13.8 4 6.7 13H11l-.8 7 7.1-9H13z',
   list:'M8 6h13M8 12h13M8 18h13M3 6h.4M3 12h.4M3 18h.4',
   shield:'M12 2.2 20 4v8c0 5-4.6 8.1-8 9.8-3.4-1.7-8-4.8-8-9.8V4zM9 12l2.4 2.2 4-5',
   print:'M3.5 6.7a10 10 0 0 1 16.4-1.1M4 19c-1-3-1.4-6.6-.3-9a8.6 8.6 0 0 1 16.4 2.2M8 22c-1.5-2.2-2.4-6.7-1.7-10.1a5.8 5.8 0 0 1 11.5.6q.3 3.8 3 6M12.1 22c-1.8-1.9-3.2-6-2.7-9.3a2.7 2.7 0 0 1 5.4.2q.5 5 4 8M12 13q.5 5.7 4 9',
   envelope:'M6 4h12q4 0 4 4v8q0 4-4 4H6q-4 0-4-4V8q0-4 4-4Zm-3 2 7.3 6.5q1.7 1.4 3.4 0L21 6M3 18l6-6.4M21 18l-6-6.4',
   completed:'M21.3 12A9.3 9.3 0 1 1 2.7 12a9.3 9.3 0 1 1 18.6 0ZM8 12.5l3 3.4 5-7.4',
   research:'M11 21a9.5 9.5 0 1 1 10.5-10.5M2.6 12h7.2M11 21c-4-4-4-15 1-18.5q2.7 2 3.4 6M19.9 16a3.9 3.9 0 1 1-7.8 0 3.9 3.9 0 0 1 7.8 0ZM19 19l3 3',
   failed:'M21.3 12A9.3 9.3 0 1 1 2.7 12a9.3 9.3 0 1 1 18.6 0ZM12 7.6v5.2m0 3v.4',
   tools:'M14 6a5 5 0 0 1 6-4l-3 3 2 2 3-3a5 5 0 0 1-6 6l-2 2M10 14l-6 7a2 2 0 0 1-2-3l6-6M3 2l4 2v2l9 9 2-1 4 5-3 3-5-4 1-2-9-9H4Z',
   active:'M9 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0Zm12 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM9 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0Zm12 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM8 8l8 8'
 });
 function glyph(name){
   const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
   svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');
   svg.innerHTML='<path d="'+icons[name]+'" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>';
   return svg
 }
 const act=name=>q('[data-act="'+name+'"]');
 for(const b of root.querySelectorAll('[data-act]')){
   const symbol=b.dataset.act==='tools'?'sliders':b.dataset.act;
   if(icons[symbol])b.prepend(glyph(symbol));
   b.title=b.ariaLabel||b.textContent
 }
 const node=(tag,cls='',text='')=>{const n=document.createElement(tag);n.className=cls;n.textContent=text;return n};
 const warn=s=>{
   const area=q('.mc-picker[open] .mc-alert')||q('.mc-alert');area.textContent=s
 };
 function button(label,fn,icon){
   const b=node('button');b.type='button';b.title=label;b.ariaLabel=label;
   b.append(icon?glyph(icon):label);b.onclick=()=>Promise.resolve().then(fn).catch(e=>warn(e.message));return b
 }
 const list=q('.mc-list'),feed=q('.mc-feed'),box=q('form'),input=q('textarea'),files=q('input'),mode=q('#mcMode'),ratio=q('#mcRatio'),sec=q('#mcSec'),send=act('send');
 let schedulePopup=null,scheduleDraft=null;
 const labels={image:'图片',video:'视频',chat:'对话',extend:'续拍视频'};
 const prefsKey='mv.chat.memory';
 function memory(){
   try{
     const data=JSON.parse(localStorage.getItem(prefsKey));
     return {brief:typeof data?.brief==='string'?data.brief:'',since:Number.isFinite(data?.since)?data.since:0}
   }catch{return {}}
 }
 function showMemory(){
   const {brief,since}=memory(),pin=act('memory');
   pin.hidden=!brief&&!since;
   pin.textContent=brief?'已固定 · '+brief.slice(0,30)+(brief.length>30?'…':''):'已隔开早期上下文';
   pin.title='查看或修改对话记忆'
 }
 function editMemory(){
   const d=node('dialog','mc-search mc-memory'),head=node('div','mc-search-head');
   const field=node('textarea'),prefs=memory(),check=node('input');
   check.type='checkbox';check.checked=!!prefs.since;
   const reset=node('label');
   reset.append(check,prefs.since?' 保持早期消息隔离':' 从下一条起不再引用之前的历史和素材');
   field.maxLength=1000;field.value=prefs.brief||'';field.ariaLabel='固定创作要求';
   field.placeholder='例如，主角是绿眼睛的黄色毛绒公仔，场景为暖色摄影棚。';
   head.append(node('strong','','对话记忆'),button('关闭记忆',()=>d.close(),'close'));
   d.append(head,node('p','','对话默认带上最近的成功消息。换号后，任务会重新发送需要的要求和引用素材，不会同步官网聊天记录。'),
     node('strong','','固定创作要求'),field,node('p','','保存在此浏览器。每次提问和生成都会发送给当前可用账号，请勿填写敏感信息。'),reset,
     button('保存设置',()=>{
       localStorage.setItem(prefsKey,JSON.stringify({brief:field.value.trim(),since:check.checked?(prefs.since||Date.now()):0}));
       d.close();showMemory();update()
     }));
   root.append(d);d.onclose=()=>d.remove();d.showModal();field.focus()
 }
 act('memory').onclick=act('context').onclick=editMemory;
 window.addEventListener('storage',e=>{if(e.key===prefsKey){showMemory();update()}});
 showMemory();
 const Speech=window.SpeechRecognition||window.webkitSpeechRecognition;
 const canRecord=!!(navigator.mediaDevices?.getUserMedia&&window.MediaRecorder);
 const canDictate=!!Speech||canRecord;
 let omit=false,rows=[],refs=[],quote=null,busy=false,tools=false,controller,voice,db,loaded=false;
 let liveKey='',ending=false,activeTurn=null;
 const readyLink=node('div','mc-ready-link');
 readyLink.hidden=true;readyLink.setAttribute('role','status');
 q('.mc-dock').prepend(readyLink);
 function announceResult(r){
   if(!r.output||rows.at(-1)===r&&!r.followups?.length)return;
   const hide=()=>{readyLink.hidden=true;readyLink.replaceChildren()};
   const view=button(labels[r.output.kind]+'已就绪 · 查看作品',()=>{hide();locateTask(r)});
   view.prepend(glyph('completed'));
   readyLink.replaceChildren(view,button('关闭作品提示',hide,'close'));readyLink.hidden=false
 }
 const urls=new Map(),url=a=>{
   // Repaired historical blobs may still be in the one-hour preview cache.
   if(a.kind==='image'&&/^\/studio-task-media\/[a-f0-9]{40}\.\w+$/.test(a.url))return a.url+'?original=1';
   if(a.url)return a.url;
   if(!urls.has(a.file))urls.set(a.file,URL.createObjectURL(a.file));
   return urls.get(a.file)
 };
 const documentTypes={pdf:'application/pdf',txt:'text/plain',csv:'text/csv',tsv:'text/tab-separated-values',
   json:'application/json',srt:'text/plain',vtt:'text/vtt',xlsx:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
   pptx:'application/vnd.openxmlformats-officedocument.presentationml.presentation',docx:mime.docx,
   zip:'application/zip',ods:'application/vnd.oasis.opendocument.spreadsheet',odt:'application/vnd.oasis.opendocument.text',odp:'application/vnd.oasis.opendocument.presentation'};
 const fileExt=name=>name.split('.').pop().toLowerCase();
 sec.add(new Option("自动",""));sec.title="未指定秒数时由 Muse 决定";
 for(let i=4;i<=30;i++)sec.add(new Option(i+' 秒',i));
 sec.value='';
 function transaction(action){
   return new Promise((ok,no)=>{
     const tx=db.transaction('turns','readwrite'),op=action(tx.objectStore('turns'));
     tx.oncomplete=()=>ok(op.result);tx.onabort=()=>no(tx.error)
   })
 }
 async function save(row){
   if(!db)return;
   try{await transaction(s=>s.put(row))}catch{warn('本机存储空间不足，本轮仅保留到页面关闭。')}
 }
 function lastAsset(kind){
   const since=memory().since||0;
   for(let i=rows.length-1;i>=0;i--){
     const r=rows[i];
     if(r.time<=since)break;
     if(r.error||(!r.answer&&!r.output&&!r.widgets?.length))continue;
     if(r.output&&(!kind||r.output.kind===kind))return r.output;
     const asset=r.attachments.find(a=>!kind||a.kind===kind);
     if(asset)return asset
   }
 }
 // Presets describe the request. Only Muse chooses which tools to run.
 const presetOf=value=>['image','video','extend'].includes(value)?value:'auto';
 const turnPreset=r=>r.params?.video_mode==='extend'?'extend':presetOf(r.preset||r.kind);
 function plan(skip=omit){
   const k=presetOf(mode.value);
   const use=quote?.asset||(!skip&&!refs.length&&k==='extend'?lastAsset('video'):null);
   return {k,use}
 }
 function presetText(prompt,k,params){
   if(!['image','video','extend'].includes(k))return prompt;
   const parts=[prompt];
   if(k==='extend')parts.push('续拍视频，保留原片');
   else if(k==='image'&&!/图|画|照片|插绘|image/i.test(prompt))parts.push('生成图片');
   else if(k==='video'&&!/视频|短片|动画|video/i.test(prompt))parts.push('生成视频');
   if(params.aspect_ratio)parts.push(params.aspect_ratio+'宽高比');
   if(params.duration)parts.push((k==='extend'?'新增':'')+params.duration+'秒');
   return parts.filter(Boolean).join('，')
 }
 const requestedSeconds=t=>window.mvChatTools.videoSeconds(t,sec.value);
 const lengths=new Map();
 function update(){
   const {k,use}=busy?{k:'auto'}:plan(),has=!!input.value.trim()||!!(refs.length||quote?.asset);
   files.accept='';
   if(!has)clearVoiceUndo();
   q('.mc-opts').hidden=busy||!tools&&k==='auto'&&!use;
   ratio.hidden=k==='auto';sec.hidden=!['video','extend'].includes(k);
   const hint=q('.mc-opts .mc-hint');
   hint.textContent='';
   if(k==='extend'){
     const original=[use,...refs].find(a=>a?.kind==='video');
     const duration=original&&lengths.get(url(original)),added=requestedSeconds(input.value.trim());
     hint.textContent=!original?'请选择续拍原片':!added?'保留原片 · 新增时长按提示词或由 Muse 决定':duration?
        '原片 '+Number(duration.toFixed(1))+' 秒 ＋ 新增 '+added+' 秒 · 预计 '+Number((duration+added).toFixed(1))+' 秒':
        '保留原片 · 新增 '+added+' 秒';
   }
   const chip=q('.mc-reference'),action=q('#mcReferenceAction');
   chip.hidden=!use||!!quote?.asset;
   if(!chip.hidden){
     chip.firstElementChild.textContent='引用上次'+(labels[use.kind]||'附件');
     q('#mcOmit').title=use.name+' · 取消引用'
   }
   const candidate=!busy&&omit&&!refs.length&&!quote?plan(false):null;
   action.hidden=!candidate?.use;
   if(!action.hidden){
     action.textContent='恢复自动引用';
     q('.mc-opts').hidden=false
   }
   const follow=busy&&has&&!voice;
   const state=follow?'send':busy||voice?'stop':!has&&canDictate?'mic':'send';
   const blocked=busy?ending||(!has&&!controller&&!liveKey):!has&&!canDictate;
   send.disabled=!loaded||(voice?voicePanel.dataset.state==='ending':blocked);
   send.className=state;
   send.title=send.ariaLabel=voice?'结束语音输入':follow?'补充到当前对话':busy?
     (controller?'停止回复':liveKey?'请求停止生成':'等待连接 Muse，可输入补充消息'):state==='mic'?'语音输入一条消息':'发送';
   act('dictate').hidden=!loaded||!canDictate||!!voice||state==='mic';
   act('dictate').title=act('dictate').ariaLabel=busy?'语音输入下一条消息':'继续语音输入';
   input.placeholder=voice?'语音输入':busy?'继续补充消息':'消息';
   if(scheduleDraft&&!input.value.startsWith(scheduleDraft.prefix))scheduleDraft=null;
   act('tools').hidden=busy||!!scheduleDraft;
   act('tools').setAttribute('aria-expanded',String(!q('.mc-opts').hidden));
   send.replaceChildren(glyph(state));
   input.style.height='auto';input.style.height=Math.min(input.scrollHeight,innerHeight*.22)+'px'
 }
 let pinned=true,lastTop=0;
 function bottom(){
   pinned=true;feed.scrollTop=feed.scrollHeight;
   lastTop=feed.scrollTop;q('.mc-jump').hidden=true
 }
 function locate(el){
   pinned=false;
   el?.scrollIntoView({block:'center'});
   el?.animate([{opacity:.4},{opacity:1}],400)
 }
 const near=()=>feed.scrollHeight-feed.scrollTop-feed.clientHeight<36;
 // Media dimensions arrive asynchronously. Follow only while reading the latest turn.
 const layout=new ResizeObserver(()=>{
   if(!feed.clientHeight)return;
   if(pinned)bottom();else updateJump()
 });
 layout.observe(list);layout.observe(feed);
 let scrollFrame=0;
 feed.onscroll=()=>{
   if(!feed.clientHeight)return;
   // A delayed scroll event from bottom() may arrive after a new image expanded.
   // Detach only when the reader moves upward, never on content growth.
   if(near())pinned=true;
   else if(feed.scrollTop<lastTop-1)pinned=false;
   lastTop=feed.scrollTop;updateJump()
 };
 function updateJump(){
   cancelAnimationFrame(scrollFrame);
   scrollFrame=requestAnimationFrame(()=>{
     const jump=q('.mc-jump');jump.hidden=near();if(jump.hidden)return;
     const edge=feed.getBoundingClientRect().bottom;
     let count=0;
     for(let n=list.lastElementChild;n&&n.getBoundingClientRect().top>=edge;n=n.previousElementSibling)
       if(n.classList.contains('mc-row'))count++;
     jump.textContent=count?count+' 条消息  ↓':'回到最新  ↓'
   })
 };q('.mc-jump').onclick=bottom;
 function media(a,small=false,lazy=false){
   if(a.kind==='document'||(small&&a.kind==='audio'))return node('span','',a.name);
   const m=node(a.kind==='image'?'img':a.kind);
   if(lazy&&(a.kind==='image'||small))m.setAttribute('loading','lazy');
   m.preload=lazy&&!small?'none':'metadata';m.alt=a.name;m.controls=!small;m.playsInline=true;
   m.onerror=()=>m.replaceWith(node('span','mc-hint','附件无法预览'));
   if(a.kind==='video')m.addEventListener('loadedmetadata',()=>{
     if(Number.isFinite(m.duration)){lengths.set(m.src,m.duration);if(loaded&&plan().k==='extend')update()}
   },{once:true});
   if(!small&&a.kind==='image')m.onclick=()=>{const d=q('dialog');d.replaceChildren(m.cloneNode());d.showModal()};
   if(!small&&['video','audio'].includes(a.kind))m.onplay=()=>{
     for(const other of list.querySelectorAll('audio,video'))if(other!==m&&!other.paused)other.pause()
   };
   m.src=url(a);return m
 }
 q('dialog').onclick=()=>q('dialog').close();
 function attachmentThumb(a,sent=false,lazy=false){
   if(!['image','video'].includes(a.kind))return media(a,true);
   const video=a.kind==='video',thumb=media(a,true,lazy);
   const b=button((video?'播放视频 ':'预览图片 ')+a.name,()=>previewAttachment(a,sent&&video?thumb:null));
   b.className='mc-thumb';b.setAttribute('aria-haspopup','dialog');
   thumb.setAttribute('aria-hidden','true');
   thumb.onerror=()=>{thumb.hidden=true;b.title=a.name+' · 暂无缩略图';if(!video)b.append('图片')};
   b.replaceChildren(thumb);
   if(video)b.append(node('i','mc-play-mark'));
   return b
 }
 // Group the display only. Never sort the stored array or use the visual
 // position to identify a file (several references may have the same name).
 function sentAttachments(host,assets,lazy,tools){
   const gallery=node('div','mc-refs');
   const groups={image:[],video:[],other:[]};
   assets.forEach((a,i)=>{
     const kind=['image','video'].includes(a.kind)?a.kind:'other';
     groups[kind].push({a,i})
   });
   for(const [kind,group] of Object.entries(groups)){
     for(let start=0;start<group.length;){
       const left=group.length-start;
       // Balance the last four photos as two pairs rather than a lone fourth.
       const count=Math.min(left,kind==='image'&&left!==4?3:2);
       const row=node('div','mc-ref-row '+kind);
       row.style.setProperty('--cols',count);
       for(const {a,i} of group.slice(start,start+count)){
         const cell=node('div','mc-ref-cell'),item=node('div','mc-ref-item');
         item.setAttribute('role','group');item.ariaLabel='素材 '+(i+1)+' · '+a.name;
         const view=kind==='other'?attachmentView(a,lazy):attachmentThumb(a,true,lazy);
         item.append(view);
         if(tools){
           const more=button('素材 '+(i+1)+' 操作',null,'dots'),menu=node('div');
           more.className='mc-ref-more';
           item.append(more);tools(menu,a,view.querySelector('video'));
           menu.firstElementChild.autofocus=true;
           popup(more,menu)
         }else if(a.kind==='document'&&view.tagName==='SPAN')item.append(download(a));
         cell.append(item);row.append(cell)
       }
       gallery.append(row);start+=count
     }
   }
   host.append(gallery)
 }
 function attachmentView(a,lazy){
   return a.kind==='document'&&a.file instanceof File&&Object.hasOwn(documentTypes,fileExt(a.name))&&
     a.file.type===documentTypes[fileExt(a.name)]?originalCard(a):media(a,false,lazy)
 }
 function previewAttachment(a,source){
   closePreview();
   const video=a.kind==='video',d=node('dialog','mc-attachment-preview');
   const head=node('div','mc-attachment-head'),stage=node('div','mc-attachment-stage');
   const player=media(a),name=node('strong','',a.name);
   name.title=a.name;head.append(name);d.ariaLabel=(video?'视频预览 ':'图片预览 ')+a.name;
   let zoom;
   if(video){
     root.querySelectorAll('audio,video').forEach(v=>{if(!v.paused)v.pause()});
     if(source){
       const capture=button('取当前帧',async()=>{await frame(player);d.close()});
       capture.disabled=true;player.onloadeddata=()=>{capture.disabled=false};
       head.append(capture)
     }
   }else{
     const toggle=()=>{
       const actual=stage.classList.toggle('actual');
       zoom.textContent=actual?'适应窗口':'原尺寸';
       zoom.ariaLabel=zoom.title=zoom.textContent;
       stage.scrollLeft=(stage.scrollWidth-stage.clientWidth)/2;
       stage.scrollTop=(stage.scrollHeight-stage.clientHeight)/2
     };
     zoom=button('原尺寸',toggle);zoom.disabled=true;head.append(zoom);
     player.onload=()=>{zoom.disabled=false};
     player.onclick=()=>{if(!zoom.disabled)toggle()}
   }
   player.onerror=()=>{
     zoom?.remove();
     stage.replaceChildren(node('p','',video?'视频无法播放，请检查文件或浏览器支持的格式。':'图片无法显示，请检查文件格式或重新选择。'))
   };
   head.append(button('关闭预览',()=>d.close(),'close'));stage.append(player);d.append(head,stage);
   d.onclick=e=>{if(e.target===d)d.close()};
   d.onclose=()=>{
     if(source?.isConnected&&player.readyState>=2)source.currentTime=player.currentTime;
     if(video){player.pause();player.onerror=null;player.removeAttribute('src');player.load()}
     d.remove()
   };
   root.append(d);d.showModal();
   // Start in the click gesture. Native controls remain available if playback is blocked.
   if(video)player.play().catch(e=>{
     if(e.name==='NotAllowedError'&&d.open)name.textContent='请点击播放器中的播放按钮'
   })
 }
 // Keep text and small controls synchronous. Write large files only when the tray changes.
 const draftKey='draft:'+(sessionStorage['mv.chat.tab']||=crypto.randomUUID());
 let draftRevision='';
 const remember=()=>{
   if(!loaded)return;
   try{
     sessionStorage.setItem('mv.chat.draft',input.value);
     sessionStorage.setItem('mv.chat.options',JSON.stringify({mode:mode.value,ratio:ratio.value,timeMode:true,seconds:sec.value,omit,tools,draftRevision,fileCount:refs.length,hasQuote:!!quote,hasFiles:!!(refs.length||quote)}))
   }catch{warn('草稿未能保存，请勿刷新。')}
 };
 // Keep the original file and preview nodes alive during a move. Until
 // release, only the visual gap changes, never the draft or the send order.
 const strip=q('.mc-strip'),orderStatus=node('span','mc-sort-status');
 orderStatus.setAttribute('role','status');strip.after(orderStatus);
 let sorting=null,skipPreview=false;
 function moveAttachment(from,to){
   if(from===to||!refs[from]||!refs[to])return;
   const chip=strip.children[from],anchor=strip.children[to+(to>from?1:0)]||null;
   const focus=chip.firstElementChild;
   if(strip.moveBefore)strip.moveBefore(chip,anchor);
   else strip.insertBefore(chip,anchor);
   const [asset]=refs.splice(from,1);
   refs.splice(to,0,asset);
   saveTray();update();
   focus.focus({preventScroll:true});
   chip.scrollIntoView({inline:'nearest',block:'nearest'});
   orderStatus.textContent=asset.name+' 已移到第 '+(to+1)+' 位，共 '+refs.length+' 个附件'
 }
 function finishSort(commit=false){
   const d=sorting;
   if(!d)return;
   sorting=null;
   if(d.handle.hasPointerCapture(d.id))d.handle.releasePointerCapture(d.id);
   if(!d.moving)return;
   cancelAnimationFrame(d.frame);
   strip.classList.remove('sorting');
   d.chip.classList.remove('moving');
   for(const el of strip.children)el.style.removeProperty('translate');
   strip.style.removeProperty('--slot-x');strip.style.removeProperty('--slot-w');
   if(commit&&d.valid)moveAttachment(d.from,d.to)
 }
 function drawSort(){
   const d=sorting;
   if(!d?.moving)return;
   const rect=strip.getBoundingClientRect();
   d.valid=d.y>=rect.top-20&&d.y<=rect.bottom+20;
   const speed=d.x<rect.left+32?-1:d.x>rect.right-32?1:0;
   if(speed&&d.valid){
     const before=strip.scrollLeft;
     strip.scrollLeft+=speed*12;
     if(before!==strip.scrollLeft)d.frame=requestAnimationFrame(drawSort)
   }
   const x=d.x-rect.left+strip.scrollLeft;
   const {slots,from,width}=d;
   const last=slots.at(-1).right;
   const target=slots.findIndex(s=>x<s.right+d.gap/2);
   const to=d.valid?(target<0?slots.length-1:target):from;
   if(to!==d.to){
     d.to=to;
     const left=to>from?slots[to].right-width:slots[to].left;
     strip.style.setProperty('--slot-x',left+'px');
     slots.forEach(({el},i)=>{
       if(i===from)return;
       const shift=i>from&&i<=to?-1:i<from&&i>=to?1:0;
       el.style.translate=shift*(width+d.gap)+'px'
     })
   }
   const left=d.valid?Math.max(0,Math.min(last-width,x-d.offset)):slots[from].left;
   d.chip.style.translate=(left-slots[from].left)+'px'
 }
 strip.addEventListener('pointerdown',e=>{
   skipPreview=false;
   if(e.button!==0||!e.isPrimary||e.pointerType==='touch'||sorting||refs.length<2)return;
   const chip=e.target.closest('.mc-strip>div');
   if(!chip||chip.lastElementChild.contains(e.target))return;
   const handle=e.target.closest('.mc-thumb')||chip;
   handle.setPointerCapture(e.pointerId);
   sorting={chip,handle,id:e.pointerId,startX:e.clientX,startY:e.clientY}
 });
 function trackSort(e){
   const d=sorting;
   if(!d||d.id!==e.pointerId)return;
   d.x=e.clientX;d.y=e.clientY;
   if(!d.moving){
     if(Math.hypot(d.x-d.startX,d.y-d.startY)<6)return;
     d.moving=skipPreview=true;
     const origin=strip.getBoundingClientRect().left-strip.scrollLeft;
     d.slots=Array.from(strip.children,el=>{
       const r=el.getBoundingClientRect();
       return {el,left:r.left-origin,right:r.right-origin}
     });
     d.from=d.slots.findIndex(s=>s.el===d.chip);
     const slot=d.slots[d.from];
     d.width=slot.right-slot.left;
     d.offset=d.startX-origin-slot.left;
     d.gap=parseFloat(getComputedStyle(strip).columnGap);
     strip.style.setProperty('--slot-w',d.width+'px');
     strip.classList.add('sorting');d.chip.classList.add('moving')
   }
   cancelAnimationFrame(d.frame);
   d.frame=requestAnimationFrame(drawSort)
 }
 strip.addEventListener('pointermove',trackSort);
 strip.addEventListener('pointerup',e=>{
   if(e.pointerId!==sorting?.id)return;
   trackSort(e);
   if(sorting.moving){cancelAnimationFrame(sorting.frame);drawSort()}
   finishSort(true)
 });
 // A captured pointer can still produce a click after dragging, including
 // when the card was returned to its original slot. Keyboard clicks pass.
 strip.addEventListener('click',e=>{
   if(skipPreview&&e.detail){e.preventDefault();e.stopPropagation()}
 },true);
 strip.addEventListener('lostpointercapture',e=>{
   if(e.pointerId===sorting?.id)finishSort()
 });
 strip.addEventListener('keydown',e=>{
   if(sorting||!e.altKey||!['ArrowLeft','ArrowRight'].includes(e.key))return;
   const chip=e.target.closest('.mc-strip>div');
   if(!chip||chip.lastElementChild.contains(e.target))return;
   e.preventDefault();
   const from=Array.prototype.indexOf.call(strip.children,chip);
   moveAttachment(from,from+(e.key==='ArrowLeft'?-1:1))
 });
 window.addEventListener('blur',()=>finishSort());
 window.addEventListener('resize',()=>finishSort());
 window.addEventListener('keydown',e=>{
   if(sorting&&e.key==='Escape'){e.preventDefault();finishSort()}
 });
 let trayFiles=new Set();
 function saveTray(){
   const nextFiles=new Set([...refs,quote?.asset].map(a=>a?.file).filter(Boolean));
   for(const file of trayFiles){
     if(nextFiles.has(file)||!urls.has(file)||rows.some(r=>r.attachments.some(a=>a.file===file)||r.followups?.some(f=>f.attachments?.some(a=>a.file===file))))continue;
     const src=urls.get(file);
     URL.revokeObjectURL(src);urls.delete(file);lengths.delete(src)
   }
   trayFiles=nextFiles;
   if(loaded&&db){
     // The text/options and binary attachments live in different stores.
     // Bind them so an interrupted write cannot resurrect a removed reference.
     draftRevision=refs.length||quote?crypto.randomUUID():'';
     const draft=draftRevision?{time:draftKey,at:Date.now(),refs,quote,revision:draftRevision}:null;
     transaction(s=>draft?s.put(draft):s.delete(draftKey))
       .catch(()=>warn('附件草稿保存失败，请勿刷新。'))
   }
   remember();
 }
 function tray(){
   finishSort();
   saveTray();
   const bar=q('.mc-quote');
   strip.hidden=!refs.length;strip.replaceChildren();
   refs.forEach(a=>{
     const chip=node('div'),thumb=attachmentThumb(a);
     chip.title=a.name;
     if(refs.length>1){
       thumb.tabIndex=0;
       thumb.title=(thumb.title||a.name)+' · 拖动排序，或按 Alt + ← / →';
       thumb.setAttribute('aria-keyshortcuts','Alt+ArrowLeft Alt+ArrowRight')
     }
     chip.append(thumb,button('移除 '+a.name,()=>{
       const index=Array.prototype.indexOf.call(strip.children,chip);
       if(index>=0){refs.splice(index,1);tray()}
     },'close'));strip.append(chip)
   });
   bar.hidden=!quote;bar.replaceChildren();
   if(quote){
     if(quote.asset)bar.append(attachmentThumb(quote.asset));
     const info=node('div','mc-quote-info');
     info.append(node('div','','正在回复 '+quote.name),node('span','',quote.text));
     bar.append(info,button('取消引用',()=>{quote=null;mode.value='auto';omit=true;tray();input.focus()},'close'))
   }
   update()
 }
 function add(items){
   warn('');
   for(const file of items){
     const type=mime[file.name.split('.').pop().toLowerCase()]||file.type||'application/octet-stream';
     if(!file.size){warn('附件为空，请重新选择文件。');continue}
     if(refs.length+Number(!!quote?.asset)>=10||file.size>40*1048576){warn('最多 10 个附件，每个不超过 40 MiB。');break}
     refs.push({name:file.name,file,type,kind:/^(image|video|audio)\//.test(type)?type.split('/')[0]:'document'})
   }
   tray();input.focus()
 }
 act('add').onclick=()=>files.click();files.onchange=()=>{add([...files.files]);files.value=''};
 input.onpaste=e=>{if(e.clipboardData.files.length){e.preventDefault();add(e.clipboardData.files)}};
 root.ondragover=e=>{e.preventDefault();root.classList.add('drag')};
 root.ondragleave=()=>root.classList.remove('drag');
 root.ondrop=e=>{e.preventDefault();root.classList.remove('drag');add(e.dataTransfer.files)};
 act('tools').onclick=()=>{tools=!tools;remember();update()};
 q('#mcOmit').onclick=q('#mcReferenceAction').onclick=()=>{warn('');omit=!omit;remember();update();input.focus()};
 mode.onchange=()=>{
   if(mode.value!=='extend')omit=false;
   remember();update()
 };
 ratio.onchange=sec.onchange=input.oninput=()=>{remember();update()};
 input.addEventListener('input',clearVoiceUndo);
 input.value=sessionStorage.getItem('mv.chat.draft')||'';
 input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();if(!e.repeat&&(input.value.trim()||refs.length||quote?.asset))box.requestSubmit()}};
 // Keep the recorder independent of recognition. A browser may end a speech
 // session after a pause or a service timeout even with continuous enabled.
 const voicePanel=node('div','mc-voice'),voiceStatus=node('span'),voiceTime=node('time');
 const voiceMeter=node('span','mc-level'),voicePause=button('暂停',()=>voice?.toggle());
 const recording=node('div','mc-recording');
 const voiceClock=ms=>{
   const s=Math.floor(ms/1000);
   return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')
 };
 voicePanel.hidden=recording.hidden=true;
 voiceStatus.setAttribute('role','status');
 voiceMeter.ariaHidden='true';
 for(let i=0;i<7;i++)voiceMeter.append(node('i'));
 const retrySpeech=button('重试听写',()=>voice?.reconnect());
 retrySpeech.hidden=true;
 voicePanel.append(voiceMeter,voiceTime,voiceStatus,retrySpeech,voicePause);
 q('.mc-bar').before(voicePanel,recording);
 // Hand-reviewed Mandarin sound confusions. @ marks the entire suspect
 // word. The optional last column also requires a close ASR alternative
 // (includes competing words within 10x of the target in jieba 0.42.1
 // counts). No recognizer, corpus or personal data is loaded here.
 const voicePairs=[
   ['推进','推禁 推尽 推劲',/(?:镜头|机位|摄影机)[一-龥]{0,8}@|(?:缓慢|向前|慢慢|平稳)@/],
   ['一致性','一致姓 一致幸 一至性 一制性',/(?:保持|维持|确保|人物|形象|角色|服装|画面|前后|风格|内容|场景|色彩)[一-龥]{0,8}@/],
   ['运镜','运静 运径 韵镜 韵静 运境',/(?:电影|专业|镜头|摄影|视频|画面|拍摄|导演|环绕|推拉|平滑|丝滑|航拍|转场)[一-龥]{0,8}@|@(?:方式|手法|技巧|轨迹|要平稳|要流畅|节奏|效果)/],
   ['帧率','真率 祯率 针率 贞率 侦率',/(?:视频|原片|输出|调整|固定|设置|保留|画面|每秒|播放)[一-龥]{0,5}@|@(?:调到|设为|改为|提高到)/,'真率'],
   ['首帧','首针 首真 首祯 首贞',/(?:视频|镜头|图片|原片|取出|提取|设为|作为|用作|固定)[一-龥]{0,5}@|@(?:图片|画面|驱动|参考)/,'首针'],
   ['尾帧','尾针 尾真 尾祯 尾贞',/(?:视频|镜头|原片|取出|提取|提取出|作为|用作|衔接)[一-龥]{0,5}@|@(?:图片|画面|参考)/],
   ['关键帧','关键针 关键真 关键祯',/(?:视频|提取|取出|设置|添加|插入|调整|镜头|动画)[一-龥]{0,6}@|@(?:动画|画面)/],
   ['分镜','分静 分径 分境',/(?:电影|视频|拍摄|设计|编写|绘制|生成|制作|镜头)[一-龥]{0,6}@|@(?:表格|脚本|设计|画面|头脚本|方案)/],
   ['转场','转厂 转常',/(?:视频|画面|剪辑|镜头|片段)[一-龥]{0,6}@|@(?:动画|特效|要自然|要平滑)/,'转厂'],
   ['分辨率','分辩率 分辨律 分辩律 分辨绿',/(?:图片|画面|视频|图像|屏幕|原片|输出|清晰|提高|降低|调整|设置|高|低|导出)[一-龥]{0,6}@|@(?:设为|调整|改成|太低|是多少|不够)/],
   ['清晰度','清析度 清淅度 清晰渡',/(?:视频|画面|图像|图片|原片|提高|增强|调整)[一-龥]{0,5}@|@(?:不够|太低|很高)/],
   ['画质','画制 画志 画智',/(?:电影|高清|提升|改善|修复|提高|视频|输出)[一-龥]{0,6}@|@(?:太差|增强|清晰|修复)/,'画制 画志'],
   ['画幅','画福 画符',/(?:视频|电影|镜头|照片|图片|横版|竖版)[一-龥]{0,5}@(?:比例|尺寸|设为|大小)|(?:调整|设置|改变)@比例/,'画符'],
   ['字幕','字木 字暮 字慕 字目',/(?:视频|电影|原片|片尾|中英文|双语|添加|加上|去掉|显示|隐藏|去除|配上|不要)[一-龥]{0,5}@|@(?:颜色|字体|大小|时间轴|翻译|位置)/],
   ['景深','景身 景申',/(?:镜头|摄影|画面|背景|相机|浅|大|小)[一-龥]{0,4}@|@(?:效果|要浅)/,'景身'],
   ['焦距','焦具 焦矩',/(?:镜头|相机|画面|拍摄|调整)[一-龥]{0,4}@|@(?:设为|调到)/],
   ['构图','够图 购图 勾图',/(?:画面|摄影|镜头|三分法|保持|调整|原图|视频)[一-龥]{0,4}@|@(?:不变|比例|方式)/,'购图 勾图'],
   ['曝光','暴光',/(?:照片|摄像|摄影|画面|镜头|相机|图片|调整)[一-龥]{0,5}@|@(?:补偿|参数)/],
   ['虚化','虚画',/(?:背景|前景|镜头|景深|远景)[一-龥]{0,4}@|@(?:背景|前景)/],
   ['特写','特鞋 特协',/(?:镜头|面部|脸部|眼部|全身|眼睛|局部|近景)[一-龥]{0,4}@|@镜头/],
   ['俯拍','府拍 俯排 斧拍',/(?:镜头|画面|相机|摄影|高空|拍摄|航拍)[一-龥]{0,5}@|@(?:镜头|视角|画面)/],
   ['仰拍','养拍 仰排',/(?:镜头|画面|相机|摄影|低机位|拍摄)[一-龥]{0,5}@|@(?:镜头|视角|画面)/],
   ['慢动作','慢动做',/(?:视频|画面|拍摄|镜头|变成|改为|使用|采用|添加|一段)[一-龥]{0,4}@|@(?:效果|镜头)/],
   ['视频','视屏 视贫 视凭 试频',/(?:生成|做|制作|这段|一段|播放|导出|上传|下载|剪辑|参考|修改|续拍|原始|那条|这个|这个短|拍摄|短|图生|文生)[一-龥]{0,3}@|@(?:生成|时长|画面|剪辑|素材|分辨率|文件|播放|预览)/,'试频'],
   ['音频','音平 音屏 音凭',/(?:播放|提取|原始|导出|上传|下载|添加|这段|一段|背景|参考|保留)[一-龥]{0,4}@|@(?:文件|格式|播放|轨道|素材|时长)/],
   ['音轨','音鬼 音诡',/(?:视频|音频|剪辑|添加|保留|分离|提取|原始|原片)[一-龥]{0,5}@/],
   ['配音','配因',/(?:视频|角色|画面|台词|人物|旁白|重新)[一-龥]{0,5}@|@(?:演员|效果|语速)/],
   ['旁白','旁柏 旁百',/(?:配音|视频|录制|添加|加入|画外音|男声|女声)[一-龥]{0,5}@|@(?:台词|语速|文案)/],
   ['口型','口行',/(?:人物|视频|角色|台词|配音|说话|声音)[一-龥]{0,7}@(?:同步|对齐|匹配|一致)|对@(?:同步|匹配)/,'口行'],
   ['降噪','降躁',/(?:音频|视频|录音|麦克风|声音|背景|画面|开启|智能)[一-龥]{0,4}@|@(?:功能|处理|效果)/],
   ['剪辑','剪集 剪缉 简辑 减辑',/(?:视频|电影|后期|镜头|片段|重新|素材)[一-龥]{0,5}@|@(?:视频|软件|节奏|师|素材)/],
   ['续拍','续排 序拍 续牌',/(?:视频|原片|镜头|片段|接着|继续|帮我)[一-龥]{0,5}@|@(?:视频|镜头|一段|功能|五秒|十秒)/,'续牌'],
   ['拼接','拼结 拼街 拼截',/(?:片段|视频|原片|镜头|画面|自动|无缝)[一-龥]{0,6}@|@(?:视频|原片|起来)/],
   ['提示词','提示辞 提式词 提示瓷',/(?:视频|图片|生成|输入|修改|一段|写|优化|复制|使用|复用|正向|负面)[一-龥]{0,6}@|@(?:输入框|模板|优化|生成)/],
   ['场景','场井 场境',/(?:视频|画面|背景|电影|镜头|切换|换个|保持|拍摄)[一-龥]{0,5}@|@(?:切换|不变|一致|设置)/],
   ['台词','台辞 台瓷',/(?:视频|演员|人物|角色|原片|保留|修改|对白|配音|旁白)[一-龥]{0,6}@|@(?:不变|内容|发音)/],
   ['渲染','宣染 喧染',/(?:画面|视频|模型|三维|图像|材质|实时|重新)[一-龥]{0,4}@|@(?:效果|引擎|速度)/],
   ['缓存','换存 缓纯',/(?:浏览器|清除|清理|本地|删除|读取)[一-龥]{0,4}@|@(?:文件|目录)/],
   ['账号','账好 账浩',/(?:登录|切换|注册|使用|新建|添加)[一-龥]{0,3}@|@(?:池|额度|密码|登录)/],
   ['登录','登陆',/(?:浏览器|用户|网站|网页|点击|重新|账号|密码)[一-龥]{0,3}@(?:账号|账户|网站|网页|系统|页面|界面|状态|失败|成功)|@(?:账号|账户|网站|系统|页面|界面|密码|验证码)/,'登陆'],
   ['录音','录因 路音',/(?:麦克风|语音|听写|开始|停止|暂停|继续|保存|播放)[一-龥]{0,3}@|@(?:文件|功能|时长|设备)/],
   ['语音','宇音 语因 雨音',/@(?:输入|识别|转写|转录|播报|消息|助手|合成)/],
   ['标点符号','标点符合 标点符好 标典符号',/(?:自动|添加|加入|加上|补上|没有|检查|去掉|中文|输入|使用|补全)[一-龥]{0,5}@/],
   ['错别字','错别自 错别子',/(?:检查|查找|纠正|修改|几个|有|改正|识别)[一-龥]{0,6}@/],
   ['浏览器','浏揽器 浏览气',/(?:打开|使用|关闭|刷新|重启|这个|谷歌|我的)[一-龥]{0,3}@|@(?:插件|扩展|窗口|页面)/],
   ['软件','软见',/(?:这个|那个|安装|下载|开发|打开|更新|使用|我的)[一-龥]{0,2}@(?:版本|功能|界面|升级|更新|安装|开发)/],
   ['文件','文建 文见',/(?:上传|下载|打开|保存|删除|导出|导入|附件|音频|视频|图片)[一-龥]{0,3}@|@(?:格式|大小|路径|夹)/,'文建'],
   ['会议','会义',/(?:安排|召开|参加|取消|推迟|下午|上午|明天的)[一-龥]{0,3}@(?:时间|记录|纪要|通知|地点|安排|链接|室)/],
   ['意见','意建 意件 意健',/(?:提出|征求|听听|采纳|不同|宝贵|大家的|你的)[一-龥]{0,3}@|@和建议/],
   ['建议','建意 建义',/(?:提出|采纳|宝贵|听听|你的|我的|给点|什么|一些)[一-龥]{0,3}@|我@(?:你|大家|我们|先|把|用)/,'建义'],
   ['确认','确任 确忍',/(?:请|帮我|需要|再次|重新|已经|点击)[一-龥]{0,3}@(?:一下|时间|收货|订单|信息|收到|按钮|无误|是否)/],
   ['问题','问提 问体',/(?:这个|那个|出现|解决|发现|什么|一个|两个|几个|没有|有个)[一-龥]{0,3}@|@(?:解决|出在哪)/],
   ['联系','联糸 联细',/(?:请|可以|及时|尽快|保持|需要|记得)[一-龥]{0,3}@(?:我|他|她|你|客服|方式|电话)/],
   ['安排','安徘 安牌',/(?:请|帮我|尽快|重新|工作|时间)[一-龥]{0,3}@(?:一下|时间|会议|好|工作)/],
   ['谢谢','谢榭 榭谢',/@(?:大家|你们|各位|你的|您)/],
   ['再见','在见',/(?:大家|朋友们|明天|下次|我们|回头|各位|先说到这里)@(?:[，。！？!,.?\s]|$)/],
   ['已经','以经 已精',/(?:我|你|他|她|我们|任务|视频|文件)@(?:完成|开始|收到|发给|上传|下载|解决|确认|生成)/],
   ['必须','必需',/@(?:确保|保证|保持|做到|完成|解决|先|把|给|在|遵守)/],
   ['反映','反应',/(?:向[一-龥]{1,6}|如实|真实)@(?:问题|情况|意见)/,'反应'],
   ['反应','反映',/(?:化学|过敏|连锁|条件|第一)@|@(?:速度|迟钝|灵敏)/,'反映'],
   ['截止','截至',/(?:申请|报名|投稿|提交|活动)@(?:时间|日期)/,'截至'],
   ['截至','截止',/@(?:目前|现在|今天为止|昨天为止)/,'截止'],
   ['再','在',/(?:然后|稍后|待会儿|一会儿|完成后|之后|以后)@(?:试一次|试试看|来一次|说一遍|重新生成|给我一次|发一遍|看一遍)/,'在'],
   ['戴','带',/(?:人物|角色|女孩|男孩|主角|他|她|模特|给我|让他|让她)[一-龥]{0,3}@(?:上|着)(?:一副|一顶)?(?:眼镜|墨镜|帽子|耳机|口罩|手套)/,'带'],
   ['下载','下栽',/(?:点击|文件|视频|图片|开始|重新|直接|无法)@|@(?:地址|链接|文件|视频|图片|按钮)/],
   ['播放','播访 拨放',/(?:视频|音乐|音频|录音|点击|自动|暂停|继续|开始)[一-龥]{0,3}@|@(?:视频|音乐|音频|录音|按钮|失败)/],
   ['预览','预揽 欲览',/(?:图片|视频|画面|文件|点击|打开)[一-龥]{0,4}@|@(?:图|窗口|效果|画面)/],
   ['保存','保村',/(?:自动|及时|点击|记得|重新|直接|手动|请)[一-龥]{0,3}@(?:到|文件|图片|视频|草稿|设置|修改)/],
   ['功能','工能',/(?:软件|这个|录音|语音|对话|编辑|聊天|优化|完善|开发)[一-龥]{0,4}@|@(?:正常|失效|按钮|可用)/],
   ['识别','实别 十别',/(?:语音|人脸|文字|自动|智能|图像|重新|无法)[一-龥]{0,4}@|@(?:能力|错误|结果|精度)/],
   ['设置','设制 摄置',/(?:参数|系统|打开|高级|界面|默认|恢复|调整|声音|浏览器)[一-龥]{0,4}@|@(?:界面|按钮|选项|为)/],
   ['画面','话面 划面',/(?:视频|镜头|背景|拍摄|保持|整个|生成|让|电影|调整)[一-龥]{0,4}@|@(?:比例|清晰|构图|不变|分辨率|质感)/],
   ['图像','图向 途像',/(?:合成|识别|生成|上传|处理|参考|高清|清晰)[一-龥]{0,3}@|@(?:识别|处理|质量|清晰度)/,'图向'],
   ['时长','时常 时偿',/(?:视频|音频|录音|原片|片段|总|镜头|新增|播放|生成|拍摄|动画)@(?:为|设为|改为|是|多少|太短|太长|不变|增加|控制|限制|[0-9一二三四五六七八九十])|(?:设置|调整|延长|缩短|指定)(?:视频|音频|原片|播放)?@/,'时常'],
   ['背景','背井 被景',/(?:视频|照片|画面|人物|原片|保留|替换|更换|添加|去掉|保持)[一-龥]{0,4}@(?:音乐|音效|颜色|虚化|色调|透明)/],
   ['细节','细结 细洁',/(?:画面|人物|面部|动作|场景|保留|优化|完善|注意|更多)[一-龥]{0,4}@/],
   ['效果','效菓 校果',/(?:视频|画面|转场|生成|最终|视觉|运行|播放|预览|实际|测试)[一-龥]{0,4}@/],
   ['时间','时见 时坚',/(?:会议|预约|开始|结束|具体|确认|修改|播放|北京时间|工作)[一-龥]{0,3}@|@(?:安排|地点|不够|改到)/],
   ['计划','记划',/(?:制定|调整|修改|执行|工作|学习|拍摄|原定)[一-龥]{0,4}@/],
   ['检查','检察',/(?:帮我|请你|仔细|重新|全面|自动|需要|请)@(?:一下|是否|文件|代码|视频|音频|系统|设备|网络|问题|错误)/,'检察'],
   ['记录','纪绿 记绿',/(?:聊天|对话|会议|任务|生成|历史|保存|通话|操作)@|@(?:下来|清空|文件)/],
   ['效率','效律 效绿',/(?:工作|运行|提高|提升|生成|处理|识别|学习)@|@(?:太低|很高|提升)/],
   ['质量','质亮 制量',/(?:提高|提升|效果|视频|图片|音频|工作|画面|生成|产品|保证|确保)@/],
   ['信息','信西 信熄',/(?:发送|个人|账号|任务|提示|收到|详细|联系|相关|错误)@/],
   ['修改','修该',/(?:重新|需要|继续|帮我|请|保存|直接)@(?:一下|这个|文件|内容|视频|图片|参数|时间)/],
   ['解决','解绝 解觉',/(?:帮我|尽快|已经|能否|如何|可以|需要|彻底|尝试)@(?:一下|这个|问题|方案|方法)/],
   ['注意','注易 注义',/(?:请|特别|务必|一定要|需要)@(?:安全|事项|一下|保持|不要|身体)/],
   ['练习','炼习 练席',/(?:反复|继续|每天|口语|听力|英语|课堂|开始)@|@(?:一下|发音|口语)/],
   ['详细','祥细 详系',/(?:更加|非常|需要|具体|请|尽量)@(?:说明|介绍|分析|解释|描述|信息)/],
   ['完成','完城 完程',/(?:已经|尽快|继续|顺利|自动|成功|按时|任务|工作)@(?:任务|工作|了|之后|以后|没有|[，。！？]|$)/],
   ['消息','消西 消习',/(?:发送|收到|回复|一条|语音|最新|新的|聊天|历史|这条)@/],
   ['转写','转冩 转鞋',/(?:语音|录音|音频|实时|自动|文字)@|@(?:文本|结果|文字)/],
   ['纠错','揪错 究错',/(?:智能|自动|语音|错字|文字|实时)@|@(?:功能|能力|效果)/],
   ['生成','声成 生城 声称',/(?:重新|自动|点击|帮我|开始|直接)@(?:视频|图片|一段|一张|字幕|海报|音频)/,'声称'],
   ['导出','导处 倒出',/(?:点击|直接|重新|批量|帮我)@(?:文件|视频|图片|音频|原片)/,'倒出'],
   ['调整','调证 调正',/(?:重新|需要|帮我|直接|自动)@(?:画面|曝光|亮度|速度|时长|参数|音量)/,'调正'],
   ['添加','添家',/(?:再次|重新|帮我|自动|点击)@(?:附件|字幕|文字|图片|视频)/],
   ['制作','制做',/(?:帮我|开始|重新|需要)@(?:视频|电影|短片|动画|一段|一张)/,'制做'],
   ['转录','转路',/(?:语音|录音|音频|自动|实时|文字)@|@(?:出来的文字|结果|功能)/],
   ['同步','同布',/(?:音画|口型|音频|声音|自动|画面)@|@(?:更新|播放|文件)/],
   ['稳定性','稳定姓 稳定幸',/(?:保持|提高|系统|软件|增强|功能|运行)[一-龥]{0,5}@/],
   ['优化','优画 优话',/(?:继续|进一步|帮我|全面|重新|深度)@(?:这个|一下|软件|功能|效果|代码|视频)/],
   ['一遍','一变 一便',/(?:再|重新)(?:读|说|写|听|播放|检查|录|看)@(?:[，。！？!,.?\s]|$)/],
 ];
 const voiceWords=new Map();
 for(const [word,errors,context,ambiguous=''] of voicePairs){
   for(const error of errors.split(' ')){
     voiceWords.set(error,{word,context,needsVote:ambiguous.split(' ').includes(error)})
   }
 }
 const voicePattern=new RegExp([...voiceWords.keys()].sort((a,b)=>b.length-a.length).join('|'),'g');
 // Some recognizers separate Mandarin tokens with horizontal whitespace.
 // Keep line breaks, Latin phrases, numeric groups and the raw undo copy intact.
 function compactVoice(text,offsets){
   const gaps=/(?<=[\p{Script=Han}，。！？、；：…—“”‘’《》【】「」『』（）])[\p{Zs}\t\u200b\ufeff]+(?=[\p{Script=Han}，。！？、；：…—“”‘’《》【】「」『』（）,.!?;:])|(?<=\p{Script=Han}[\p{Zs}\t\u200b\ufeff]*[,.!?;:])[\p{Zs}\t\u200b\ufeff]+(?=\p{Script=Han})/gu;
   const clean=text.replace(gaps,(gap,at)=>{
     if(offsets)offsets.fill(1,at+1,at+1+gap.length);
     return ''
   });
   // Map UTF-16 boundaries, including pauses inside a removed gap.
   if(offsets)for(let i=1;i<offsets.length;i++)offsets[i]=offsets[i-1]+1-offsets[i];
   return clean
 }
 function voiceCandidates(result,start){
   const best=result[0];
   if(!(best?.confidence>=.5&&best.confidence<=1)||!best.transcript)return;
   const raw=compactVoice(best.transcript.trim());
   const choices=Array.from(result).slice(1,3)
     .filter(r=>r?.confidence>=Math.max(.5,best.confidence-.08)&&r.confidence<=1&&r.transcript)
     .map(r=>compactVoice(r.transcript.trim()))
     .filter(choice=>choice.length===raw.length&&choice!==raw);
   if(choices.length)return {start:start+best.transcript.length-best.transcript.trimStart().length,raw,choices}
 }
 let voiceSegmenter;
 function crossesVoiceWord(left,error,right){
   // A sound-alike can straddle two real words, e.g. 声音|平衡 or 部分|静止.
   // Limit segmentation to the local phrase, even in very long dictations.
   if(/(?:声音|录音)$/.test(left+error[0])&&error==='音平')return true;
   if(error==='分静'&&left.endsWith('部')||error==='字目'&&left.endsWith('文'))return true;
   if(error==='视屏'&&(left.endsWith('电')||right.startsWith('幕')))return true;
   if(error==='标点符合'&&right&&!/^(?:然后|并且|之后|谢谢|[，。！？；、,.!?\s])/.test(right))return true;
   if(!Intl.Segmenter)return false;
   voiceSegmenter??=new Intl.Segmenter('zh-CN',{granularity:'word'});
   const prefix=left.slice(-8),segments=voiceSegmenter.segment(prefix+error+right.slice(0,8));
   const end=prefix.length+error.length;
   const last=segments.containing(end-1);
   return segments.containing(prefix.length).index<prefix.length||last.index+last.segment.length>end
 }
 function correctVoice(text,alternatives=[],changes=[]){
   // Keep offsets aligned with recognition pauses. Never edit quoted words,
   // paths, links, identifiers or text that looks like a proper name.
   const protectedText=/https?:\/\/\S+|www\.\S+|[a-z]:[\\/]\S+|(?<![\w一-龥.-])[\w一-龥.-]+(?:@[\w.-]+|\.[a-z]\w*)|[“「『《【"\x60][^”」』》】"\x60\n]*[”」』》】"\x60]?|'[^'\n]*'/gi;
   const spans=text.matchAll(protectedText);
   let span=spans.next().value,vote=0;
   return text.replace(voicePattern,(error,at)=>{
     const {word,context,needsVote}=voiceWords.get(error),end=at+error.length;
     while(span&&span.index+span[0].length<=at)span=spans.next().value;
     if(span&&span.index<end)return error;
     const left=text.slice(Math.max(0,at-16),at),right=text.slice(end,end+16);
     if(/[a-z_@.\\/]/i.test(left.at(-1)||'')||/^[a-z_@\\/]/i.test(right))return error;
     if(/(?:我叫|名叫|名字|姓名|联系人|叫做|我是|姓|地址|位于|住在|网名|艺名|品牌|书名|公司名|产品名|文件名|写作|原文|不要改)[一-龥·]{0,3}$/.test(left)||
       /^(?:先生|女士|同志|老师|同学|导演|路|街|镇|村|市|区|省|公司|这两个字|这个词|怎么写|的名字|的原文|的写法)/.test(right))return error;
     if(!context.test(left.replaceAll('@',' ')+'@'+right.replaceAll('@',' ')))return error;
     if(crossesVoiceWord(left,error,right))return error;
     if(needsVote){
       // Require agreement on the rest of this exact final recognition span.
       while(vote<alternatives.length&&alternatives[vote].start+alternatives[vote].raw.length<=at)vote++;
       const part=alternatives[vote];
       if(!part||part.start>at||end>part.start+part.raw.length||
          !text.startsWith(part.raw,part.start)||
          !part.choices.includes(part.raw.slice(0,at-part.start)+word+part.raw.slice(end-part.start)))return error
     }
     changes.push({at,end,error,word});
     return word
   })
 }


 // Insert punctuation without replacing the browser's own punctuation.
 // Recognition boundaries have already been mapped to the displayed text.
 function punctuateVoice(text,breaks=[]){
   if(!/[\u3400-\u9fff]/u.test(text))return text;
   const marks=new Map(),protectedRanges=[];
   const token=/(?:https?:\/\/|www\.)[^\s，。！？；]+|[\w.+-]+@[\w.-]+\.\w+|[A-Za-z]:[\\/][^\s，。！？；]+|\d+(?:[.：:/\-]\d+)+(?:%|秒)?/gi;
   for(const m of text.matchAll(token))protectedRanges.push([m.index,m.index+m[0].length]);
   const isMark=/[，。！？、；：,.!?:;…—~～]/;
   function put(at,mark){
     if(!at||marks.has(at))return;
     const left=text.slice(Math.max(0,at-12),at).trimEnd();
     const right=text.slice(at,at+12).trimStart();
     if(!left||isMark.test(left.at(-1))||isMark.test(right[0])||
        /[（(【「“《]$/.test(left)||/^[）)】」”》]/.test(right))return;
     if(protectedRanges.some(([a,b])=>at>a&&at<b))return;
     marks.set(at,mark)
   }
   function after(pattern,mark){
     for(const m of text.matchAll(pattern))put(m.index+m[0].length,mark)
   }
   // Clear syntactic boundaries take precedence over acoustic pauses.
   after(/(?:^|[。！？!?\n])\s*(?:大家好|各位好|朋友们好|同学们好|老师好|朋友们|各位同学|各位朋友|早上好|晚上好|你好|您好)(?=\s*(?:我|今天|欢迎|很|非常|这|接下来|请|各位|大家|能否|可以|想问))/g,'，');
   after(/(?:^|[。！？!?\n])\s*(?:请问|好的|没问题|首先|其次|最后)(?=\s*(?:我|你|他|这|请|把|让|将|能|可|怎|要|为|给|再|接着))/g,'，');
   after(/我是[\u3400-\u9fffA-Za-z·]{2,12}?(?=\s*(?:今天(?:我|很|要|给|非|想|来|咱)|很高兴|欢迎大家|接下来))/g,'。');
   after(/[\u3400-\u9fff0-9](?<!谢)(?=\s*(?:谢谢(?:大家|各位|你们)?|感谢大家(?:收听|观看)?|再见)\s*(?:[！。!.]|$))/g,'。');
   after(/(?:讲一个话题|讨论一个问题|下面有几个要求|我的要求是|请注意以下几点)(?=[\u3400-\u9fff])/g,'：');
   after(/(?:几点了|怎么做|怎么办|做什么|在哪里)(?=你能|请你|能不能|如果|那我)/g,'？');
   after(/(?:什么是|什么叫|如何)[\u3400-\u9fff]{2,15}?(?=为什么(?:你|他|她|它|这|那|会|没|不|要))/g,'？');
   after(/(?:视频|画面|原片|背景|动作|人物|镜头|比例|效果|\d+[:：比]\d+)(?=可以(?:保留|帮我|继续|再)|能不能|你觉得)/g,'。');
   after(/(?:视频|画面|原片|背景|动作|人物|镜头|比例|效果|音乐|声音)(?=不要(?:改|动|加|出现)|请(?:保持|保留|把))/g,'，');
   after(/(?:请问|我想问一下)(?=今天|现在|这个|您|明天|怎么|为什么|有没有|能不能|是否)/g,'，');
   after(/(?:今天|现在|明天|昨天)[\u3400-\u9fff0-9]{3,18}?(?=接下来我|下面我|希望大家|请大家|欢迎大家)/g,'，');
   after(/(?:先说到这里|说到这里|今天的内容就到这里|已经完成了|已经结束了)(?=接下来|我们|下面|明天|大家)/g,'。');
   after(/(?:，|。|！|？|^)(?:如果|只要|因为)[\u3400-\u9fff0-9]{3,18}?(?=那么|所以|我们就|就可以|你就|我就)/g,'，');
   after(/(?:吗|呢)(?=\s*(?:请|如果|我|你|他|她|那|再|还有|可以|接下来|为什么|怎么|能否|谢谢))/g,'？');
   after(/(?:怎么样|好不好|行不行|对不对|是不是)(?=\s*(?:如果|要是|我想|还有|接下来|谢谢))/g,'？');
   after(/(?:如果没有问题|如果可以|有时间的话|准备好以后|完成之后|完成以后)(?=\s*[我你请就那再])/g,'，');
   after(/[\u3400-\u9fff0-9](?=\s*(?:但是|不过我|所以我|接下来(?:我|请|让|要|再)|然后(?:把|再|将|让|请|给|去|我们|我|你|用|继续)|最后(?:把|请|再|让|我们)|另外(?:请|我|还)|同时(?:保持|保留)|而且(?:要|还)|注意(?:保持|不要|保留)|再(?:调整|生成|添加|修改)))/g,'，');
   after(/[\u3400-\u9fff0-9](?=\s*第[一二三四五六七八九十]点(?:是|请|我|要|把|保持|不要))/g,'。');
   after(/第[一二三四五六七八九十]点(?=\s*(?:请|我|要|把|保持|不要))/g,'，');
   function ending(clause){
     if(/(?:吗|嘛|呢|怎么样|行不行|好不好|对不对|是不是|多少钱|几点了?|在哪[里儿]?|多久|哪一个|多少秒|为什么|怎么办|怎么做|是什么|什么时间|几分钟|在哪里|怎么回事|可以不可以)$/.test(clause)||
        /^(?:能不能|要不要|可不可以|为什么|怎么|如何|有没有|是否|难道|你能否|请问|什么是|什么叫)/.test(clause))return '？';
     if(/^(?:谢谢(?:大家|各位|你们)?|太好了|大家好|再见)$/.test(clause))return '！';
     return '。'
   }
   // A recognition boundary can fall inside a word, even after a long pause.
   let words;
   for(const {at,pause} of breaks){
     const prev=text.slice(Math.max(0,at-90),at).trimEnd().split(/[，。！？；,.!?\n]/).at(-1);
     const next=text.slice(at,at+20).trimStart();
     if(!next||!prev||!/[一-龥]$/.test(prev)||!/^[一-龥]/.test(next))continue;
     if(/[的把在和及与跟给将让向从于到很最就没不想要为是或被这那第每个]$/.test(prev)||
        /^[的了着过吗呢吧啊呀嘛]/.test(next))continue;
     const clause=/^(?:我想|下一步|今天我们|还有一个|请你|现在我们)/.test(next);
     if(!clause&&!(pause>=480))continue;
     if(Intl.Segmenter){
       words??=new Intl.Segmenter('zh-CN',{granularity:'word'}).segment(text);
       if(words.containing(at)?.index<at)continue
     }
     const mark=ending(prev);
     if(mark==='？'&&prev.length>=3)put(at,mark);
     else if(prev.length>=5&&(pause>=1350||clause))put(at,mark);
     // A final result may be a single character. Its length is not a pause.
     else if(prev.length>=6&&pause>=480)put(at,'，')
   }
   const boundaries=[...marks.keys()].sort((a,b)=>a-b);
   let boundary=0;
   for(const line of text.matchAll(/[^\r\n]+/g)){
     const part=line[0].trimEnd();
     if(!/[\u3400-\u9fff]/.test(part)||!/[一-龥A-Za-z0-9%]$/.test(part))continue;
     const end=line.index+part.length;
     if(protectedRanges.some(([a,b])=>b===end&&!/^\d/.test(text[a])))continue;
     let start=line.index;
     while(boundary<boundaries.length&&boundaries[boundary]<end)start=Math.max(start,boundaries[boundary++]);
     const last=text.slice(start,end).split(/[。！？；!?，\n]/).at(-1).trim();
     const asked=/(?:^|[。！？])\s*(?:请问|我想问一下)[^。！？]*$/.test(part);
     put(end,asked?'？':ending(last))
   }
   let result='',cursor=0;
   for(const at of [...marks.keys()].sort((a,b)=>a-b)){
     result+=text.slice(cursor,at)+marks.get(at);cursor=at
   }
   return result+text.slice(cursor)
 }

 let lastRecording=null;
 function clearVoiceUndo(){
   const undo=q('.mc-unpunctuate');
   if(!undo)return;
   undo.remove();
   if(!lastRecording)recording.hidden=true
 }
 function clearRecording(){
   recording.querySelector('audio')?.pause();
   recording.hidden=true;recording.replaceChildren();
   if(lastRecording)URL.revokeObjectURL(lastRecording);
   lastRecording=null
 }
 // The upload API treats WebM as video. Convert voice-only WebM locally to
 // mono PCM when the user explicitly chooses to attach it.
 async function voiceFile(blob,name,seconds){
   if(!name.endsWith('.webm'))return new File([blob],name,{type:blob.type});
   const rate=16000,limit=40*1048576;
   if(seconds*rate*2+44>limit)throw Error('录音较长，请下载原声后分段添加。');
   const decoded=await new OfflineAudioContext(1,1,rate).decodeAudioData(await blob.arrayBuffer());
   const size=decoded.length*2;
   if(!size||size+44>limit)throw Error('录音超过附件大小限制，请下载原声。');
   const wav=new DataView(new ArrayBuffer(44+size));
   const str=(offset,text)=>{for(let i=0;i<text.length;i++)wav.setUint8(offset+i,text.charCodeAt(i))};
   const u16=(i,v)=>wav.setUint16(i,v,true),u32=(i,v)=>wav.setUint32(i,v,true);
   str(0,'RIFF');u32(4,36+size);str(8,'WAVEfmt ');u32(16,16);u16(20,1);u16(22,1);
   u32(24,rate);u32(28,rate*2);u16(32,2);u16(34,16);str(36,'data');u32(40,size);
   const samples=decoded.getChannelData(0);
   for(let i=0;i<samples.length;i++)wav.setInt16(44+i*2,Math.max(-32768,Math.min(32767,samples[i]*32768)),true);
   return new File([wav],name.replace(/\.webm$/,'.wav'),{type:'audio/wav'})
 }
 function offerRecording(blob,seconds){
   clearRecording();
   const ext=blob.type.includes('mp4')?'m4a':blob.type.includes('ogg')?'ogg':'webm';
   const name='语音-'+new Date().toISOString().replace(/\D/g,'').slice(0,17)+'.'+ext;
   const src=lastRecording=URL.createObjectURL(blob);
   const audio=node('audio'),download=node('a','','下载');
   audio.src=src;audio.controls=true;audio.ariaLabel='试听本次录音';
   download.href=src;download.download=name;download.title='下载原声';
   const attach=button('加为附件',async()=>{
     if(voice)return warn('请先结束录音。');
     attach.disabled=true;
     try{
       const file=await voiceFile(blob,name,seconds);
       if(lastRecording!==src||voice)return;
       add([file]);
       if(refs.some(a=>a.file===file))clearRecording()
     }catch(e){warn(e.name==='EncodingError'?'无法转换本段录音，请下载原声。':e.message)}
     finally{attach.disabled=false}
   });
   const label=node('span','','本机原声 · '+voiceClock(seconds*1000));
   recording.replaceChildren(label,audio,attach,download,button('移除本次录音',clearRecording,'close'));
   recording.hidden=false;
   recording.title='仅临时保留最近一段原声。刷新或录制下一段前请下载或加为附件。'
 }
 function voiceInput(){
   if(voice||!loaded||!canDictate)return;
   warn('');
   recording.querySelector('audio')?.pause();
   clearVoiceUndo();
   recording.hidden=true;
   let stream,recorder,recognizer,context,meterTimer,clockTimer,retry,grace,drain;
   let phase='opening',began=0,elapsed=0,failures=0,silentEnds=0,issue='',inactive=false;
   let recorded=false,missingSpeech=false;
   const chunks=[];
   const session=voice={stop,toggle,leave,reconnect};
   const current=()=>voice===session;
   // After a pause, start a fresh range so edits and previously typed text
   // never pass through punctuation rules again.
   let before=input.value,section=null,priorRaw='',lastPause=null;
   const corrections=new Set();
   function resetAfterEdit(){
     if(lastPause!==null&&input.value!==lastPause){
       before=input.value;priorRaw='';corrections.clear()
     }
   }
   function completeSection(){
     if(section===null)return;
     const {raw,alternatives,breaks}=section;
     priorRaw+=raw;
     const offsets=new Uint32Array(raw.length+1);
     const clean=compactVoice(raw,offsets);
     for(const part of alternatives)part.start=offsets[part.start];
     for(const point of breaks)point.at=offsets[point.at];
     const changes=[],corrected=correctVoice(clean,alternatives,changes);
     // Don't insert a pause between two halves of a repaired word.
     const inside=new Set();
     for(const {at,end,error,word} of changes){
       corrections.add(error+' → '+word);
       for(let i=at+1;i<end;i++)inside.add(i)
     }
     const formatted=punctuateVoice(corrected,breaks.filter(b=>!inside.has(b.at)));
     input.value=section.prefix+formatted;
     section=null;lastPause=input.value;remember()
   }
   const listening=()=>current()&&phase==='listening';
   function status(text){
     if(current()&&voiceStatus.textContent!==text)voiceStatus.textContent=text
   }
   function tick(){
     const ms=elapsed+(began?performance.now()-began:0);
     voiceTime.textContent=voiceClock(ms)
   }
   function setPhase(next,text){
     phase=next;retrySpeech.hidden=true;
     input.readOnly=next!=='paused';
     voicePause.disabled=!['listening','paused'].includes(next);
     voicePause.title=voicePause.ariaLabel=voicePause.textContent=next==='paused'?'继续':'暂停';
     voicePanel.dataset.state=next;status(text);tick();update()
   }
   function startMeter(){
     if(!window.AudioContext)return;
     try{
       context=new AudioContext();
       const analyser=context.createAnalyser();
       analyser.fftSize=512;
       context.createMediaStreamSource(stream).connect(analyser);
       const data=new Uint8Array(analyser.fftSize),levels=Array(7).fill(0);
       meterTimer=setInterval(()=>{
         let peak=0;
         if(listening()){
           analyser.getByteTimeDomainData(data);
           for(const n of data)peak=Math.max(peak,Math.abs(n-128))
         }
         if(section&&peak>=9){
           const now=performance.now(),gap=now-section.lastSound;
           if(section.lastSound&&gap>=480){
             const previous=section.breaks.at(-1);
             if(previous?.at===section.raw.length)previous.pause=gap;
             else section.pause=gap
           }
           section.lastSound=now
         }
         levels.shift();levels.push(peak);
         levels.forEach((v,i)=>voiceMeter.children[i].style.height=(4+Math.min(16,v*.65))+'px')
       },100)
     }catch{} // Meter support is optional.
   }
   function release(){
     clearInterval(meterTimer);clearInterval(clockTimer);clearTimeout(retry);
     clearTimeout(grace);clearTimeout(drain);
     stream?.getTracks().forEach(t=>t.stop());
     context?.close().catch(()=>{});context=null
   }
   function finish(){
     if(!current())return;
     release();
     if(section===null)resetAfterEdit();
     completeSection();
     voice=null;input.readOnly=false;voicePanel.hidden=true;
     if(chunks.length){
       const type=recorder.mimeType||chunks[0].type;
       offerRecording(new Blob(chunks,{type}),elapsed/1000);
     }else{
       recording.hidden=!lastRecording;
       if(recorder&&!issue)issue='本次未录到有效声音，请等麦克风开启后再说话。'
     }
     const original=before+priorRaw,formatted=input.value;
     if(original!==formatted){
       const undo=button('还原原文',()=>{
         if(voice||input.value!==formatted)return clearVoiceUndo();
         input.value=original;remember();clearVoiceUndo();update();input.focus()
       });
       undo.className='mc-unpunctuate';
       undo.title=['还原听写时的空格、文字和标点',...corrections].join('\n');
       const audio=recording.querySelector('audio');
       if(audio)audio.after(undo);
       else{
         recording.title='';
         recording.replaceChildren(node('span','','听写已整理'),undo);
         recording.hidden=false
       }
     }
     remember();update();
     if(!inactive&&!root.hidden)input.focus({preventScroll:true});
     if(issue)warn(issue);
     else if(missingSpeech&&chunks.length)warn('部分语音未能转成文字，请试听原声后核对。')
   }
   function settle(){
     if(!current()||recognizer)return;
     clearTimeout(grace);
     if(phase==='pausing'){
       completeSection();setPhase('paused','已暂停，可修改文字');return
     }
     if(phase!=='ending')return;
     if(!recorder||recorded)finish()
   }
   function halt(next){
     clearTimeout(retry);
     if(began){elapsed+=performance.now()-began;began=0}
     setPhase(next,next==='ending'?'正在整理录音…':'正在暂停…');
     if(recognizer){
       const speech=recognizer;
       clearTimeout(grace);
       grace=setTimeout(()=>{
         if(!current()||recognizer!==speech)return;
         recognizer=null;try{speech.abort()}catch{}settle()
       },2200);
       try{speech.stop()}catch{}
     }
     if(next==='pausing'){
       try{recorder?.pause()}catch{}
       stream?.getTracks().forEach(t=>t.enabled=false)
     }else{
       if(recorder&&recorder.state!=='inactive'){
         try{recorder.stop()}catch{recorded=true}
       }
       stream?.getTracks().forEach(t=>t.stop());
       if(current())drain=setTimeout(()=>{
         if(!current())return;
         issue='录音收尾超时，已保留收到的内容。';finish()
       },4500)
     }
     settle()
   }
   function stop(){
     if(current()&&phase!=='ending')halt('ending')
   }
   function leave(){
     inactive=true;stop()
   }
   function toggle(){
     if(listening())return halt('pausing');
     if(!current()||phase!=='paused')return;
     stream?.getTracks().forEach(t=>t.enabled=true);
     try{recorder?.resume()}catch{issue='麦克风无法恢复，已保留前段录音。';stop();return}
     begin()
   }
   function reconnect(){
     if(!listening()||!Speech||recognizer||retrySpeech.hidden)return;
     retrySpeech.hidden=true;
     failures=silentEnds=0;
     status('正在连接听写…');recognize()
   }
   function begin(){
     resetAfterEdit();
     section={prefix:input.value,raw:'',alternatives:[],breaks:[],lastSound:0,pause:0};
     began=performance.now();silentEnds=failures=0;
     setPhase('listening',Speech?'正在连接听写…':'仅录音 · 不支持听写');
     if(Speech)recognize()
   }
   function recognize(){
     if(!listening())return;
     let speech,error='',received=false;
     const previous=section.raw,started=performance.now();
     const offset=previous.length;
     let finalCount=0,finalLength=0;
     const valid=()=>current()&&recognizer===speech;
     function ended(){
       if(!valid())return;
       recognizer=null;clearTimeout(grace);
       if(!listening())return settle();
       const fatal={'not-allowed':'听写权限被拒绝','service-not-allowed':'听写服务不可用',
         'language-not-supported':'不支持中文听写','audio-capture':'听写无法访问麦克风'};
       if(error&&error!=='no-speech'){
         failures++;
         if(recorder)missingSpeech=true
       }
       if(fatal[error]||failures>=4){
         const reason=fatal[error]||'听写连接失败';
         if(recorder){
           status('仅录音 · '+reason);
           missingSpeech=true;retrySpeech.hidden=false
         }else{issue=reason+'，已保留文字。';stop()}
         return
       }
       // Silence is normal in a long take. Throttle services that close immediately.
       silentEnds=!received&&performance.now()-started<1500?silentEnds+1:0;
       const delay=failures?Math.min(5000,500*2**(failures-1)):silentEnds>2?1500:150;
       status(recorder?'录音中 · 听写重连':'听写重连中…');
       retry=setTimeout(recognize,delay)
     }
     try{
       speech=recognizer=new Speech();
       speech.lang='zh-CN';speech.continuous=true;speech.interimResults=true;
       try{speech.maxAlternatives=3}catch{} // Some engines only return one result.
       speech.onstart=()=>{
         if(!valid()||!listening()||error)return;
         clearTimeout(grace);
         status(recorder?'正在听写':'仅听写 · 无原声备份')
       };
       speech.onresult=e=>{
         if(!valid())return;
         // Each results collection replaces only this recognition session's text.
         const parts=Array.from(e.results,r=>r[0]?.transcript||'');
         const text=parts.join('');
         if(!text)return;
         if(listening()&&!error)clearTimeout(grace);
         // Only final result boundaries are stable. Interim text can be
         // replaced many times while the user is saying a single phrase.
         if(!received&&offset&&section.breaks.at(-1)?.at!==offset)section.breaks.push({at:offset,pause:section.pause});
         if(!received)section.pause=0;
         while(finalCount<parts.length&&e.results[finalCount].isFinal){
           const choice=voiceCandidates(e.results[finalCount],offset+finalLength);
           if(choice)section.alternatives.push(choice);
           finalLength+=parts[finalCount++].length;
           section.breaks.push({at:offset+finalLength,pause:section.pause});
           section.pause=0
         }
         received=true;failures=0;
         section.raw=previous+text;
         input.value=section.prefix+compactVoice(section.raw);
         remember();update();input.scrollTop=input.scrollHeight
       };
       speech.onend=ended;
       speech.onerror=e=>{
         if(!valid())return;
         error=e.error||'network';
         clearTimeout(grace);
         grace=setTimeout(()=>{
           if(!valid())return;
           ended();
           try{speech.abort()}catch{}
         },600)
       };
       // Some engines never signal start or error when the speech service stalls.
       if(recorder)grace=setTimeout(()=>{
         if(!valid()||!listening())return;
         error='network';ended();
         try{speech.abort()}catch{}
       },15000);
       speech.start()
     }catch{error='network';recognizer=speech;ended()}
   }
   async function open(){
     if(canRecord){
       try{
         const mic=await navigator.mediaDevices.getUserMedia({audio:true});
         if(!current()||phase!=='opening'){mic.getTracks().forEach(t=>t.stop());return}
         stream=mic;
         recorder=new MediaRecorder(stream,{audioBitsPerSecond:64000});
         recorder.ondataavailable=e=>{if(current()&&e.data.size)chunks.push(e.data)};
         recorder.onstop=()=>{
           if(!current())return;
           recorded=true;
           if(phase!=='ending'){issue='录音设备已断开，请检查麦克风。';stop()}
           else settle()
         };
         recorder.onerror=()=>{if(current()){issue='录音中断，请检查麦克风。';stop()}};
         recorder.start(1000);
         startMeter();
         for(const t of stream.getAudioTracks()){
           t.onended=()=>{if(current()){issue='麦克风已断开，请检查设备。';stop()}};
           t.onmute=()=>{if(listening())status('麦克风暂时无声')};
           t.onunmute=()=>{if(listening())status(recognizer?'正在听写':'录音中')}
         }
       }catch(e){
         if(!current())return;
         stream?.getTracks().forEach(t=>t.stop());recorder=null;
         if(!Speech||['NotAllowedError','NotFoundError','NotReadableError','SecurityError'].includes(e.name)){
           issue=e.name==='NotAllowedError'?'请允许此网站使用麦克风，再开始语音输入。':'无法开启麦克风，请检查设备和浏览器权限。';
           stop();return
         }
       }
     }
     begin()
   }
   voicePanel.hidden=false;
   setPhase('opening','正在开启麦克风…');
   clockTimer=setInterval(tick,300);
   open()
 }
 window.addEventListener('pagehide',()=>{voice?.leave();remember()});
 // A task stays keyed by the local turn or job id even when the pool rotates.
 const side=node('aside','mc-side'),rail=node('div','mc-rail'),scroll=node('div','mc-activity');
 const statusLine=node('span','mc-wire','检查连接中'),detail=node('dialog','mc-detail');
 const badge=node('div','mc-profile'),head=q('.mc-head'),mascot=q('.mc-avatar');
 const working=node('small','mc-working');
 const legacyAttachmentError='内部错误: Muse 未确认附件已添加。';
 const waitNotice=node('small','mc-wait-notice','工作台 · 仍在等待 Muse，消息接收保持开启');
 waitNotice.setAttribute('role','status');
 // Normalized silhouettes for the existing opaque artwork, including the
 // four cells in the working sprite. Only the disc changes with the theme.
 const silhouettes={
   idle:'M113 73 C124 36 157 8 198 8 C241 8 267 28 284 72 C315 71 334 106 334 139 C334 175 308 186 306 214 C307 280 292 315 281 352 Q280 378 265 377 L228 377 Q214 377 213 338 L187 338 Q184 378 170 377 L134 377 Q120 377 119 360 C107 313 95 290 94 221 C94 188 64 177 63 140 C64 101 87 70 113 73 Z',
   work:'M72 102 Q115 8 198 9 Q279 9 318 94 C364 110 391 180 338 249 L382 245 Q390 244 383 258 L344 346 Q341 356 327 359 L230 384 Q220 386 201 382 L127 368 C100 365 49 320 51 292 C-10 201 27 124 72 102 Z',
   research:'M63 109 Q111 8 197 10 Q277 9 323 96 C383 119 396 207 368 241 L350 270 C344 332 279 389 197 390 C143 390 89 367 62 328 L61 292 C2 209 6 140 63 109 Z',
   audio:'M54 114 L64 91 C92 46 145 17 204 17 C272 17 310 51 339 111 C380 148 384 211 339 274 L359 322 C302 417 126 410 69 332 L65 303 C18 239 -3 178 54 114 Z',
   video:'M64 111 Q103 10 201 9 Q272 8 316 83 C390 105 400 187 346 250 L344 318 C312 403 130 427 59 328 L54 289 C1 208 8 143 64 111 Z'
 };
 const masks=document.createElementNS('http://www.w3.org/2000/svg','svg');
 masks.setAttribute('aria-hidden','true');masks.classList.add('mc-masks');
 for(const [key,d] of Object.entries(silhouettes)){
   const clip=document.createElementNS(masks.namespaceURI,'clipPath');
   clip.id='mc-cut-'+key;clip.setAttribute('clipPathUnits','objectBoundingBox');
   const path=document.createElementNS(masks.namespaceURI,'path');
   path.setAttribute('d',d);path.setAttribute('transform','scale(.0025)');
   clip.append(path);masks.append(clip)
 }
 root.append(masks);
 function userText(r){
   return [r.prompt,...(r.followups||[]).filter(f=>f.state==='sent').map(f=>'补充：'+f.text)].join('\n')
 }
 function readReceipt(value){
   if(!value||!['unconfirmed','failed','sending'].includes(value.state)||typeof value.text!=='string')return null;
   return {state:value.state,text:value.text}
 }
 function receiptFailed(receipt){
   return receipt?.state==='unconfirmed'||receipt?.state==='failed'
 }
 // Old clients stored only a local timeout. Never mistake missing media, quota,
 // a paused query, or a lost HTTP response for a negative Muse receipt.
 function finalReceipt(r){
   const official=readReceipt(r.receipt);
   if(!r.error)return null;
   if(r.job)return official?.state==='sending'?null:official;
   if(official&&receiptFailed(official)&&r.error===official.text)return official;
   if(/^(?:90 秒内没有取得 Muse 送达结果。|尚未收到 Muse 的送达确认。|Muse 尚未确认送达，无法确定是否已接单。|等待送达确认超时，请先核对原对话。|提示词发送未确认，已停止生成$)/.test(r.error))
     return {state:'unconfirmed',text:'未确认送达',local:true};
   return null
 }
 function deliveryEnded(r){
   return !r.job&&r.error&&receiptFailed(r.receipt)&&(r.receipt.local||r.error===r.receipt.text)&&!r.output&&!r.answer
 }
 function drawReceipt(r,body=document.getElementById('turn-'+r.time+'-1')?.querySelector('.mc-body')){
   if(!body)return;
   body.querySelector('.mc-receipt')?.remove();
   const receipt=readReceipt(r.receipt);
   if(!receipt)return;
   const line=node('div','mc-receipt');
   line.setAttribute('role','status');
   line.classList.toggle('failed',receiptFailed(receipt));
   const label=node('span','',receipt.text);
   if(r.receipt.local)label.title='本地等待超时。'+r.error;
   line.append(label);
   if(deliveryEnded(r)){
     const retry=button('重新发送',async()=>{
       if(retry.disabled)return;
       retry.disabled=true;
       try{await resend(r)}finally{setTimeout(()=>{retry.disabled=false},700)}
     });
     retry.title='使用原文、附件和参数重新发送一次。原消息可能已被接收。';
     line.append(retry)
   }
   body.querySelector('.mc-follow')?.before(line);
   if(!line.parentNode)body.append(line)
 }
 // A turn's key is also its DOM id. A coarse or corrected clock can repeat.
 const nextTurnTime=()=>Math.max(Date.now(),(rows.at(-1)?.time||0)+1);
 async function resend(old){
   if(!loaded||busy||voice||joining||updating)return warn('请等当前操作结束后再发送。');
   if(!deliveryEnded(old)||!rows.includes(old))return;
   const {since,constraints,prompt,kind,params,attachments,quote,anchor,instruction}=old;
   const r={since,constraints,prompt,kind:'chat',preset:turnPreset(old),params:{...params},attachments:attachments.slice(),quote,anchor,
     choiceOf:old.choiceOf,instruction:kind==='chat'?instruction||prompt:presetText(instruction||prompt,params.video_mode==='extend'?'extend':kind,params),time:nextTurnTime(),previousTime:rows.at(-1)?.time};
   rows.push(r);start(r);
   const pending=node('div','mc-row');list.append(pending);bottom();
   await run(r,pending)
 }
 // Mood badges are metadata on a specific send. Keep them out of the
 // message text, history sent to Muse, and the assistant's reply bubbles.
 function drawMoods(r,body=document.getElementById('turn-'+r.time+'-1')?.querySelector('.mc-body'),inline=false){
   if(!body)return;
   body.querySelectorAll('.mc-mood').forEach(n=>n.remove());
   if(!Array.isArray(r.moods)||!r.moods.length)return;
   const targets=new Map([...body.querySelectorAll('.mc-follow')].map(el=>[el.dataset.sendId,el]));
   if(!inline)targets.set('',body);
   for(const badge of r.moods){
     const target=targets.get(badge?.id);
     if(!target||typeof badge?.text!=='string'||!badge.text||badge.text.length>48)continue;
     const el=node('span','mc-mood',badge.text);
     el.setAttribute('role','img');el.setAttribute('aria-label','助手心情：'+badge.text);
     const before=target.querySelector(':scope > :is(.mc-follow,.mc-receipt,small)');
     target.insertBefore(el,before);targets.delete(badge.id)
   }
 }
 function applyMoods(r,moods){
   if(!Array.isArray(moods)||(!r.moods&&!moods.length))return false;
   if(moods.length)r.moods=moods;
   else delete r.moods;
   drawMoods(r);
   liveViews.get(r)?.();
   const reply=document.getElementById('turn-'+r.time+'-0')?.querySelector('.mc-body');
   if(reply?.querySelector('.mc-follow'))drawMoods(r,reply,true);
   return true
 }
 // A local cursor is provisional. An exact Muse snapshot always wins,
 // including when a message was posted later than its local click.
 const liveViews=new WeakMap();
 function replyPlan(r,text=r.partial??answerText(r)){
   const notice=r.officialNotices?.find?.(n=>n?.text===text&&n.account===r.account&&n.layout);
   const saved=notice?.bubbles||r.bubbles,format=notice?.layout||r.layout;
   const matched=Array.isArray(saved)&&saved.join('\n\n')===text;
   const layout=Array.isArray(format?.styles)&&(!text||matched&&format.styles.length===saved.length)?format:null;
   const order=Array.isArray(layout?.order)?layout.order.slice():[];
   const inline=new Map(),plan={parts:matched?saved:[text],layout,order,inline};
   if(!r.followups?.length||r.inboxStatus||deliveryEnded(r))return plan;
   const placed=new Set();
   let replied=false;
   for(const entry of order){
     if(!Array.isArray(entry))continue;
     const [kind,id]=entry;
     if(kind!=='follow'){replied=true;continue}
     placed.add(id);
     const f=r.followups.find(m=>m.id===id&&m.account===r.account);
     if(replied&&f&&!f.question)inline.set(id,f)
   }
   const pending=r.followups.filter(f=>{
     const a=f.afterReply;
     return !f.question&&!placed.has(f.id)&&a?.account&&a.account===r.account&&
       (!f.account||f.account===r.account)&&Number.isInteger(a.offset)&&a.offset>0&&a.offset<=text.length&&
       text.slice(Math.max(0,a.offset-48),a.offset)===a.tail
   });
   if(!pending.length)return plan;
   if(order.length){
     // A snapshot may predate a queued message. Keep all existing cards
     // and native boundaries; never split a verified assistant bubble.
     const ends=[];
     let end=0;
     for(const part of plan.parts){end+=part.length;ends.push(end);end+=2}
     for(const f of pending.reverse()){
       const offset=f.afterReply.offset;
       const next=order.findIndex(e=>e?.[0]==='text'&&ends[e[1]]>offset);
       order.splice(next<0?order.length:Math.max(1,next),0,['follow',f.id]);
       inline.set(f.id,f)
     }
     return plan
   }
   // Without a snapshot only split at a recorded send boundary. Paragraphs
   // inside a single official bubble are not message separators.
   const parts=[];
   let pos=0;
   function add(end){
     const start=pos&&text.startsWith('\n\n',pos)?pos+2:pos;
     if(end>start)order.push(['text',parts.push(text.slice(start,end))-1]);
     pos=end
   }
   for(const f of pending){
     if(f.afterReply.offset<pos)continue;
     add(f.afterReply.offset);
     order.push(['follow',f.id]);inline.set(f.id,f)
   }
   add(text.length);
   return {parts,layout:null,order,inline}
 }
 function rememberOrder(r){
   if(!r.followups?.length||!r.account||!r.bubbles?.length||!Array.isArray(r.layout?.order))return;
   let offset=0;
   for(const e of r.layout.order){
     if(e?.[0]==='text'&&typeof r.bubbles[e[1]]==='string'){
       offset+=r.bubbles[e[1]].length+(offset?2:0)
     }else if(e?.[0]==='follow'){
       const f=r.followups.find(m=>m.id===e[1]&&m.account===r.account);
       if(f)markPosition(r,f,r.bubbles.join('\n\n'),offset)
     }
   }
 }
 function markPosition(r,f,text,offset=text.length){
   if(!offset||!r.account){delete f.afterReply;return}
   f.afterReply={account:r.account,offset,tail:text.slice(Math.max(0,offset-48),offset)}
 }
 function followupNode(f){
   const el=node('div','mc-follow');el.dataset.sendId=f.id;
   if(f.question&&Array.isArray(f.question.options)&&f.question.options.includes(f.text)){
     const bubble=rich(f.question.text);
     bubble.classList.add('mc-answered');
     bubble.append(choiceButtons({...f.question,chosen:f.question.options.indexOf(f.text)},()=>{}));
     el.classList.add('mc-exchange');el.append(bubble)
   }
   if(f.attachments?.length>1)sentAttachments(el,f.attachments,true);
   else for(const a of f.attachments||[]){
     const part=['image','video'].includes(a.kind)?attachmentThumb(a):media(a,false,true);
     part.title=a.name;el.append(part)
   }
   if(f.text)el.append(node('div','mc-text',f.text));
   if((f.state!=='sent'&&f.state!=='posted')||f.receipt){
     const failed=['unknown','rejected'].includes(f.state);
     const info=node('small','',failed?(f.state==='unknown'?'送达未确认，请先核对':'未送达'):f.state==='pending'?'等待本轮连接…':'正在送达…');
     if(f.receipt){
       info.textContent=f.receipt.text;
       info.classList.toggle('failed',receiptFailed(f.receipt))
     }
     if(f.detail)info.textContent+=' · '+f.detail;
     if(failed||receiptFailed(f.receipt))info.append(button('放回输入框',()=>{
       if(voice)return warn('请先结束语音输入。');
       const files=(f.attachments||[]).filter(a=>!refs.includes(a));
       if(files.length+refs.length+Number(!!quote?.asset)>10)return warn('附件超过 10 个，请先整理当前草稿。');
       refs.push(...files);
       if(f.text)input.value+=(input.value?'\n':'')+f.text;
       tray();input.focus()
     }));
     el.append(info)
   }
   return el
 }
 function drawFollowups(r,body=document.getElementById('turn-'+r.time+'-1')?.querySelector('.mc-body')){
   if(!body)return;
   const {inline}=replyPlan(r);
   body.querySelectorAll('.mc-follow').forEach(n=>n.remove());
   for(const f of r.followups||[])if(!inline.has(f.id))body.append(followupNode(f));
   drawMoods(r,body);
   liveViews.get(r)?.()
 }
 // A definitive refusal applies only to that channel. Never reopen it on
 // another SSE tick, or persist transient channel tokens in chat history.
 const refusedChannel=new WeakMap(),collecting=new WeakSet();
 async function flush(r){
   if(!liveKey||ending||r!==activeTurn)return;
   const key=liveKey;
   const f=r.followups?.find(v=>v.state==='pending');
   if(!f||refusedChannel.get(f)===key||r.followups.some(v=>v.state==='posting'))return;
   if(f.pick&&f.account!==r.account){
     f.state='rejected';drawFollowups(r);save(r);return flush(r)
   }
   if(f.question&&(!sameOwner(f.account,r.account)||f.question.id!==r.liveQuestion?.id)){
     f.state='rejected';drawFollowups(r);save(r);return flush(r)
   }
   const owner=r.account;
   f.state='posting';f.account=owner;
   try{
     const data={id:f.id,text:f.text,question:f.question?.id};
     if(f.attachments?.length){
       const {data:files}=await payload(f.attachments);
       data.files=files.map((data,i)=>({name:f.attachments[i].name,data}))
     }
     // Encoding original files can outlive the owning account or the task.
     if(f.account!==owner||!r.followups.includes(f))return;
     if(key!==liveKey&&r===activeTurn&&!ending&&!f.submitted&&!f.question){
       f.state='pending';delete f.account;drawFollowups(r);await save(r);return flush(r)
     }
     if(r!==activeTurn||ending||key!==liveKey||f.state!=='posting')throw Error('当前连接已变化，请核对原对话。');
     f.submitted=true;
     await api('/studio-chat/'+key+(data.files?'/append-files':'/continue'),{method:'POST',body:JSON.stringify(data),signal:AbortSignal.timeout(data.files?90000:10000)});
     if(f.state==='posting'&&f.account===owner)f.state='queued'
   }catch(e){
     // The owner may have changed before this POST returned. Only the
     // backend's explicit pre-enqueue refusal proves that replay is safe.
     if(e.httpStatus===409&&e.message==='这轮对话已经结束。'&&!f.question&&
        f.account===owner&&['posting','unknown'].includes(f.state)&&r===activeTurn&&!ending){
       refusedChannel.set(f,key);
       f.state='pending';delete f.account;delete f.submitted;delete f.receipt;delete f.detail
     }else if(f.state==='posting'&&f.account===owner){
       f.state=!f.submitted||e.httpStatus&&e.httpStatus<500?'rejected':'unknown';
       f.detail=e.httpStatus===404&&f.attachments?.length?'请重启 MuseVideo2API 后台以启用附件追发。':e.message
     }
   }
   if(r!==activeTurn||ending)return;
   drawFollowups(r);await save(r);
   flush(r)
 }
 function supplement(r,text){
   if(ending||!r)return warn('正在收取最后的附件，消息已留在输入框。');
   const attachments=quote?.asset?[quote.asset,...refs]:refs.slice();
   if(quote?.text)text='> '+quote.text.replaceAll('\n','\n> ')+'\n\n'+text;
   if(attachments.length>10)return warn('连同引用最多 10 个附件。');
   if((r.followups?.length||0)>=40)return warn('本轮已追加 40 条，请在下一轮发送。');
   if(text.length>6000)return warn('单条补充消息最多 6000 字。');
   const f={id:crypto.randomUUID(),text,attachments,state:'pending'};
   if(r.kind==='chat'&&r.partial)markPosition(r,f,r.partial);
   (r.followups||=[]).push(f);
   input.value='';refs=[];quote=null;tray();input.focus();warn('');drawFollowups(r);bottom();save(r);flush(r)
 }
 function stopChat(){
   if(ending)return;
   ending=true;
   update();
   const key=liveKey;
   const current=controller;
   if(key)api('/studio-chat/'+key+'/stop',{method:'POST',body:'{}',signal:AbortSignal.timeout(10000)}).then(reply=>{
     if(!reply.requested)throw Error();
     if(!reply.listening)current?.abort()
   }).catch(()=>{
     if(key!==liveKey)return;
     if(!controller){ending=false;update()}
     warn('未能确认 Muse 已停止，请核对任务状态。')
     current?.abort()
   });
   else current?.abort()
 }
 function settle(r){
   for(const f of r.followups||[]){
     if(f.state==='pending'||f.state==='posting'&&!f.submitted)f.state='rejected';
     else if(['posting','queued','posted'].includes(f.state)){
       f.state='unknown';if(f.receipt?.state==='sending')delete f.receipt
     }
   }
 }
 mascot.querySelector('span').append(working);working.hidden=true;working.setAttribute('role','status');
 const poses=new Image();
 poses.src='./nailong-work.png';
 poses.decode().then(()=>root.classList.add('mc-poses-ready')).catch(()=>{});
 statusLine.setAttribute('role','status');
 const cleanStatus=s=>typeof s==='string'?s.replace(/\s+/g,' ').trim().slice(0,150):'';
 function taskLabel(info){
   const status=cleanStatus(info.status);
   const generic=/^(?:Muse|已连接|Connected|正在工作|努力工作中|处理中|Working|Thinking|正在生成)[.… ]*$/i;
   if(status&&!generic.test(status))return status;
   const step=info.steps?.findLast?.(s=>/^(?:正在运行[：:]|正在(?!生成[.… ]*$)|Running[: ])/i.test(cleanStatus(s)));
   const running=cleanStatus(step).replace(/^(?:正在运行|Running)[：:]\s*/i,'');
   return running||cleanStatus(info.step)||(/^(Muse|已连接|Connected)$/i.test(status)?'':status)
 }
 function setWork(r,label){
   label=cleanStatus(label);
   if(!label||r!==activeTurn||r.work===label&&root.dataset.mascot)return;
   let pose='work',icon='tools';
   if(/回复|回答|撰写|写诗|reply|respond/i.test(label))icon='list';
   else if(/查阅|查找|查证|搜索|检索|调研|阅读|分析|核查|核实|研究|资料|search|research|read|investigat|analy[sz]/i.test(label)){
     pose='research';icon='research'
   }else if(/音频|音效|语音|配音|录音|朗读|听写|转录|audio|speech|transcrib|voice/i.test(label)){
     pose='audio';icon='mic'
   }else if(/视频|拍摄|续拍|剪辑|镜头|分镜|绘图|绘制|画图|图片|图像|剧照|video|image|film|render/i.test(label)){
     pose='video';icon=/核验|校验|检查|验证/.test(label)?'tools':'active'
   }else if(r.kind!=='chat'&&/生成|绘|出图|正在处理请求/.test(label)){pose='video';icon='active'}
   else if(/正在生成|生成素材|generating/i.test(label))icon='active';
   root.dataset.mascot=pose;r.work=label;
   working.hidden=false;statusLine.classList.remove('online');
   for(const el of [working,statusLine]){
     const text=node('b','mc-work-label',label);
     el.replaceChildren(glyph(icon),text);el.title=label;
     el.setAttribute('aria-atomic','true')
   }
   mascot.ariaLabel='打开 Muse 任务动态，'+label
 }
 act('dictate').append(glyph('mic'));act('dictate').onclick=voiceInput;
 const {id:ownerId,text:ownerText}=window.mvOwners;
 const legacyId=id=>/^[a-f0-9]{8}$/i.test(id);
 function sameOwner(a,b){
   if(a===b)return true;
   // Mixed legacy/current servers may supply a short activity ID next to
   // a full task ID. Never compare two complete IDs by suffix.
   const x=String(a||''),y=String(b||'');
   return legacyId(x)&&y.length>8&&y.endsWith(x)||legacyId(y)&&x.length>8&&x.endsWith(y)
 }
 function refreshOwners(force=false){
   if(!root.hidden&&!side.hidden)mvOwners.refresh(force)
 }
 window.addEventListener('mv-pool-changed',()=>refreshOwners(true));
 window.addEventListener('mv-owners-updated',()=>{
   if(scope)scope=ownerId(scope);
   showOwner(liveOwner,ownerState);
   const origin=root.querySelector('.mc-space-owner');
   if(origin)origin.textContent='生成'+ownerText(origin.dataset.id);
   redraw()
 });
 window.addEventListener('focus',()=>{if(detail.open)refreshOwners(true)});
 // The subscription is scoped to one account and one browser tab. Keep
 // capability tokens out of the saved conversation and exported history.
 const accountLine=node('div','mc-account');
 accountLine.hidden=true;
 accountLine.setAttribute('role','status');
 let liveOwner='',ownerState='',connecting=null;
 function showOwner(account,state){
   const full=account?ownerText(account):'';
   if(liveOwner===account&&ownerState===state&&accountLine.title===full)return;
   liveOwner=account;ownerState=state;
   if(full!==accountLine.title){
     accountLine.title=full;
     accountLine.hidden=!full;
     accountLine.replaceChildren();
     if(full){
       const parts=full.split(' · ');
       const name=parts.length>2?parts.slice(1,-1).join(' · '):account;
       accountLine.append(node('span','',parts[0]),node('b','',name));
       if(name!==account)accountLine.append(node('code','',account.slice(-6)))
     }
   }
   window.mvPoolConnection?.(account,state,temporary===account&&!!account);
   if(!busy)idle()
 }
 // A saved turn is only a candidate. The server must first re-open and
 // verify its account, route, and last native send on the owning page.
 let primary='',latestSide=null,mainTurn=null,mainOpening=false,mainRetry=0,switching='',epoch=0;
 let chosen=sessionStorage.getItem('mv.chat.account')||'';
 const manualName='mv.chat.temporary';
 let temporary=sessionStorage.getItem(manualName)||'';
 function selectOwner(account,manual){
   if(account!==chosen){
     schedulePopup?.close();
     epoch++;
     for(const [key,w] of inboxes)if(w.account!==account)stopInbox(key,true);
     latestSide=null;mainTurn=null;primary='';mainRetry=0
   }
   chosen=account;temporary=manual?account:'';
   sessionStorage.setItem('mv.chat.account',chosen);
   sessionStorage.setItem(manualName,temporary);
 }
 function currentTurn(){
   return activeTurn||rows.findLast(r=>!r.inbound&&(!chosen||r.account===chosen))||mainTurn
 }
 function boundTurns(){
   const account=chosen||currentTurn()?.account;
   const seen=new Set(),turns=[];
   if(!account)return turns;
   const since=memory().since||0;
   for(let i=rows.length-1;i>=0;i--){
     const r=rows[i];
     if(r.time<=since)break;
     if(r.inbound||r.account!==account||r.kind!=='chat'||r.thread?.account!==account||!r.thread.id||seen.has(r.thread.id))continue;
     seen.add(r.thread.id);
     if(/^[a-f0-9]{64}$/.test(r.thread.proof||'')&&r.deliveryId&&!r.error&&(r.instruction??r.prompt))turns.push(r)
   }
   return turns
 }
 const nextAttempt=new WeakMap();
 function health(){
   const r=currentTurn(),account=chosen||r?.account;
   if(!account)return;
   const recent=t=>Date.now()-(inboxes.get(t?.time)?.heartbeat||0)<12500;
   const ok=recent(mainTurn)&&boundTurns().every(recent);
   showOwner(account,!navigator.onLine?'网络已断开':ok?'已连接':primary||'正在连接')
 }
 async function mainConnection(account,manual=false){
   if(!account||!navigator.onLine||!loaded)return;
   const version=epoch;
   const cached=mainTurn?.account===account?mainTurn:rows.findLast(t=>t.inbound&&!t.sideThread&&t.account===account&&t.time>(memory().since||0));
   const cursor=cached?.cursor??sessionStorage.getItem('mv.main.'+account);
   const data=await api('/studio-chat/main',{method:'POST',body:JSON.stringify({
     account,cursor,manual:manual||account===temporary
   }),signal:AbortSignal.timeout(45000)});
   if(version!==epoch||!loaded||(!manual&&switching&&switching!==account)||(manual&&busy))throw Error('账号状态已发生变化，请重试。');
   if(data.account!==account||typeof data.cursor!=='string'||!/^[\w-]{24,64}$/.test(data.inbox||''))throw Error('未能核对目标账号。');
   selectOwner(account,manual||account===temporary);
   sessionStorage.setItem('mv.main.'+account,data.cursor);
   mainTurn=cached?.cursor===data.cursor?cached:{inbound:true,cursor:data.cursor,account,time:nextTurnTime(),
     attachments:[],kind:'chat',prompt:'',params:{},events:[],replyFormat:3};
   listen(mainTurn,data.inbox);
   health()
 }
 async function ensureMain(){
   if(!loaded||busy||mainOpening||switching||(connecting&&!chosen)||Date.now()<mainRetry||!navigator.onLine||inboxes.has(mainTurn?.time))return;
   const r=currentTurn(),account=chosen||r?.account;
   if(!account||(!chosen&&!boundTurns().length))return;
   mainOpening=true;
   try{await mainConnection(account)}catch{
     mainRetry=Date.now()+5000;primary='等待重连';health()
   }finally{mainOpening=false}
 }
 window.mvSwitchAccount=async account=>{
   if(switching||busy||!navigator.onLine)throw Error(busy?'当前消息正在发送，请稍后切换。':'暂时无法切换，请稍后重试。');
   switching=account;
   try{
     await startReceiver();
     if(!loaded||busy)throw Error('工作台正在恢复任务，请稍后重试。');
     await mainConnection(account,true);
     mvOwners.refresh(true);
     reconnect()
   }finally{switching=''}
 };
 async function reconnect(){
   if(!loaded||busy||connecting||!navigator.onLine)return;
   const r=boundTurns().find(t=>!inboxes.has(t.time)&&!(nextAttempt.get(t)>Date.now()));
   if(!r)return;
   const follow=(r.followups||[]).filter(f=>f.account===r.account&&['sent','posted'].includes(f.state));
   const keys=[r.instruction??r.prompt,...follow.map(f=>f.text)].map(t=>(t||'').replace(/[\s\u001c-\u001f\u0085]+/g,''));
   if(keys.some(k=>!k)){nextAttempt.set(r,Date.now()+30000);return}
   connecting=r;
   showOwner(r.account,'正在连接');
   try{
     const data=await api('/studio-chat/connect',{method:'POST',body:JSON.stringify({
       account:r.account,thread:r.thread.id,proof:r.thread.proof,delivery_id:r.deliveryId,
       keys,posted:follow.map(f=>f.id)
     }),signal:AbortSignal.timeout(45000)});
     if(!boundTurns().includes(r)||busy||inboxes.has(r.time))return;
     if(data.account!==r.account||data.thread!==r.thread.id||!data.inbox)throw Error();
     listen(r,data.inbox)
   }catch{
     if(boundTurns().includes(r)&&!inboxes.has(r.time)){
       nextAttempt.set(r,Date.now()+10000);primary='等待重连';showOwner(r.account,primary)
     }
   }finally{connecting=null;ensureMain()}
 }
 setInterval(()=>{reconnect();ensureMain();if(loaded&&!busy&&chosen)health()},1500);
 window.addEventListener('online',()=>{mainRetry=0;for(const r of boundTurns())nextAttempt.delete(r);reconnect();ensureMain()});
 window.addEventListener('offline',()=>showOwner(liveOwner,'网络已断开'));
 const inboxes=new Map(),subscriptions='mv.chat.inboxes',inboxClient=crypto.randomUUID();
 function rememberInboxes(){
   try{sessionStorage.setItem(subscriptions,JSON.stringify([...inboxes].map(([time,w])=>[time,w.token,w.revision])))}catch{}
 }
 function stopInbox(time,close=false){
   const watch=inboxes.get(time);
   if(!watch)return;
   clearTimeout(watch.timer);inboxes.delete(time);rememberInboxes();
   if(close)request('/studio-chat/inbox',{method:'POST',body:JSON.stringify({token:watch.token,revision:watch.revision,client:inboxClient,close:true})}).catch(()=>{})
 }
 function receivedVideo(r,file){
   const next=result(file,'video');
   if(r.output?.url===next.url||r.earlierVideos?.some(a=>a.url===next.url))return;
   if(r.output?.kind==='video')r.earlierVideos=taskAssets([...(r.earlierVideos||[]),r.output]);
   r.output=next;delete r.missingVideo;
   record(r,'视频已取回',next.name);
   return next
 }
 function hasReply(r){
   return !!(r.answer||r.output||r.answer===''&&r.layout?.controls?.length||r.nativeAssets?.some(a=>a.kind==='image'&&!a.poster)||r.widgets?.some(w=>w.kind!=='format'))
 }
 // A negative index is a visible Muse video card whose original is not
 // available locally yet. Text (including promises of media) is not a card.
 function pendingVideo(r){
   return Array.isArray(r?.layout?.order)&&r.layout.order.some(e=>e?.[0]==='video'&&e[1]===-1)
 }
 function interrupted(r){
   return r?.kind==='chat'&&!r.job&&!!(r.streamLost||r.error==='上次回复已中断，请核对任务记录后再试。')
 }
 function clearInterruption(r){
   delete r.streamLost;delete r.error;delete r.localNotice;delete r.inboxStatus;
   delete r.liveLabel;delete r.work
 }
 function listenSide(account,side){
   if(!side?.thread||!side.anchor||!side.token)return;
   if(latestSide)stopInbox(latestSide.time);
   latestSide=null;
   // An existing local conversation owns its own arrival sequence.
   if(rows.some(t=>!t.inbound&&t.account===account&&t.thread?.id===side.thread&&
     (!side.proof||!t.thread.proof||t.thread.proof===side.proof)))return;
   latestSide=rows.findLast(t=>t.inbound&&t.account===account&&t.sideThread===side.thread&&t.cursor===side.anchor)||
     {inbound:true,account,sideThread:side.thread,cursor:side.anchor,time:nextTurnTime(),
      attachments:[],kind:'chat',prompt:'',params:{},events:[],replyFormat:3};
   if(!rows.includes(latestSide))while(inboxes.has(latestSide.time))latestSide.time++;
   listen(latestSide,side.token)
 }
 function listen(r,token,revision=0){
   if(typeof token!=='string'||!/^[\w-]{24,64}$/.test(token)||!r.account)return;
   stopInbox(r.time);
   const watch={token,revision,account:r.account,row:r};
   if(currentTurn()===r)showOwner(r.account,'正在核对连接');
   inboxes.set(r.time,watch);rememberInboxes();
   async function receive(){
     if(inboxes.get(r.time)!==watch)return;
     try{
       const data=await api('/studio-chat/inbox',{method:'POST',body:JSON.stringify({token,revision:watch.revision,client:inboxClient}),signal:AbortSignal.timeout(12000)});
       if(inboxes.get(r.time)!==watch)return;
       // Never consume a revision before the stream has committed this turn.
       if(activeTurn===r||!loaded){continuePolling();return}
       if(data.closed||data.account!==r.account||watch.account!==r.account||
          data.thread&&r.thread?.id&&data.thread!==r.thread.id||(r.sideThread&&data.thread!==r.sideThread)||(!rows.includes(r)&&r!==mainTurn&&r!==latestSide)){
         if(r===currentTurn()||r===mainTurn){primary='等待重连';showOwner(r.account,primary)}
         stopInbox(r.time);
         if(rows.includes(r)&&r.thread&&(pendingVideo(r)||/^(进行中|In progress)$/i.test(r.nativeState))){
           r.streamLost=true;
           r.localNotice='接收已断开，任务状态待核对。';
           document.getElementById('turn-'+r.time+'-0')?.replaceWith(render(r));
           redraw();await save(r);
           recoverDeliveries([r])
         }else if(r.inboxStatus==='waiting'&&rows.includes(r)){
           r.inboxStatus='closed';
           document.getElementById('turn-'+r.time+'-0')?.replaceWith(render(r));
           redraw();await save(r)
         }
         return
       }
       watch.errors=0;
       if((chosen||currentTurn()?.account)&&watch.account!==(chosen||currentTurn().account)){
         stopInbox(r.time,true);return
       }
       if(r===mainTurn&&data.moved&&data.moved!==chosen&&!busy&&!switching){
         selectOwner(data.moved,false);showOwner(chosen,'正在连接');reconnect();ensureMain();return
       }
       watch.heartbeat=data.online?Date.now():0;
       if(r===currentTurn()||r===mainTurn){primary=data.online?'正在连接':'正在核对连接';health()}
       if(data.revision>watch.revision){
         const change=data.changes;
         if(r===mainTurn&&change.side)listenSide(r.account,change.side);
         if(r===mainTurn&&change.schedules){
           watch.schedules=change.schedules;redraw()
         }
         if((r===mainTurn||r===latestSide)&&!rows.includes(r)){
           if(!change.bubbles?.length&&!change.widgets?.length&&!change.videos?.length&&!change.assets?.length){
             watch.revision=data.revision;continuePolling();return
           }
           if(rows.at(-1)?.time>=r.time){
             inboxes.delete(r.time);r.time=nextTurnTime();
             while(inboxes.has(r.time))r.time++;
             inboxes.set(r.time,watch)
           }
           rows.push(r);q('.mc-empty')?.remove()
         }
         if(r.thread?.id&&change.thread&&r.thread.id!==change.thread){
           stopInbox(r.time);
           return
         }
         if(change.proof&&r.thread?.proof&&change.proof!==r.thread.proof){stopInbox(r.time);showOwner('','会话已变更');return}
         if(change.thread&&!r.sideThread)bindThread(r,data.account,change.thread,change.proof);
         const rejoined=interrupted(r)&&!!(change.bubbles?.length||change.videos?.length||change.task);
         if(rejoined)clearInterruption(r);
         const unconfirmed=deliveryEnded(r);
         if(Array.isArray(change.bubbles)&&change.bubbles.length&&change.bubbles.every(b=>typeof b==='string')){
           r.bubbles=change.bubbles;r.answer=r.bubbles.join('\n\n')
         }
         if(Array.isArray(change.layout?.styles))r.layout=change.layout;
         else if(change.bubbles)delete r.layout;
         if(change.layout)rememberOrder(r);
         if(change.widgets){
           const received=readWidgets(change.widgets);
           for(const item of received){
             if(item.kind==='markdown'&&item.text==null){
               const cached=r.widgets?.find(old=>old.kind==='markdown'&&sameFile(old.origin,item.origin));
               if(cached?.text!=null){item.text=cached.text;item.preview=cached.preview}
             }
             const prior=r.widgets?.find(old=>old.kind==='choices'&&item.kind==='choices'&&JSON.stringify(old.options)===JSON.stringify(item.options));
             if(prior?.chosen!=null)item.chosen=prior.chosen
           }
           r.widgets=received
         }
         if(change.task)applyTask(r,change.task);
         if(change.acks)applyAcks(r,change);
         applyMoods(r,change.moods);
         if(!rejoined&&!('image_pending' in change)&&!('library_pending' in change)&&!change.layout&&!change.bubbles&&!change.assets&&!change.videos&&!change.video&&!change.widgets&&!(change.acks&&replyPlan(r).inline.size)){
           watch.revision=data.revision;
           redraw();await save(r);rememberInboxes();
           continuePolling();return
         }
         if('image_pending' in change)r.imagePending=change.image_pending;
         if('library_pending' in change)libraryStatus(r,change.library_pending);
         if(change.assets){
           const primary=r.output&&r.nativeAssets?.findIndex(a=>a.url===r.output.url);
           acceptReplyAssets(r,change.assets);
           if(primary>=0&&r.nativeAssets[primary]?.kind===r.output?.kind)r.output=r.nativeAssets[primary];
           if(!r.output)r.output=r.nativeAssets.find(a=>a.kind==='image'&&!a.poster)
         }
         for(const file of change.videos||(change.video?[change.video]:[]))receivedVideo(r,file);
         if(r.stopped&&(change.video||change.videos?.length)){
           delete r.stopped;delete r.error;delete r.localNotice
         }
         if(hasReply(r)){
           delete r.inboxStatus;r.receivedAt??=Date.now()
         }
         if(unconfirmed&&hasReply(r)){
           delete r.receipt;delete r.error;drawReceipt(r)
         }
         watch.revision=data.revision;
         const row=document.getElementById('turn-'+r.time+'-0');
         const follow=pinned;
         if(r.followups?.length)drawFollowups(r);
         if(row)replaceReply(row,r);
         else if(r.inbound)list.append(render(r));
         else if(unconfirmed)document.getElementById('turn-'+r.time+'-1')?.after(render(r));
         if(follow)bottom();
         if(rows.at(-1)!==r){
           readyLink.replaceChildren(button('Muse 有新消息 · 查看',()=>{readyLink.hidden=true;locateTask(r)}));
           readyLink.hidden=false
         }
         redraw();await save(r);rememberInboxes()
       }
     }catch{
       if(inboxes.get(r.time)===watch){
         watch.heartbeat=0;
         if(currentTurn()===r||r===mainTurn){primary='等待重连';showOwner(r.account,primary)}
         // A transient HTTP failure says nothing about the reader. In
         // particular file-only turns may have no second way to reconnect.
         watch.errors=(watch.errors||0)+1
       }
     }
     continuePolling()
   }
   function continuePolling(){
     const backoff=watch.errors?Math.min(5000,650*2**Math.min(3,Math.max(0,watch.errors-2))):0;
     if(inboxes.get(r.time)===watch)watch.timer=setTimeout(receive,Math.max(backoff,document.hidden?1200:650))
   }
   watch.timer=setTimeout(receive,80)
 }
 function applyAcks(r,info){
   let followChanged=false;
   for(const ack of info.ack?[info.ack]:info.acks||[]){
     const item=r.followups?.find(v=>v.id===ack.id);
     if(item&&item.state!=='sent'&&(!item.account||sameOwner(item.account,r.account))){
       const receipt=readReceipt(ack.receipt);
       if(item.state===ack.state&&item.receipt?.text===receipt?.text&&item.receipt?.state===receipt?.state)continue;
       item.receipt=receipt;item.detail=ack.detail;
       if(item.pick&&ack.state==='rejected'){
         const w=r.layout?.controls?.find(v=>pickKey(r,v)===item.pick);
         if(w)delete w.chosen
       }
       item.state=ack.state;followChanged=true;
       if(item.state==='sent')record(r,'补充消息已送达',item.text)
     }
   }
   if(followChanged)drawFollowups(r);
   return followChanged
 }
 function refreshWorks(){
   window.mvRecent();
   window.dispatchEvent(new Event('mv-chat-image'))
 }
 function libraryStatus(r,pending){
   if(r.libraryPending&&!pending)refreshWorks();
   r.libraryPending=pending
 }
 function acceptReplyAssets(r,items){
   const assets=taskAssets(items);
   const added=r.kind==='chat'&&assets.some(a=>a.kind==='image'&&!a.poster&&a.url&&
     !r.nativeAssets?.some(old=>old.url===a.url&&!old.poster));
   r.nativeAssets=assets;
   if(added)refreshWorks()
 }
 function applyTask(r,info){
   if(Array.isArray(info.history))r.nativeHistory=info.history;
   if('image_pending' in info)r.imagePending=info.image_pending;
   if('library_pending' in info)libraryStatus(r,info.library_pending);
   if(Array.isArray(info.assets))acceptReplyAssets(r,info.assets);
   if(typeof info.reply==='string')r.mediaReply=info.reply;
   if(info.title){
     if(r.nativeTitle&&r.nativeTitle!==info.title){delete r.nativeSchedule;delete r.nativeState;delete r.nativeSteps;delete r.nativeGenerating;delete r.nativeSummary}
     r.nativeTitle=info.title
   }
   if(typeof info.task_state==='string'){
     r.nativeState=info.task_state;
     if(!/^(已定时|Scheduled)$/i.test(info.task_state))delete r.nativeSchedule
   }
   if(info.schedule&&typeof info.schedule.body==='string'){
     r.nativeSchedule=info.schedule;
     delete r.nativeSteps;delete r.nativeGenerating
   }
   if(info.description)r.nativeSummary=info.description;
   if(info.generating)r.nativeGenerating=info.generating;
   if(Array.isArray(info.steps)&&info.steps.length){
     r.nativeSteps=info.steps.map((label,i)=>{
       const prev=r.nativeSteps?.[i];
       return prev?.label===label&&prev.account===r.account?prev:{label,account:r.account,at:Date.now()}
     })
   }
   for(const d of info.details||[]){
     const ev=r.nativeSteps?.[d.index];
     if(ev?.label===d.label&&ev.account===r.account&&typeof d.body==='string'){
       ev.body=d.body;ev.heading=d.heading;ev.assets=taskAssets(d.assets);ev.documents=d.documents
     }
   }
 }
 function bindThread(r,account,id,proof){
   if(!account||account!==r.account||typeof id!=='string'||id==='new'||!/^[\w-]{1,160}$/.test(id))return;
   if(proof===undefined&&r.thread?.account===account&&r.thread.id===id)return;
   r.thread={account,id};
   if(typeof proof==='string'&&/^[a-f0-9]{64}$/.test(proof))r.thread.proof=proof
 }
 function activity(r,info){
   if(typeof info.official_notice==='string'&&info.official_notice){
     const texts=Array.isArray(info.notice_bubbles)&&info.notice_bubbles.every(t=>typeof t==='string')&&
       info.notice_bubbles.join('\n\n')===info.official_notice?info.notice_bubbles:[info.official_notice];
     (r.officialNotices||=[]).push({account:info.account,text:info.official_notice,bubbles:texts,layout:info.notice_layout})
   }
   if(info.collecting&&r===activeTurn){
     collecting.add(r);
     liveKey='';update()
   }
   if(info.handoff&&r===activeTurn){
     collecting.delete(r);
     liveKey='';ending=false;
     delete r.liveQuestion;
     update()
   }
   if(info.assignment&&r.kind==='chat'){
     const a=info.assignment;
     if(a.account===info.account&&a.attempt===(r.route?.length||0)+1){
       (r.route||=[]).push(a);
       r.quotaSwitches=a.quota;
       if(a.attempt>1){
         liveKey='';ending=false;
         record(r,a.quota?'额度不足，已换号接续':'已重新分配账号','',Date.now(),a.account)
       }
     }
   }
   if(info.account){
     const account=ownerId(info.account,r.account);
     if(currentTurn()===r){
       selectOwner(account,temporary===account);
       if(liveOwner!==account||!inboxes.has(r.time))showOwner(account,'正在连接')
     }
     if(r.nativeAccount&&!sameOwner(account,r.nativeAccount)){
       // Freeze already received steps with the account that actually produced them.
       const past=(r.ownerHistory||=[]);
       for(const task of r.nativeHistory||[])past.push({...task,account:r.nativeAccount});
       if(r.nativeSteps?.length)past.push({account:r.nativeAccount,title:r.nativeTitle||r.prompt,
         steps:r.nativeSteps.map(ev=>ev.label),details:r.nativeSteps.map((ev,index)=>({...ev,index}))});
       delete r.liveQuestion;delete r.receipt;delete r.liveLabel;delete r.bubbles;delete r.layout;applyMoods(r,[]);drawReceipt(r);
       delete r.nativeSchedule;delete r.nativeState;delete r.undelivered;delete r.nativeTitle;delete r.nativeSummary;delete r.nativeSteps;delete r.nativeGenerating;delete r.nativeHistory;delete r.nativeAssets;delete r.imagePending;delete r.mediaReply;
       for(const f of r.followups||[]){
         if(!f.account||sameOwner(f.account,account))continue;
         if(f.state==='posting'&&!f.submitted&&!f.question){
           f.state='pending';delete f.account
         }else if(['posting','queued','posted'].includes(f.state)){
           f.state='unknown';delete f.receipt
         }
       }
       delete r.thread;r.account=account;drawFollowups(r)
     }
     r.account=r.nativeAccount=account
   }
   // Only the old worker can certify an accepted message never left its queue.
   // One-shot reset by assignment. Repeated media snapshots must not replay it.
   if(info.unsent?.length&&info.account){
     for(const f of r.followups||[]){
       if(!f.question&&!f.pick&&info.unsent.includes(f.id)&&!sameOwner(f.account,info.account)&&f.state!=='sent'){
         f.account=info.account;f.state='pending';
         delete f.submitted;delete f.receipt;delete f.detail
       }
     }
     drawFollowups(r)
   }
   if(info.thread)bindThread(r,info.account,info.thread,info.proof);
   if(info.not_sent===true){
     r.notSent=true;
     if(['local','muse'].includes(info.attachment_source))r.attachmentSource=info.attachment_source
   }
   if(info.stopped)r.stopped=true;
   if(info.assignment||info.thread||info.stopped||info.not_sent)save(r);
   if(info.inbox)listen(r,info.inbox);
   if(info.waiting&&r===activeTurn&&!waitNotice.parentNode)statusLine.after(waitNotice);
   const structure=Array.isArray(info.layout?.styles)||Array.isArray(info.bubbles)&&info.bubbles.length;
   if(structure&&(!info.bubbles||info.bubbles.length||!r.bubbles?.length)){
     if(Array.isArray(info.layout?.styles))r.layout=info.layout;
     else delete r.layout;
     if(Array.isArray(info.bubbles)&&info.bubbles.every(b=>typeof b==='string'))r.bubbles=info.bubbles;
     rememberOrder(r);
     if(r.followups?.length)drawFollowups(r);
     else liveViews.get(r)?.()
   }
   if(r.kind==='chat'){
     if(info.video&&receivedVideo(r,info.video)){
       save(r);window.mvRecent()
     }else if(info.closed&&info.missing_video&&!r.output)r.missingVideo=true
   }
   if('receipt' in info){
     const next=readReceipt(info.receipt);
     if(r.receipt?.state!==next?.state||r.receipt?.text!==next?.text){
       r.receipt=next;drawReceipt(r);
       if(next)record(r,next.text)
     }
   }
   if(r.kind!=='chat'){
     const question=info.question;
     const group=question&&readWidgets([{kind:'choices',options:question.options}])[0];
     r.liveQuestion=!info.closed&&info.channel&&typeof question?.id==='string'&&question.id&&
       typeof question.text==='string'&&group?.kind==='choices'?{...group,id:question.id,text:question.text}:null
   }
   if(r===activeTurn){
     if(info.closed){if(r.kind==='chat'&&!collecting.has(r))ending=true;liveKey='';update()}
     else if(info.channel&&!ending&&liveKey!==info.channel){liveKey=info.channel;flush(r);update()}
   }
   if(Array.isArray(info.carried)&&info.carried.length){
     const transferred=(r.followups||[]).filter(f=>info.carried.includes(f.id));
     for(const f of transferred){f.state='sent';f.account=r.account;delete f.receipt;delete f.detail}
     if(transferred.length)drawFollowups(r)
   }
   const moodChanged=applyMoods(r,info.moods);
   if(applyAcks(r,info)||moodChanged||structure)save(r);
   applyTask(r,info);
   if(r.kind==='chat'){
     if(!info.video&&('status' in info||info.step||info.steps||info.description))r.liveLabel=taskLabel(info);
     const label=r.receipt?.text||r.liveLabel||(r.partial?'正在回复':'等待 Muse 回复');
     if(label!==r.work){
       setWork(r,label);
       if(!r.receipt)record(r,r.work)
     }
   }
   scheduleRedraw()
 }
 function idle(){
   delete root.dataset.mascot;mascot.ariaLabel='打开 Muse 任务动态';
   working.hidden=true;working.textContent='';working.title='';
   const online=ownerState==='已连接'&&!!liveOwner&&navigator.onLine;
   statusLine.textContent=ownerState||(connected?'等待账号连接':'本机记录');statusLine.classList.toggle('online',online);
   statusLine.title=online?'正在接收此账号的 Muse 消息':statusLine.textContent;
   if(online)statusLine.prepend(glyph('bolt'))
 }
 const motion=matchMedia('(prefers-reduced-motion: no-preference)');
 side.hidden=true;side.id='mcInspector';side.ariaLabel='Muse 任务与空间';
 let closing=null;
 function cancelMotion(){
   closing=null;
   for(const el of [head,side,badge])for(const animation of el.getAnimations())animation.cancel();
   head.hidden=head.inert
 }
 function taskVisibility(visible){
   mascot.ariaExpanded=taskButton.ariaExpanded=String(visible);
   head.inert=visible;
   head.hidden=visible
 }
 function stopPolling(){
   clearTimeout(sideTimer);sideTimer=null;
   sideRequest?.abort();sideRequest=null
 }
 function resetSide(){
   cancelMotion();stopPolling();
   root.classList.remove('wide-space')
 }
 function hideSide(){
   resetSide();side.hidden=true;root.classList.remove('with-side','with-space');
   taskVisibility(false)
 }
 function closeTasks(){
   if(closing)return;
   localStorage.setItem('mv.side','closed');
   const finish=()=>{
     const restore=side.contains(document.activeElement);
     hideSide();
     if(restore)mascot.focus({preventScroll:true});
     if(motion.matches)head.animate([
       {opacity:0,translate:'0 -10px',scale:.74},
       {opacity:1,translate:'0 1px',scale:1.03,offset:.78},
       {opacity:1,translate:'0 0',scale:1}
     ],{duration:245,easing:'ease-out'})
   };
   if(!motion.matches)return finish();
   // Reverse an opening panel from its current frame, without flashing the badge.
   const {opacity,translate}=getComputedStyle(side);
   closing=side.animate([{opacity,translate},{opacity:0,translate:'34px'}],
     {duration:145,easing:'ease-in',fill:'forwards'});
   closing.onfinish=event=>{if(event.target===closing)finish()}
 }
 let returnToTasks=false;
 function closeSpace(){
   if(returnToTasks)openTasks();else hideSide()
 }
 const closeSide=button('关闭侧栏',()=>{
   if(root.classList.contains('with-space'))return closeSpace();
   closeTasks()
 },'close');closeSide.className='mc-side-close';
 const profile=button('编辑对话记忆',editMemory,'pencil');
 const portraitFrame=q('.mc-disc').cloneNode(true);portraitFrame.classList.add('mc-portrait');
 badge.append(portraitFrame,profile,node('strong','','Muse'),statusLine,accountLine);
 const taskButton=button('任务动态',()=>openTasks());
 taskButton.setAttribute('aria-controls',side.id);mascot.ariaExpanded='false';
 function inspectTurn(r){
   openTasks();
   const item=allTasks().find(t=>t.r===r);
   if(item)openDetail(item)
 }
 mascot.onclick=()=>{
   tab=0;scope='';
   openTasks();
   closeSide.focus({preventScroll:true})
 };
 taskButton.prepend(glyph('tasks'));taskButton.ariaExpanded='false';
 q('.mc-shortcuts').prepend(taskButton);
 root.append(side,detail);
 let tab=0,remote=[],sideTimer=null,activeId='',chosenStep=null,scope='',sideRequest=null,connected=false;
 const dayKey=date=>[date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-');
 const monthDay=new Intl.DateTimeFormat('en-US',{month:'short',day:'numeric'});
 const closedDays=new Set();
 try{
   for(const key of JSON.parse(localStorage.getItem('mv.chat.closedDays')||'[]')){
     if(/^\d{4}-\d{2}-\d{2}$/.test(key))closedDays.add(key)
   }
 }catch{}
 function dayGroup(date,today){
   const key=dayKey(date),group=node('section','mc-group'),tasks=node('div','mc-day-tasks');
   const year=date.getFullYear()===today.getFullYear()?'':', '+date.getFullYear();
   const label=key===dayKey(today)?'今天':monthDay.format(date)+year;
   const fold=button(label,()=>{
     if(!closedDays.delete(key))closedDays.add(key);
     sync();
     try{localStorage.setItem('mv.chat.closedDays',JSON.stringify([...closedDays]))}catch{}
   });
   function sync(){
     tasks.hidden=closedDays.has(key);fold.ariaExpanded=String(!tasks.hidden);
     fold.title=(tasks.hidden?'展开':'收起')+' '+label
   }
   tasks.id='mc-day-'+key;fold.className='mc-day';fold.dataset.day=key;
   fold.setAttribute('aria-controls',tasks.id);fold.append(glyph('chevron'));
   sync();group.append(fold,tasks);scroll.append(group);return tasks
 }
 function showSide(space){
   resetSide();side.hidden=false;root.classList.add('with-side');root.classList.toggle('with-space',space);
   taskVisibility(!space)
 }
 function spaceView(w,r){
   if(mdSession&&!mdSession.close())return;
   closePreview();
   if(!root.classList.contains('with-space'))returnToTasks=!side.hidden;
   showSide(true);
   const head=node('div','mc-space-head'),pane=node('div','mc-space-pane');
   const wide=button('切换宽屏',()=>root.classList.toggle('wide-space'));wide.textContent='◫';
   const more=button('空间操作');more.textContent='•••';
   const heading=node('strong','',w.name);heading.title=w.name;
   head.append(wide,heading,more,closeSide);
   const popupList=node('div');
   popupList.append(button('用此空间继续提问',()=>{
     if(quote)return warn('请先处理正在引用的消息。');
     quote={text:[w.name,w.body||r.answer].filter(Boolean).join('\n').slice(0,1800),anchor:'turn-'+r.time+'-0',name:'Muse 空间'};
     mode.value='auto';tray();if(innerWidth<760)closeSpace();input.focus()
   }));
   if(w.cover){
     const a=node('a','','保存封面');a.download='Muse 空间.png';a.href='data:image/png;base64,'+w.cover;popupList.append(a)
   }
   popup(more,popupList);
   if(w.preview||w.cover){
     const img=node('img');img.src='data:image/png;base64,'+(w.preview||w.cover);img.alt=w.name;
     img.title='切换原始尺寸';img.onclick=()=>img.classList.toggle('actual');pane.append(img)
   }
   const full=node('article','mc-space-copy');
   const origin=node('small','',r.account?'生成'+ownerText(r.account):'Muse 空间');
   if(r.account){origin.className='mc-space-owner';origin.dataset.id=r.account;mvOwners.refresh()}
   full.append(origin,node('h2','',w.name));
   if(w.body)full.append(rich(w.body));
   else full.append(node('p','','这里保留了空间预览，完整交互需使用生成该空间的账号打开。'));
   if(/^\/library\/artifacts\/[\w-]+$/.test(w.path)){
     const link=node('a','mc-origin','打开 Muse 原空间 ↗');
     link.href='https://muse.ai'+w.path;link.rel='noopener noreferrer';link.target='_blank';
     link.textContent='打开原空间 ↗';link.title='请使用生成账号打开完整交互空间';head.insertBefore(link,more)
   }
   if(w.preview||w.cover)heading.append(node('small','mc-preview-tag','预览'));
   pane.append(full);side.replaceChildren(head,pane)
 }
 function spaceCard(w,r){
   const b=button('打开空间 '+w.name,()=>spaceView(w,r));b.className='mc-file mc-space';b.replaceChildren();
   const addImg=(host,data,alt)=>{if(!data)return;const img=node('img');img.src='data:image/png;base64,'+data;img.alt=alt;host.append(img)};
   addImg(b,w.cover,w.name);
   const cap=node('span','mc-caption'),label=node('span');addImg(cap,w.icon,'');
   if(!w.icon)cap.append(glyph('library'));
   label.append(node('strong','',w.name),node('small','','空间'));cap.append(label);b.append(cap);return b
 }
 let redrawFrame=0;
 function scheduleRedraw(){
   if(!root.hidden&&!side.hidden&&!root.classList.contains('with-space')&&!redrawFrame)redrawFrame=requestAnimationFrame(redraw)
 }
 function record(r,label,body='',at=Date.now(),account=''){
   if(!label)return;
   const events=r.events||=[];
   if(account)r.account=ownerId(account,r.account);
   const prev=events.at(-1);
   if(prev?.label===label&&prev.account===r.account&&prev.body===body)return;
   if(events.length<180)events.push({label,body,at,account:r.account});
   scheduleRedraw()
 }
 const clock=ms=>{const d=new Date(ms);return d.getHours()+':'+String(d.getMinutes()).padStart(2,'0')};
 function timeline(r,t){
   const id=t?.id||r.taskId||r.job?.id||'local-'+r.time;
   const rawTime=r?.time||1000*(t?.created_at||t?.updated_at||0);
   const time=Number.isFinite(new Date(rawTime).getTime())?rawTime:0;
   // The sidebar poll can lag the job poll by several seconds during rotation.
   const currentAccount=r?.account;
   const stale=!!(currentAccount&&[t?.account,t?.mv_activity?.account].some(a=>a&&!sameOwner(a,currentAccount)));
   if(stale||r?.recovered)t=null;
   const native=t?.mv_activity;
   const prompt=String(native?.title||r?.nativeTitle||r?.prompt||r?.attachments?.[0]?.name||t?.prompt||t?.kind||'对话');
   // A lost local poll is recoverable. Only the server can declare this job failed.
   const lost=interrupted(r)||r?.inboxStatus==='closed';
   const paused=!!(r?.job&&r.error)||lost;
   const official=native?.task_state||r?.nativeState;
   const officialDone=/^(已完成|Completed)$/i.test(official);
   const officialRunning=/^(进行中|In progress)$/i.test(official);
   const blocked=/^(已屏蔽|Blocked)$/i.test(official);
   const scheduled=/^(已定时|Scheduled)$/i.test(official);
   const schedule=scheduled?(native?.schedule||r?.nativeSchedule||{}):null;
   const officialFailure=/^(未完成|已取消|失败|错误|Error|Failed|Cancelled)$/i.test(official);
   const failed=officialFailure||(!blocked&&!scheduled&&!officialRunning&&!officialDone&&!!((r?.error&&!paused)||r?.undelivered||t?.error||['failed','cancelled'].includes(mvTaskState(t?.status))));
   const receiving=!scheduled&&pendingVideo(r)&&!lost&&!blocked&&!failed&&!r.stopped;
   const done=!scheduled&&!receiving&&!blocked&&!failed&&!officialRunning&&!!(officialDone||!lost&&(r?.receivedAt||r?.answer||
     (r?.output&&r!==activeTurn)||mvTaskState(t?.status)==='completed'));
   const needsChoice=r?.liveQuestion&&!r.followups?.some(f=>f.question===r.liveQuestion.id);
   const textReply=r?.kind==='chat'&&r.answer&&!r.output&&!r.nativeAssets?.length&&!r.widgets?.length;
   const state=officialFailure||blocked||scheduled?official:receiving?'正在接收视频':officialDone?official:lost?'接收已断开':officialRunning?official:r?.stopped?'已请求中止':failed?'未完成':done?(textReply?'已回复':'已完成'):paused?'查询暂停':needsChoice?'等待选择':t?.status==='queued'?'排队中':'进行中';
   const byStep=new Map();
   const eventFrom=(source,label,index)=>{
     if(!byStep.has(source)){
       const details=Array.isArray(source.details)?source.details:[];
       byStep.set(source,new Map(details.filter(Boolean).map(d=>[d.index,d])))
     }
     const entry=byStep.get(source).get(index);
     const d=entry?.label===label?entry:null;
     return {label:String(label),body:d?.body,heading:d?.heading,assets:d?.assets,documents:d?.documents,account:source.account||r?.account,at:time}
   };
   const original=Array.isArray(native?.steps)&&native.steps.length?native.steps.map((label,index)=>({
     ...eventFrom(native,label,index),at:r?.nativeSteps?.[index]?.at||time
   })):r?.nativeSteps;
   const events=original?.length?original.slice():[{label:'已开始',body:prompt,at:time},...(r?.events||[])];
   // Anchor native activity before adding history and account handoffs.
   const generating=native?.steps?.length?native.generating:r?.nativeGenerating;
   if(original?.length&&generating&&officialRunning&&!paused&&!r?.stopped){
     for(const [index,label] of Object.entries(generating)){
       if(Number.isInteger(+index)&&events[index]&&typeof label==='string'&&label)
         events[index]={...events[index],generating:label}
     }
   }
   // A follow-up can finish its own workflow before the media worker has a file.
   if(!done&&!failed&&!paused&&r?.job&&/^(已完成|Completed|Done)$/i.test(events.at(-1)?.label)){
     events.push({label:'等待'+labels[r.kind]+'文件',at:events.at(-1).at,
       body:'Muse 已完成这一步，工作台仍在查询原任务。取得可用文件后会在对话里显示。'})
   }
   const history=native?.history||r?.nativeHistory;
   if(Array.isArray(history)||r?.ownerHistory?.length){
     const past=[];
     for(const task of [...(r?.ownerHistory||[]),...(Array.isArray(history)?history:[])]){
       if(!task?.title||!Array.isArray(task.steps))continue;
       past.push({section:true,label:String(task.title),at:time});
       task.steps.forEach((label,i)=>past.push({...eventFrom(task,label,i),history:true}))
     }
     if(past.length)events.unshift(...past,{section:true,label:prompt,at:time})
   }
   const route=t?.account_route||r?.route;
   const parts=Array.isArray(route)?route.filter(a=>a?.account):[];
   const account=ownerId(t?.account||r?.account||parts.at(-1)?.account||native?.account,r?.account);
   for(const [i,ev] of events.entries()){
     if(ev.account)events[i]={...ev,account:ownerId(ev.account,original?.length?account:'')}
   }
   for(const [i,a] of parts.entries()){
     const prev=parts[i-1],saved=r?.route?.[i];
     const prior=saved?.attempt===a.attempt?saved?.account:'';
     const stepOwner=ownerId(a.account,i===parts.length-1?account:prior);
     if(!original?.length||parts.length>1){
       const action=prev&&a.quota>prev.quota?'额度不足，切换':prev?'重新分配':'已分配';
       events.splice(original?.length?i:events.length,0,{label:action+ownerText(stepOwner),
         routeAttempt:i,body:'第 '+a.attempt+' 次尝试',at:a.at*1000,account:stepOwner})
     }
   }
   if(!original?.length)events.sort((a,b)=>a.at-b.at);
   const last=r?.receivedAt||t?.updated_at*1000||events.at(-1).at;
   const description=String((r?.recovered?'已在本机补拼完整视频':'')||native?.description||r?.nativeSummary||native?.reply||r?.mediaReply||r?.answer||t?.error||(paused&&done?'服务端已完成，可取回结果':attachmentErrorText(r))||r?.partial||(r&&summary(r))||(done?(labels[t?.kind]||'')+'任务已完成':failed?'任务未能完成':t?mvStage(t)[0]:events.at(-1).label));
   if(receiving)events.push({label:'工作台正在接收视频',at:last,account,body:'Muse 已返回视频卡片，正在取回可播放的文件。'});
   if(done||failed||blocked){
     const terminal=events.find(e=>!e.history&&!e.section&&(e.label===state||done&&/^(Completed|Done)$/i.test(e.label)));
     // The badge and the native step list are independent. Even a completed
     // panel may contain only its start step, with no summary button.
     if(!terminal&&!(original?.length&&(officialDone||officialFailure||blocked))){
       const group=events.findIndex(e=>!e.history&&/^(?:子智能体|Subagent)\s*\d+$/i.test(e.label));
       events.splice(group<0?events.length:group,0,{label:state,at:last,body:description,account,terminal:true})
     }else if(terminal)events[events.indexOf(terminal)]={...terminal,terminal:true}
   }
   else if(!original?.length&&t&&events.at(-1).label!==mvStage(t)[0])events.push({label:mvStage(t)[0],body:mvStage(t)[2],at:last,account});
   return {r,t,id,time,prompt,state,account,events,description,done,failed,paused,blocked,schedule}
 }
 // Remote snapshots are immutable until the next poll. Reuse their timelines
 // on progress ticks, never cache mutable conversation rows or stale aliases.
 const remoteTimelines=new WeakMap();
 function allTasks(){
   const server=new Map(remote.map(t=>[t.id,t]));
   const items=rows.filter(r=>!r.sideThread||r.nativeTitle||r.taskId).map(r=>{
     const id=r.taskId||r.job?.id,t=server.get(id);
     if(id)server.delete(id);
     return timeline(r,t)
   });
   for(const t of server.values()){
     let cached=remoteTimelines.get(t);
     if(cached?.revision!==mvOwners.revision){
       cached={revision:mvOwners.revision,item:timeline(null,t)};
       remoteTimelines.set(t,cached)
     }
     items.push(cached.item)
   }
   return items.sort((a,b)=>b.time-a.time)
 }
 function closePreview(){
   q('.mc-task-preview[open]')?.close();
   q('.mc-attachment-preview[open]')?.close()
 }
 function previewTask(asset,text=''){
   closePreview();
   const d=node('dialog','mc-task-preview'),bar=node('div','mc-preview-bar');
   d.ariaLabel=text?'消息预览':'作品预览';
   if(asset){
     const download=node('a','','下载');
     download.href=url(asset);download.download=asset.name;bar.append(download)
   }
   bar.append(button('关闭预览',()=>d.close(),'close'));d.append(bar);
   if(asset){
     list.querySelectorAll('audio,video').forEach(v=>v.pause());
     const player=media(asset);
     if(asset.kind==='image')player.onclick=null;
     d.append(player)
   }
   if(text)d.append(node('div','mc-preview-text',text));
   d.onclose=()=>{d.querySelectorAll('video,audio').forEach(v=>v.pause());d.remove()};
   d.onkeydown=e=>{if(e.key==='Escape'){e.preventDefault();d.close()}};
   root.append(d);
   if(innerWidth<=850)d.showModal();else d.show()
 }
 function locateTask(r,mine=false){
   closePreview();
   const target=document.getElementById('turn-'+r.time+'-'+Number(mine))||document.getElementById('turn-'+r.time+'-1');
   locate(target);
   // On small screens the drawer covers the feed. Show the target above it as well.
   if(innerWidth<=850)previewTask(mine?r.attachments?.[0]:r.output,(mine?userText(r):summary(r))||r.prompt)
 }
 // Only locally retained media are usable in a historical task. Blob URLs
 // from the upstream browser must never be treated as workbench addresses.
 function taskAssets(items){
   const files=[];
   if(!Array.isArray(items))return files;
   for(const a of items.slice(0,32)){
     if(!a||!['image','video','audio'].includes(a.kind))continue;
     if(a.file instanceof Blob&&!a.url){files.push(a);continue}
     try{
       const u=new URL(a.url,location.origin);
       if(u.origin!==location.origin||u.username||u.password||!/^\/(?:studio-task-media|v1\/media)\/[^/]+$/.test(u.pathname))continue;
       const name=decodeURIComponent(u.pathname.split('/').pop());
       if(/[\\/\0]/.test(name)||name.includes('..'))continue;
       files.push({kind:a.kind,url:u.pathname+u.search,name:String(a.name||name),poster:!!a.poster,bytes:a.bytes})
     }catch{}
   }
   return files
 }
 function publishedFiles(t){
   if(!['image','video','audio'].includes(t?.kind))return [];
   const files=Array.isArray(t.data)?t.data.filter(a=>a?.url):[];
   if(files.length)return files;
   const file=[t.result,t.video,t].find(a=>a?.url);
   return file?[file]:[]
 }
 function hasTaskFiles({r,t,events}){
   return r?.widgets?.some(w=>['markdown','document','space','audio'].includes(w.kind))||
     r?.output||r?.nativeAssets?.length||t?.mv_activity?.assets?.length||publishedFiles(t).length||
     events.some(e=>!e.history&&e.assets?.length)
 }
 function taskResults(item,step,summaryStep){
   const {r,t,events}=item;
   const final=[];
   if(r?.earlierVideos)final.push(...taskAssets(r.earlierVideos));
   if(r?.output)final.push(r.output);
   const files=publishedFiles(t);
   if(!r?.output||files.length>1){
     for(const it of files)try{final.push(result(it,t.kind))}catch{}
   }
   for(const w of r?.widgets||[])if(w.kind==='audio')final.push(w);
   const outputs=taskAssets(final);
   const collected=new Map();
   const usable=e=>!e.history&&!e.section&&e.routeAttempt==null&&(!e.account||sameOwner(e.account,item.account));
   const sources=summaryStep?[step,...events.filter(e=>e!==step&&usable(e))]:[step];
   const assets=summaryStep?taskAssets(t?.mv_activity?.assets||r?.nativeAssets):[];
   for(const ev of sources)assets.push(...taskAssets(ev.assets));
   // Some native generation panes supply only metadata or a poster. Attach
   // the workbench file to the last corresponding production step, never to
   // delegations, inspections, failures or similarly titled older attempts.
   const production={
     video:/^(?:(?:生成|制作|创建).*(?:视频(?!项目|目录|文件夹)|短片)|重新编码|导出.*(?:视频|mp4)|拼接.*视频|(?:generate|render|export|encode)\w* .*video)/i,
     image:/^(?:生成.*(?:照片|图片|图像|插画)|绘制|generate\w* .*image)/i,
     audio:/^(?:生成.*(?:音频|语音|旁白)|合成.*语音|generate\w* .*audio)/i
   };
   const fallback=outputs.filter(a=>{
     if(summaryStep)return true;
     if(!item.done||!usable(step)||assets.some(f=>f.kind===a.kind))return false;
     return events.findLast(e=>usable(e)&&!/(失败|failed|取消|cancelled|视频项目目录|视频文件夹)/i.test(e.label)&&
       production[a.kind].test(e.label.replace(/^(?:已完成|Completed)[：:]\s*/i,'')))===step
   });
   const playable=fallback.some(a=>a.kind==='video')||assets.some(a=>a.kind==='video');
   for(const a of assets){
     if(a.poster&&playable)continue;
     collected.set(url(a),a)
   }
   for(const a of fallback)collected.set(url(a),summaryStep?a:{...a,taskOutput:true});
   return [...collected.values()]
 }
 function saveText(text,name){
   const link=node('a'),href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=UTF-8'}));
   link.href=href;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(href),30000)
 }
 function codeCard(text,lang=''){
   const card=node('div','mc-command'),bar=node('div'),pre=node('pre'),code=node('code');
   const copy=button('复制内容',async()=>{
     try{await navigator.clipboard.writeText(text);copy.replaceChildren(glyph('completed'))}
     catch{const select=getSelection();select.selectAllChildren(code);copy.title='已选中，请复制'}
     setTimeout(()=>copy.replaceChildren(glyph('copy')),1500)
   },'copy');
   const save=button('下载文本',()=>saveText(text,lang?'命令.txt':'结果.txt'),'save');
   bar.append(node('span','',lang),copy,save);
   if(/^(?:(?:ba)?sh|shell|powershell)$/i.test(lang)){
     for(const part of text.split(/(\b(?:cd|ffmpeg|ffprobe|python3?|echo|ls|cp|cat|grep)\b|&&|\|\||(?:~?\/)[^\s;]+)/g))
       code.append(part.startsWith('/')||part.startsWith('~/')?node('span','path',part):
         /^(cd|ffmpeg|ffprobe|python3?|echo|ls|cp|cat|grep)$/.test(part)?node('span','cmd',part):part)
   }else code.textContent=text;
   pre.tabIndex=0;pre.append(code);card.append(bar,pre);return card
 }
 function taskCopy(text){
   const box=node('div','mc-report');
   let list=null,lines=[],mode='';
   function commit(){
     if(!lines.length)return;
     const raw=lines.join('\n');lines=[];
     if(mode==='stamp'||mode==='cmd'){
       box.append(codeCard(raw,mode==='cmd'?'bash':''));list=null
     }else{
       const p=node('p');inline(p,raw);box.append(p);list=null
     }
   }
   // Muse sometimes puts the language in a toolbar just above the PRE.
   const source=text.replace(/\r\n?/g,'\n').split('\n');
   for(let i=0;i<source.length;i++){
     const line=source[i],trim=line.trim(),fence=trim.match(/^\x60{3}([\w.+-]*)$/);
     if(fence){
       commit();const parts=[];let language=fence[1];
       const header=box.lastElementChild;
       if(header?.localName==='p'&&/^(?:bash|sh|shell|python|powershell|json|text|javascript|sql|html)$/i.test(header.textContent)&&
          (!language||language===header.textContent)){
         language=header.textContent;header.remove()
       }
       while(++i<source.length&&!/^\s*\x60{3}\s*$/.test(source[i]))parts.push(source[i]);
       const card=codeCard(parts.join('\n'),language);
       (list?.lastChild||box).append(card);list=null;continue
     }
     if(!trim){commit();continue}
     const bullet=trim.match(/^(?:[-*•·]\s+|(\d+)(?:\.(?!\d)|[)、])\s*)(.+)/);
     if(bullet){
       commit();
       const tag=bullet[1]?'ol':'ul';
       if(!list||list.localName!==tag){list=node(tag);if(bullet[1])list.start=Number(bullet[1]);box.append(list)}
       const li=node('li');if(bullet[1])li.value=Number(bullet[1]);inline(li,bullet[2]);list.append(li);continue
     }
     if(/^#{1,4}\s+/.test(trim)){
       commit();list=null;const h=node('h3');inline(h,trim.replace(/^#+\s+/,''));box.append(h);continue
     }
     const type=/^\[?\d+(?:[:.]\d+){1,3}\s*(?:-->|-|–|~|至)\s*\d+(?:[:.]\d+){1,3}/.test(trim)?'stamp':
       /^(?:cd\s+[~/.]|ffmpeg\s+-|ffprobe\s+-|python3?\s+[~/.])/.test(trim)?'cmd':'p';
     if(type!==mode)commit();
     mode=type;lines.push(line)
   }
   commit();return box
 }
 const playbackTime=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
 function fileFacts(asset){
   const box=node('div','mc-report mc-facts'),properties=node('ul');
   box.append(node('p','','本轮成片 · 本机文件信息'),properties);
   function field(label,value,mono=false){
     const li=node('li','',label+'：');
     li.append(mono?node('code','',value):value);
     properties.append(li)
   }
   const bytes=asset.bytes||asset.file?.size;
   if(asset.name)field('文件名',asset.name,true);
   if(Number.isSafeInteger(bytes)&&bytes>0)field('文件大小',bytes.toLocaleString('en-US')+' 字节');
   return {box,show(video){
     if(video.videoWidth&&video.videoHeight)field('分辨率',video.videoWidth+' × '+video.videoHeight);
     if(Number.isFinite(video.duration))field('时长',Number(video.duration.toFixed(3))+' 秒')
   }}
 }
 function taskGallery(files,facts){
   const wrap=node('div','mc-gallery');
   function tiles(kind){
     const group=files.filter(a=>a.kind===kind);
     if(!group.length)return;
     const single=group.length===1;
     const grid=node('div','mc-tiles '+kind+(single?' single':''));
     const max=kind==='image'?4:3;
     group.slice(0,max).forEach((a,i)=>{
       const tile=button((kind==='video'?'播放视频 ':'查看图片 ')+(i+1),()=>viewResult(group,i));
       tile.className='mc-tile';tile.setAttribute('aria-haspopup','dialog');
       const thumb=node(kind==='video'?'video':'img');
       thumb.alt=a.name;thumb.muted=true;thumb.playsInline=true;thumb.preload='metadata';
       if(kind==='image')thumb.loading='lazy';
       const sized=()=>{
         const w=thumb.videoWidth||thumb.naturalWidth,h=thumb.videoHeight||thumb.naturalHeight;
         if(single&&w&&h){
           tile.style.aspectRatio=w+'/'+h;
           if(kind==='video')grid.style.width='min('+Math.min(308,280*w/h)+'px,100%)'
         }
         if(kind==='video'&&Number.isFinite(thumb.duration)){
           const time=node('time','',playbackTime(thumb.duration));time.ariaLabel='视频时长 '+time.textContent;
           tile.append(time)
         }
       };
       thumb.onload=thumb.onloadedmetadata=sized;
       if(facts&&kind==='video'&&!i)thumb.addEventListener('loadedmetadata',()=>facts.show(thumb),{once:true});
       thumb.onerror=()=>{tile.replaceChildren(node('span','mc-lost','预览不可用'));tile.title='无法读取媒体，点击重试'};
       thumb.src=url(a);tile.replaceChildren(thumb);
       if(kind==='video')tile.append(glyph('playMedia'));
       if(a.taskOutput&&kind==='video')tile.append(node('span','mc-origin-note','本轮成片'));
       if(i===max-1&&group.length>max)tile.append(node('b','','+'+(group.length-max)));
       grid.append(tile)
     });
     wrap.append(grid)
   }
   tiles('image');tiles('video');
   for(const a of files.filter(f=>f.kind==='audio')){
     const sound=media(a);
     sound.onplay=()=>root.querySelectorAll('video,audio').forEach(v=>{if(v!==sound)v.pause()});
     sound.ariaLabel=a.name;wrap.append(sound)
   }
   return wrap
 }
 function viewResult(files,start){
   const d=node('dialog','mc-theater'),tint=node('div','mc-tint'),stage=node('div','mc-screen');
   const close=button('关闭预览',()=>d.close(),'close'),more=button('更多操作',()=>{menu.hidden=!menu.hidden;more.ariaExpanded=String(!menu.hidden)},'dots');
   const menu=node('div','mc-film-menu'),link=node('a','','下载原件');
   let index=start,player=null,timer,slide;
   close.className='mc-exit';more.className='mc-dots';menu.hidden=true;more.ariaExpanded='false';
   menu.append(link);d.append(tint,stage,close,more,menu);
   const back=button('上一张',()=>show(index-1),'chevron'),next=button('下一张',()=>show(index+1),'chevron');
   back.className='mc-back';next.className='mc-next';
   if(files.length>1)d.append(back,next);
   const hideMenu=()=>{menu.hidden=true;more.ariaExpanded='false'};
   function stop(){
     clearTimeout(timer);
     if(player){player.onpause=player.onended=player.onplay=null;player.pause();player.removeAttribute('src');player.load();player=null}
   }
   function show(n){
     stop();hideMenu();
     index=(n+files.length)%files.length;
     const a=files[index],video=a.kind==='video',src=url(a);
     d.ariaLabel=(video?'视频':'图片')+'预览 '+(index+1)+' / '+files.length;
     back.ariaLabel=back.title=video?'上一个视频':'上一张';
     next.ariaLabel=next.title=video?'下一个视频':'下一张';
     link.href=src;link.download=a.name;
     const picture=node(video?'video':'img'),frame=node('div','mc-film'+(video?' video':''));
     stage.replaceChildren(frame);frame.append(picture);tint.replaceChildren();
     picture.alt=a.name;
     const fit=()=>{
       const w=picture.videoWidth||picture.naturalWidth,h=picture.videoHeight||picture.naturalHeight;
       if(!w||!h||!frame.isConnected)return;
       frame.style.setProperty('--ratio',w/h);
       const canvas=node('canvas');canvas.width=48;canvas.height=32;
       try{canvas.getContext('2d').drawImage(picture,0,0,48,32);tint.replaceChildren(canvas)}catch{}
     };
     picture.onerror=()=>{
       if(!frame.isConnected||!picture.hasAttribute('src'))return;
       stage.replaceChildren(node('p','','媒体暂时无法读取。'),button('重试',()=>show(index)))
     };
     picture.onload=picture.onloadeddata=fit;
     if(!video){picture.src=src;return}
     player=picture;picture.playsInline=true;
     const toggle=()=>picture.paused?picture.play().catch(()=>sync()):picture.pause();
     const center=button('播放',toggle,'playMedia'),hud=node('div','mc-hud'),seek=node('input'),time=node('time'),volume=button('静音',()=>{picture.muted=!picture.muted},'volume');
     center.className='mc-toggle';
     seek.type='range';seek.min=0;seek.max=1000;seek.value=0;seek.ariaLabel='播放进度';
     const sync=()=>{
       const t=picture.currentTime,len=Number.isFinite(picture.duration)?picture.duration:0;
       time.textContent=playbackTime(t)+'/'+playbackTime(len);seek.ariaValueText=time.textContent;
       seek.value=len?t/len*1000:0;seek.style.setProperty('--played',seek.value/10+'%')
     };
     const flash=()=>{
       clearTimeout(timer);frame.classList.remove('quiet');
       if(!picture.paused)timer=setTimeout(()=>frame.classList.add('quiet'),2250)
     };
     const state=()=>{
       if(player!==picture)return;
       center.ariaLabel=center.title=picture.paused?'播放':'暂停';
       center.replaceChildren(glyph(picture.paused?'playMedia':'pauseMedia'));flash();sync()
     };
     picture.onplay=picture.onpause=picture.onended=state;
     picture.onvolumechange=()=>{
       volume.ariaLabel=volume.title=picture.muted?'取消静音':'静音';
       volume.replaceChildren(glyph(picture.muted?'silent':'volume'))
     };
     picture.ontimeupdate=picture.onloadedmetadata=sync;
     seek.oninput=()=>{if(Number.isFinite(picture.duration))picture.currentTime=picture.duration*seek.value/1000;sync();flash()};
     picture.onclick=toggle;frame.onpointermove=flash;
     hud.append(seek,time,volume);frame.append(center,hud);
     picture.src=src;sync();picture.play().catch(state)
   }
   d.onkeydown=e=>{
     if(e.key==='Escape'){
       e.preventDefault();e.stopPropagation();
       if(!menu.hidden)hideMenu();else d.close()
     }else if(e.target.localName!=='input'){
       if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
         e.preventDefault();const dir=e.key==='ArrowLeft'?-1:1;
         if(files.length>1)show(index+dir);
         else if(player&&Number.isFinite(player.duration))player.currentTime=Math.max(0,Math.min(player.duration,player.currentTime+dir*5))
       }
       if(e.code==='Space'&&player&&e.target.localName!=='button'){e.preventDefault();stage.querySelector('.mc-toggle')?.click()}
     }
   };
   d.addEventListener('pointerdown',e=>{if(!menu.contains(e.target)&&!more.contains(e.target))hideMenu()});
   stage.ontouchstart=e=>{slide=e.target.closest('.mc-hud')?null:e.touches[0].clientX};
   stage.ontouchend=e=>{if(slide!=null&&files.length>1){const dx=e.changedTouches[0].clientX-slide;if(Math.abs(dx)>60)show(index+(dx>0?-1:1))}};
   stage.onclick=e=>{if(e.target===stage)d.close()};
   d.onclose=()=>{stop();d.remove()};
   root.querySelectorAll('audio,video').forEach(v=>v.pause());
   root.append(d);d.showModal();d.tabIndex=-1;d.focus();show(index)
 }
 function openDetail(item){
   closePreview();
   activeId=item.id;chosenStep=null;drawDetail(item);
   if(!detail.open){
     detail.showModal();
     if(innerWidth>690)detail.querySelector('.mc-steps>[aria-pressed=true]')?.scrollIntoView({block:'nearest'})
   }
   refreshOwners(true)
 }
 let detailVersion='';
 function drawDetail(item){
   const {state,done,failed,paused,prompt,account,events,description,r,t}=item;
   const compact=matchMedia('(max-width:690px)').matches;
   const reply=r?.mediaReply||t?.mv_activity?.reply||(r?.answer&&answerText(r));
   const version=JSON.stringify([mvOwners.revision,item.id,state,prompt,account,events,description,reply,compact,chosenStep,item.schedule,
     publishedFiles(t).map(a=>[a.url,a.bytes]),r?.output?.url,r?.earlierVideos,t?.mv_activity?.assets,r?.nativeAssets,r?.widgets?.map(w=>[w.kind,w.name,w.updated])]);
   if(detail.open&&detailVersion===version)return;
   detailVersion=version;
   const focused=detail.contains(document.activeElement)?document.activeElement:null;
   const head=node('div','mc-detail-head'),main=node('div','mc-split'),steps=node('div','mc-steps'),content=node('div','mc-summary');
   const old=detail.querySelector('.mc-steps'),y=old?.scrollTop||0,summaryY=detail.querySelector('.mc-summary')?.scrollTop||0;
   const heading=node('strong','',prompt);heading.title=prompt;
   head.append(node('small',done?'ok':failed||item.blocked?'bad':'',state),heading,button('关闭任务',()=>detail.close(),'close'));
   detail.classList.toggle('mc-scheduled',!!item.schedule);
   if(item.schedule){
     const body=node('div','mc-schedule-body',String(item.schedule.body||description));
     const note=node('p','mc-schedule-note','工作台仅展示已接收的定时信息。请在对应账号的 Muse 原页管理任务。');
     detail.replaceChildren(head,body,note);
     if(focused)head.querySelector('button').focus({preventScroll:true});
     return
   }
   const section=events.findLastIndex(step=>step.section);
   const running=events.findLastIndex((ev,i)=>i>section&&/^(正在运行|Running)/i.test(ev.label));
   const group=/^(?:子智能体|Subagent)\s*(\d+)$/i;
   const lastStep=events.some(e=>e.terminal)?events.findIndex(e=>e.terminal):events.findLastIndex(ev=>!ev.section&&!group.test(ev.label));
   const nativeEnd=events.findIndex((ev,i)=>i>section&&/^(已完成|Completed|Done)$/i.test(ev.label));
   const current=!done&&!failed&&nativeEnd<0&&running>=0?running:Math.max(0,lastStep);
   // New route entries and subagent groups can shift an existing step's index.
   let groupName='';
   const seen=new Map(),keys=events.map(ev=>{
     if(ev.section||group.test(ev.label))groupName=ev.label;
     const key=JSON.stringify([groupName,ev.account,ev.routeAttempt??ev.label]);
     seen.set(key,(seen.get(key)||0)+1);
     return key+seen.get(key)
   });
   if(!keys.includes(chosenStep))chosenStep=null;
   const index=chosenStep==null?current:keys.indexOf(chosenStep);
   const ev=events[index],owner=ev.account||account;
   const metadata=clock(ev.at||item.time)+(owner?' '+ownerText(owner):'');
   if(compact){
     head.append(node('p','mc-mobile-sub',description.slice(0,120)),node('time','',metadata));
     steps.append(node('h3','','MAIN'))
   }
   events.forEach((ev,i)=>{
     const sub=ev.label.match(group);
     if(sub||ev.section){steps.append(node('h3','',compact&&sub?'SUBAGENT '+sub[1]:ev.label));return}
     const display=ev.label;
     const b=button(display,()=>{
       chosenStep=compact&&chosenStep===keys[i]?null:keys[i];content.scrollTop=0;drawDetail(item)
     });
     b.replaceChildren();
     b.dataset.step=keys[i];
     if(ev.routeAttempt!=null)b.classList.add('mc-owner-step');
     const picked=compact?chosenStep===keys[i]:index===i;
     b.ariaPressed=String(picked);b.title=clock(ev.at)+' · '+ev.label;
     const live=i===current&&!ev.generating&&!item.blocked&&!done&&!failed&&!paused&&nativeEnd<0;
     const icon=ev.label==='已开始'?'start':failed&&ev.terminal||/失败|failed/i.test(ev.label)?'failed':live?'pending':
       /搜索|查阅|search/i.test(ev.label)?'research':/编辑|^(生成|创建).*视频素材|^生成.*视频|写入|edited|^generate.*video/i.test(ev.label)?'note':'completed';
     const marker=node('span','mc-marker '+icon);
     if(icon!=='start')marker.append(glyph(icon));
     if(live)marker.classList.add('mc-spin');
     if(ev.terminal)marker.classList.add('terminal');
     const text=node('div','mc-step-copy');text.append(node('div','mc-step-label',display));
     if(compact){
       const body=String(ev.body||(i===lastStep?description:''));
       if(body){const copy=node('div','mc-step-body');inline(copy,body);text.append(copy)}
       b.setAttribute('aria-expanded',String(picked));b.append(glyph('chevron'))
     }
     b.prepend(marker,text);steps.append(b);
     if(ev.generating){
       const status=node('div','mc-generating');
       status.setAttribute('role','status');
       const icon=glyph('active');
       const dot=document.createElementNS(icon.namespaceURI,'circle');
       dot.setAttribute('cx','18');dot.setAttribute('cy','6');dot.setAttribute('r','3');dot.setAttribute('fill','currentColor');
       icon.append(dot);
       status.append(icon,node('span','',ev.generating));
       steps.append(status)
     }
   });
   const summaryStep=!!ev.terminal;
   const body=String(ev.body||(summaryStep||index===current?description:''));
   // Completed tasks may have an output without a separate summary row.
   // Show that output on first open. Selecting a step still scopes its files.
   const assets=taskResults(item,ev,summaryStep||done&&chosenStep==null&&index===lastStep);
   const title=ev.heading||(summaryStep?'摘要':ev.label);
   content.append(node('h2','',title));
   const staleAction=summaryStep&&done&&reply&&body===description&&/^(正在|等待|Running|Waiting)/i.test(body);
   if(!staleAction&&body&&body!==ev.label&&body!==title)content.append(taskCopy(body));
   else if(!assets.length&&!(reply&&(summaryStep||index===current)))content.append(node('p','mc-hint',done||failed?'Muse 未返回此步骤的详细说明。':'等待 Muse 更新此步骤…'));
   if(summaryStep&&failed&&!reply&&body.startsWith('90 秒内没有取得 Muse 送达结果')&&
      (t?.mv_activity?.status==='正在预热'||events.some(e=>e.label==='正在预热'))){
     content.append(node('p','mc-hint','当时检测到 Muse 正在预热。工作台已创建任务，但未收到 Muse 的接单或拒绝回执。请先核对该账号的原对话，避免重复生成。'))
   }
   // A native document summary already has its own caption. Leave the
   // separate assistant bubble in chat, as on the original task panel.
   if(!(ev.body&&ev.documents?.length)&&(summaryStep||index===current)&&reply&&(staleAction||!body.includes(reply))){
     if(content.childElementCount>1)content.append(node('h3','','Muse 回复'));
     content.append(taskCopy(String(reply)))
   }
   if(assets.length){
     const local=assets.find(a=>a.taskOutput&&a.kind==='video');
     // Never manufacture an upstream step report for legacy records.
     const facts=local&&!ev.body?fileFacts(local):null;
     if(facts)content.append(facts.box);
     content.append(taskGallery(assets,facts))
   }
   const files=Array.isArray(ev.documents)?ev.documents:[];
   const shown=new Set();
   for(const file of files){
     if(!file?.origin?.card||file.origin.account!==owner||r?.deletedDocuments?.some(x=>sameFile(x,file.origin)))continue;
     const widget=r?.widgets?.find(w=>w.kind==='markdown'&&sameFile(w.origin,file.origin));
     shown.add(widget);
     content.append(documentCard(widget||file,r,file,ev.label))
   }
   if(summaryStep&&r?.widgets){
     for(const w of r.widgets){
       if(shown.has(w)||r.deletedDocuments?.some(x=>sameFile(x,w.origin)))continue;
       if(w.kind==='markdown'||w.kind==='document')content.append(w.kind==='markdown'?documentCard(w,r):originalCard(w));
       else if(w.kind==='notice'&&w.text&&!body.includes(w.text))content.append(node('p','mc-hint',w.text))
     }
   }
   content.append(node('small','mc-owner',metadata));
   if(paused)content.append(button(done?'取回结果':'继续查询',()=>{
     if(!r.job){
       detail.close();
       return recoverDeliveries([r],true)
     }
     if(busy){detail.close();return warn('当前任务结束后可继续查询。')}
     const row=document.getElementById('turn-'+r.time+'-0');
     if(!row)return;
     detail.close();locate(row);resume(r,row)
   }));
   if(r)content.append(button('定位到消息',()=>{detail.close();locateTask(r,!done&&!failed)}));
   if(compact&&chosenStep!=null){
     const selected=steps.querySelector('[aria-pressed=true]');
     if(selected)selected.after(content)
   }
   const follow=old&&old.scrollHeight-y-old.clientHeight<20;
   const dialogY=detail.scrollTop;
   const sounds=new Map([...content.querySelectorAll('audio')].map(a=>[a.src,a]));
   const resumeAudio=[];
   for(const sound of detail.querySelectorAll('audio')){
     if(sounds.has(sound.src)){
       if(!sound.paused)resumeAudio.push(sound);
       sounds.get(sound.src).replaceWith(sound)
     }else sound.pause()
   }
   main.append(steps);if(!content.parentNode)main.append(content);
   detail.replaceChildren(head,main);
   for(const sound of resumeAudio)if(sound.paused)sound.play().catch(()=>{});
   detail.scrollTop=dialogY;
   steps.scrollTop=!compact&&chosenStep==null&&(!old||follow)?steps.scrollHeight:y;content.scrollTop=summaryY;
   if(!compact&&chosenStep==null&&(!old||follow)){
     const selected=steps.querySelector('[aria-pressed=true]');
     if(selected&&selected.getBoundingClientRect().top<steps.getBoundingClientRect().top)steps.scrollTop=0
   }
   if(focused)Array.from(detail.querySelectorAll('button')).find(b=>focused.dataset.step?
     b.dataset.step===focused.dataset.step:b.ariaLabel===focused.ariaLabel)?.focus({preventScroll:true})
 }
 detail.onclose=()=>{detail.querySelectorAll('audio,video').forEach(m=>m.pause());activeId='';detailVersion='';detail.replaceChildren()};
 let listVersion='',taskTargets=[];
 const lookup=/查阅|查找资料|核查|核实|详查|调研|搜索|检索|上网|网页|web search|research|browsing/i;
 const scheduleFeed=()=>inboxes.get(mainTurn?.time);
 function scheduleRow(item,open){
   const b=button(item.title,open),icon=node('span','mc-bell'),copy=node('span');
   b.className='mc-booking';icon.append(glyph('bell'));
   copy.append(node('strong','',item.title));
   for(const [i,s] of item.lines.entries())copy.append(node('span',i===0&&item.lines.length>1?'soon':'',s));
   b.replaceChildren(icon,copy);return b
 }
 function scheduleList(w){
   const {heading,rows,more}=w.schedules;
   const block=node('section','mc-bookings'),content=node('div');
   const fold=button(heading,()=>{
     w.folded=!w.folded;fold.ariaExpanded=String(!w.folded);content.hidden=!!w.folded
   });
   fold.className='mc-day';fold.append(glyph('chevron'));
   fold.ariaExpanded=String(!w.folded);content.hidden=!!w.folded;
   for(const item of rows)content.append(scheduleRow(item,()=>openSchedule(w,{title:item.title})));
   if(more){
     const all=button(more,()=>openSchedule(w,{}));all.className='mc-all-bookings';content.append(all)
   }
   block.append(fold,content);return block
 }
 function scheduleCard(card,r){
   const el=node('section','mc-book-card'),head=node('div'),text=node('div'),icon=node('span','mc-calendar');
   icon.append(glyph('clockHands'));text.append(node('strong','',card.title),node('span','',card.lines[0]));
   head.append(icon,text);el.append(head);
   for(const line of card.lines.slice(1))el.append(node('p','',line));
   const view=button(card.label,()=>{
     const w=inboxes.get(r?.time);
     if(!w||w.account!==r?.account||!card.message)return warn('工作台 · 请连接原账号并从任务动态查看预定任务。');
     return openSchedule(w,{title:card.title,message:card.message})
   });
   view.disabled=!!card.disabled;el.append(view);return el
 }
 async function openSchedule(w,target){
   const valid=()=>w&&w.account===(chosen||currentTurn()?.account)&&inboxes.get(w.row.time)===w;
   if(!valid())return warn('工作台 · 请重新连接任务所属账号。');
   schedulePopup?.close();
   const d=schedulePopup=node('dialog','mc-book-dialog'),body=node('div'),error=node('div','mc-book-error');
   const close=button('关闭',()=>d.close(),'close');close.className='mc-book-close';
   d.ariaLabel=target.title||'预定任务';error.setAttribute('role','status');
   let session='',revision=0,timer,pending=false,ended=false;
   const post=params=>api('/studio-chat/schedules',{method:'POST',body:JSON.stringify({
     account:w.account,token:w.token,session,revision,...params
   }),signal:AbortSignal.timeout(41000)});
   function release(){
     if(session&&!ended){ended=true;post({action:'close'}).catch(()=>{})}
   }
   d.onclose=()=>{
     clearTimeout(timer);release();d.remove();if(schedulePopup===d)schedulePopup=null
   };
   body.textContent='正在读取 Muse 预定任务…';
   d.append(close,body,error);root.append(d);d.showModal();
   function action(c,cls='',icon){
     const b=button(c.label||c.title||'切换任务状态',()=>request(c),icon);
     b.className='mc-book-'+(cls||c.kind);b.dataset.control=c.id;b.disabled=c.disabled;
     return b
   }
   function paint(v){
     const focused=d.contains(document.activeElement)?document.activeElement.dataset.control:null;
     const y=d.scrollTop;
     body.replaceChildren();
     if(v.badge)body.append(node('span','mc-book-badge',v.badge));
     if(v.title)body.append(node('h2','',v.title));
     if(v.description)body.append(node('p','mc-book-date',v.description));
     for(const s of v.notes||[])body.append(node('p','mc-book-note',s));
     if(v.toggle){
       const sw=action(v.toggle,'switch');sw.setAttribute('role','switch');sw.ariaChecked=String(v.checked);
       sw.textContent='';body.append(sw)
     }
     for(const row of v.rows||[])body.append(scheduleRow(row,()=>request(row)));
     if(v.permissions){
       const b=action(v.permissions);b.append(glyph('chevron'));body.append(b)
     }
     if(v.history){
       const b=action(v.history);b.ariaExpanded=String(v.expanded);b.append(glyph('chevron'));body.append(b);
       if(v.expanded&&v.runs){
         const runs=node('div','mc-book-runs');
         if(!v.records?.length)runs.textContent=v.runs;
         else for(const item of v.records){
           const line=node('div'),dot=node('i');dot.style.backgroundColor=item.color;
           line.append(dot,node('span','',item.label),node('time','',item.time));runs.append(line)
         }
         body.append(runs)
       }
     }
     if(v.back)body.prepend(action(v.back,'back','chevron'));
     if(v.section)body.append(node('p','mc-book-date',v.section));
     for(const c of v.entries||[]){
       if(!c.id){body.append(node('p','',c.label));continue}
       const b=action(c,'permissions');
       if(c.title)b.prepend(node('span','',c.title));else b.append(glyph('chevron'));
       body.append(b);
       for(const option of c.options||[])body.append(action(option,'option'))
     }
     if(v.body)body.append(node('p','',v.body));
     if(v.actions?.length){
       const foot=node('div','mc-book-actions');
       for(const c of v.actions)foot.append(action(c));
       body.append(foot)
     }
     if(focused)Array.from(body.querySelectorAll('button')).find(b=>b.dataset.control===focused)?.focus({preventScroll:true});
     d.scrollTop=y
   }
   async function request(c=null){
     if(!valid()){d.close();return}
     if(pending||ended||!d.open)return;
     if(c?.kind==='edit'&&(busy||voice||input.value||refs.length||quote)){
       error.textContent='工作台 · 请先处理当前输入或等待当前发送结束。';return
     }
     clearTimeout(timer);pending=true;error.textContent='';
     if(c)body.inert=true;
     try{
       const result=await post(session?{action:c?.id||''}:target);
       session=result.session;
       if(!d.open||!valid()){release();d.close();return}
       const v=result.view;
       if(v.type==='closed'){ended=true;d.close();return}
       if(v.type==='edit'){
         ended=true;d.close();
         if(busy||voice||input.value||refs.length||quote)return warn('工作台 · 输入已变化，已保留你的草稿。');
         if(innerWidth<=850)hideSide();
         scheduleDraft={account:w.account,prefix:v.draft};
         mode.value='auto';tools=false;omit=true;
         input.value=v.draft;input.dispatchEvent(new Event('input',{bubbles:true}));
         input.focus();input.setSelectionRange(input.value.length,input.value.length);
         return
       }
       if(result.revision!==revision){revision=result.revision;paint(v)}
       if(['list','detail'].includes(v.type))timer=setTimeout(()=>request(),1800)
     }catch(e){
       if(!session)body.replaceChildren();
       error.textContent='工作台 · '+e.message;
       if(session)release()
     }finally{pending=false;body.inert=ended}
   }
   await request()
 }
 function redraw(){
   cancelAnimationFrame(redrawFrame);redrawFrame=0;
   if(root.hidden||side.hidden||root.classList.contains('with-space'))return;
   const items=allTasks();
   if(detail.open){
     const selected=items.find(i=>i.id===activeId||'local-'+i.r?.time===activeId);
     if(selected)drawDetail(selected)
   }
   if(tab===2){
     listVersion='';taskTargets=[];scroll.replaceChildren();
     scroll.append(button('管理对话记忆',editMemory));
     const accounts=new Set(items.flatMap(i=>[i.account,...i.events.map(e=>e.account)]).filter(Boolean));
     for(const a of ['',...accounts]){
       const b=button(a?ownerText(a):'全部账号',()=>{scope=a;tab=0;refreshTab()});b.ariaPressed=String(scope===a);scroll.append(b)
     }
     return
   }
   const today=new Date(),groups=new Map(),controls=new Map();
   taskTargets=items.filter(i=>{
     if(scope&&i.account!==scope&&!i.events.some(ev=>ev.account===scope))return false;
     if(tab===1)return i.r?.widgets?.some(w=>w.kind==='choices'&&w.chosen==null)||
       (i.r?.liveQuestion&&!i.r.followups?.some(f=>f.question?.id===i.r.liveQuestion.id));
     if(tab===3)return hasTaskFiles(i);
     return tab!==4||i.t||i.r?.kind!=='chat'||hasTaskFiles(i)||i.r?.nativeSteps?.length
   });
   // Reuse unchanged controls on poll, but always resolve clicks against the
   // newest task. Detail steps and result URLs may change without a new title.
   const fields=taskTargets.map(item=>{
     const desc=item.description;
     const research=lookup.test(item.prompt)||lookup.test(desc)||item.r?.nativeSteps?.some(s=>lookup.test(s.label))||
       item.t?.mv_activity?.steps?.some?.(s=>lookup.test(s));
     // A completed Muse step and an open reply can coexist. Keep the native
     // state in the details and show the live stream in the activity rail.
     const receiving=item.r===activeTurn&&activeTurn?.kind==='chat';
     const icon=item.failed||item.blocked?'failed':item.schedule?'scheduled':receiving?'active':item.paused?'note':!item.done?'active':research?'research':'completed';
     const stop=!!((controller||liveKey)&&item.r&&item.r===activeTurn&&(receiving||!item.done&&!item.failed));
     return [desc,icon,stop,stop&&ending,item.id,item.time,item.prompt,item.state,item.account]
   });
   const watch=tab===0?scheduleFeed():null;
   const bookings=watch?.account===(chosen||currentTurn()?.account)&&(!scope||watch?.account===scope)&&watch?.schedules?.heading;
   const version=JSON.stringify([mvOwners.revision,dayKey(today),tab,scope,fields,bookings&&watch.schedules,bookings&&watch.token]);
   if(version===listVersion)return;
   const y=scroll.scrollTop;
   const focus=scroll.contains(document.activeElement)?document.activeElement.dataset:null;
   const top=scroll.getBoundingClientRect().top;
   const anchor=y>0?Array.from(scroll.querySelectorAll('.mc-day,.mc-task')).find(b=>b.offsetHeight&&b.getBoundingClientRect().bottom>top):null;
   const anchorY=anchor?.getBoundingClientRect().top;
   scroll.replaceChildren();
   if(scope)scroll.append(button(ownerText(scope)+'   ×',()=>{scope='';redraw()}));
   if(bookings)scroll.append(scheduleList(watch));
   for(const [index,item] of taskTargets.entries()){
     const [desc,icon,canStop]=fields[index];
     const date=new Date(item.time),day=dayKey(date);
     if(!groups.has(day)){
       const tasks=dayGroup(date,today);
       groups.set(day,tasks);controls.set(day,tasks.previousElementSibling)
     }
     const tasks=groups.get(day);
     const {r}=item;
     const b=button(item.prompt,()=>{
       const current=taskTargets[index];
       if(tab===0||tab===4||!current.r)return openDetail(current);
       if(current.r?.liveQuestion){
         const live=list.querySelector('.mc-live-reply .mc-choices');
         if(live)return locate(live)
       }
       locateTask(current.r)
     });
     b.replaceChildren();b.className='mc-task';b.dataset.state=item.state;
     b.dataset.task='task-'+item.id;controls.set(b.dataset.task,b);
     const title=node('span');
     const stamp=node('time','',clock(item.time));stamp.dateTime=date.toISOString();
     title.append(node('strong','',item.prompt),node('span','',desc),stamp);
     const tile=node('i','mc-task-icon '+icon);tile.append(glyph(icon));b.append(tile,title);
     b.title=[item.prompt,desc,item.state+(item.account?' · '+ownerText(item.account):'')].join('\n');
     b.setAttribute('aria-description',[icon==='active'&&item.done?'仍在接收 Muse 回复':item.state,desc,stamp.textContent].join('，'));
     if(canStop){
       const strip=node('div','mc-current'),stop=button('停止本次回复',()=>{if(r===activeTurn)stopChat()},'stop');
       stop.disabled=ending;
       strip.append(b,stop);tasks.append(strip)
     }else tasks.append(b)
   }
   if(!groups.size&&!bookings)scroll.append(node('p','mc-hint',['暂无任务','暂无待选择的回复','','暂无附件','暂无生成任务'][tab]));
   const control=data=>controls.get(data?.day||data?.task);
   const replacement=control(anchor?.dataset);
   scroll.scrollTop=replacement?scroll.scrollTop+replacement.getBoundingClientRect().top-anchorY:y;
   listVersion=version;
   control(focus)?.focus({preventScroll:true})
 }
 function refreshTab(){
   Array.from(rail.children).forEach((b,i)=>b.ariaPressed=String(i===tab));scroll.scrollTop=0;redraw()
 }
 async function pollSide(){
   if(side.hidden||root.hidden||root.classList.contains('with-space')||sideRequest)return;
   const pending=sideRequest=new AbortController();
   refreshOwners();
   try{
     const signal=AbortSignal.any([pending.signal,AbortSignal.timeout(9000)]);
     const data=await api('/admin/tasks?limit=200',{cache:'no-store',signal});
     if(sideRequest!==pending)return;
     if(!Array.isArray(data.tasks))throw Error('任务列表格式有误');
     remote=data.tasks.filter(t=>t?.id);connected=true
   }catch{
     if(sideRequest!==pending)return;
     connected=false
   }
   sideRequest=null;
   if(!busy)idle();
   redraw();
   if(!side.hidden&&!root.hidden&&!root.classList.contains('with-space'))sideTimer=setTimeout(pollSide,remote.some(t=>mvActive(t.status))?3000:15000)
 }
 function openTasks(animate=true){
   if(mdSession&&!mdSession.close())return;
   if(!side.hidden&&!root.classList.contains('with-space')){
     if(closing){resetSide();localStorage.setItem('mv.side','open');pollSide()}
     return
   }
   const y=scroll.scrollTop;
   const transition=animate&&motion.matches&&!root.hidden;
   const x=transition?head.getBoundingClientRect().left:0;
   showSide(false);localStorage.setItem('mv.side','open');side.replaceChildren(closeSide,badge,rail,scroll);
   refreshTab();scroll.scrollTop=y;pollSide();
   if(!transition)return;
   // The chat column shrinks on desktop. Pin the departing button to its
   // original position until it disappears, before revealing the side portrait.
   head.hidden=false;
   const dx=x-head.getBoundingClientRect().left;
   const exit=head.animate([
     {opacity:1,translate:dx+'px 0',scale:1},
     {opacity:0,translate:dx+'px -8px',scale:.76}
   ],{duration:115,easing:'ease-in',fill:'forwards'});
   exit.onfinish=()=>{if(head.inert){head.hidden=true;exit.cancel()}};
   side.animate([{opacity:0,translate:'32px'},{opacity:1,translate:'0'}],
     {duration:220,easing:'cubic-bezier(.2,.75,.25,1)'});
   badge.animate([{visibility:'hidden',opacity:0,translate:'0 8px',offset:0},
                  {visibility:'visible',opacity:1,translate:'0 0'}],
     {delay:125,duration:225,easing:'ease-out',fill:'backwards'})
 }
 for(const [i,name] of ['任务动态','待选择','账号与记忆','附件收件箱','生成任务'].entries()){
   const b=button(name,()=>{tab=i;refreshTab()},['list','shield','print','envelope','screen'][i]);rail.append(b)
 }
 const phone=matchMedia('(max-width:690px)');
 phone.addEventListener('change',()=>{
   if(!phone.matches&&tab===4){tab=0;refreshTab()}
   if(detail.open)redraw()
 });


 function stamp(ms,legacy=false){
   const t=new Date(ms),year=t.getFullYear()===new Date().getFullYear()?'':t.getFullYear()+'年';
   const label=year+(t.getMonth()+1)+'月'+t.getDate()+'日 '+t.getHours()+':'+String(t.getMinutes()).padStart(2,'0');
   const el=node('time','mc-stamp',(legacy?'提问于 ':'')+label);
   el.dateTime=t.toISOString();el.title=t.toLocaleString();return el
 }
 function readWidgets(items){
   const out=[];
   for(const w of items){
     try{
       if(w.kind==='audio'&&typeof w.data==='string'&&w.data.length<28*1024*1024&&/^audio\/(mpeg|wav|mp4|ogg|webm)$/.test(w.mime)){
         const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(w.data):Uint8Array.from(atob(w.data),s=>s.charCodeAt(0));
         const file=new File([bytes],w.name,{type:w.mime});
         out.push({kind:'audio',file,name:file.name,type:file.type})
       }else if(w.kind==='space'&&typeof w.name==='string'){
         out.push(w)
       }else if(w.kind==='choices'){
         // Preserve option indices. Identical labels can have different states.
         const options=w.options;
         if(!Array.isArray(options)||!options.length||!options.every(s=>typeof s==='string'&&s.trim()))continue;
         const group={kind:'choices',options};
         if(Array.isArray(w.disabled))group.disabled=options.map((_,i)=>!!w.disabled[i]);
         if(Number.isInteger(w.chosen)&&options[w.chosen])group.chosen=w.chosen;
         if(!out.some(v=>v.kind==='choices'&&JSON.stringify(v)===JSON.stringify(group)))out.push(group)
       }else if(w.kind==='document'){
         const name=String(w.name).replace(/[\\/:*?"<>|\x00-\x1f]/g,'_'),ext=fileExt(name);
         if(!Object.hasOwn(documentTypes,ext)||typeof w.data!=='string'||!w.data||w.data.length>28*1024*1024)throw Error();
         const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(w.data):Uint8Array.from(atob(w.data),s=>s.charCodeAt(0));
         if(!bytes.length||bytes.length>20*1024*1024)throw Error();
         const file=new File([bytes],name,{type:documentTypes[ext]});
         out.push({kind:'document',file,name,type:file.type})
       }else if(w.kind==='markdown'&&(typeof w.text==='string'||w.origin?.card)){
         const name=String(w.name).replace(/[\\/:*?"<>|\x00-\x1f]/g,'_');
         out.push({kind:'markdown',name:/\.m(?:arkdown|d)$/i.test(name)?name:'Muse.md',text:w.text,preview:w.preview,origin:w.origin})
       }else if(w.kind==='notice'||w.kind==='format'&&Array.isArray(w.bold))out.push(w)
     }catch{out.push({kind:'notice',text:'此附件无法读取，请在 Muse 查看原件。'})}
   }
   return out
 }
 function answerText(r){
   // Muse may include the card caption in the last text snapshot, too.
   // Strip only a matching standalone two-line footer. Keep the raw answer.
   const answer=r.answer||(r.output&&r.mediaReply)||'';
   if(r.layout||!r.widgets?.some(w=>w.kind==='space'))return answer;
   const tail=answer.slice(-500);
   const footer=tail.match(/(?:^|\n)[ \t]*([^\n]+?)\n\s*(?:空间|Space)\s*$/i);
   if(footer&&r.widgets.some(w=>w.kind==='space'&&w.name===footer[1].trim()))
     return answer.slice(0,answer.length-tail.length+footer.index).trimEnd();
   return answer
 }
 function attachmentErrorText(r){
   if(!r?.error||!r.notSent||r.attachmentSource!=='local')return r?.error;
   const reason=r.error===legacyAttachmentError?'旧版工作台未识别到附件，可重新编辑后发送。':r.error;
   return '工作台 · 消息未发送。'+reason
 }
 function summary(r,full=false){
   return [answerText(r)||r.output?.name||attachmentErrorText(r),...(r.widgets||[]).map(w=>
     w.kind==='choices'?'可选回复：'+w.options.join(' / '):w.kind==='markdown'?w.name+'\n'+(full?w.text||'':w.text?.slice(0,1800)||w.preview||''):w.name||w.text
   )].filter(Boolean).join('\n')
 }
 function inline(el,text,bold=[]){
   for(const part of text.split(/(\*\*[^*\n]+\*\*|\x60[^\x60\n]+\x60)/g)){
     if(part.startsWith('**')&&part.endsWith('**')&&part.length>4)el.append(node('strong','',part.slice(2,-2)));
     else if(part.startsWith('\x60')&&part.endsWith('\x60')&&part.length>2)el.append(node('code','',part.slice(1,-1)));
     else{
       let rest=part;
       for(const phrase of bold){
         if(typeof phrase!=='string'||!phrase)continue;
         const i=rest.indexOf(phrase);
         if(i<0)continue;
         el.append(rest.slice(0,i),node('strong','',phrase));rest=rest.slice(i+phrase.length)
       }
       el.append(rest)
     }
   }
 }
 function rich(text,bold=[]){
   const bubble=node('div','mc-text mc-rich');
   for(const part of text.split(/(\x60{3}[\s\S]*?\x60{3})/g)){
     if(part.startsWith('\x60\x60\x60')){bubble.append(node('pre','',part.slice(3,-3)));continue}
     for(const block of part.split(/\n{2,}/)){
       if(!block.trim())continue;
       const p=node('p');inline(p,block,bold);bubble.append(p)
     }
   }
   return bubble
 }
 // Display native text literally. Only validated ranges can create markup.
 // Do not parse Markdown a second time or find a word by its first occurrence.
 function nativeLink(href,cls){
   if(typeof href!=='string'||href.length>4096)return;
   try{
     const u=new URL(href);
     if(!['http:','https:'].includes(u.protocol)||u.username||u.password)return;
     const el=node('a',cls);
     el.href=u.href;el.target='_blank';el.rel='noopener noreferrer';
     return el
   }catch{return}
 }
 function nativeBubble(text,layout,index,r){
   const card=layout.cards?.[index],parts=card?.kind==='site'?text.split('\n\n'):[];
   if(card?.kind==='schedule'&&Array.isArray(card.lines))return scheduleCard(card,r);
   const link=parts.length?nativeLink(card.href,'mc-text mc-native mc-site-card'):null;
   let el;
   if(link){
     el=link;link.title=link.href;
     if(parts.length===3||parts.length===2){
       const icon=node('p','mc-site-icon',parts.length===3?parts[0]:'');
       icon.setAttribute('aria-hidden','true');
       if(parts.length===2)icon.append(glyph('research'));
       const copy=node('span','mc-site-copy');
       copy.append(node('p','',parts.at(-2)),'\n\n',node('p','',parts.at(-1)));
       link.append(icon,parts.length===3?'\n\n':'',copy)
     }else link.textContent=text
   }else{
     el=nativeText(text,layout.styles[index]);
     if(card?.kind==='action'&&Array.isArray(card.labels)){
       const path=typeof card.path==='string'&&/^\/thread\/[\w-]+$/.test(card.path)?card.path:'/';
       for(const label of card.labels){
         if(typeof label!=='string'||!label)continue;
         const action=nativeLink('https://muse.ai'+path,'mc-site-action');
         action.textContent=label;action.title='前往 Muse 原页操作';
         action.ariaLabel=label+'（前往 Muse 原页操作）';el.append(action)
       }
     }
   }
   const corners=layout.corners?.[index];
   if(Array.isArray(corners)){
     el.style.borderTopLeftRadius=corners[0]?'6px':'22px';
     el.style.borderBottomLeftRadius=corners[1]?'6px':'22px'
   }
   return el
 }
 function nativeText(text,marks){
   const bubble=node('div','mc-text mc-rich mc-native');
   const spans=[];
   for(const mark of Array.isArray(marks)?marks:[]){
     if(!Array.isArray(mark))continue;
     const [start,end,kind,arg]=mark;
     if(!Number.isInteger(start)||!Number.isInteger(end)||start<0||start>=end||end>text.length)continue;
     let el;
     if(kind==='weight'&&[500,600,700,800,900].includes(arg)){
       el=node('strong');el.style.fontWeight=String(arg)
     }else if(kind==='item'&&typeof arg==='string'&&/^(?:•|-?\d{1,10}\.)$/.test(arg)){
       el=node('span','mc-native-item');el.dataset.marker=arg
     }else if(kind==='heading'&&Number.isInteger(arg)&&arg>=1&&arg<=6){
       el=node('span','mc-native-heading');el.setAttribute('role','heading');el.setAttribute('aria-level',String(arg))
     }else if(kind==='pre'||kind==='quote'){
       el=node('span','mc-native-'+kind)
     }else if(['code','em','del','underline'].includes(kind)){
       el=node(kind==='underline'?'u':kind)
     }else if(kind==='link'&&typeof arg==='string'){
       el=nativeLink(arg,'mc-native-link');
       if(el)el.title=el.href
     }
     if(el)spans.push({start,end,el})
   }
   spans.sort((a,b)=>a.start-b.start||b.end-a.end);
   // Keep innerText (including paragraph separators) intact for selection
   // and copying. Only the empty line between paragraphs uses the 8px gap.
   const flow=text.includes('\n\n')?node('span','mc-native-flow'):bubble;
   let run=flow;
   if(flow!==bubble){
     bubble.append(flow);
     run=node('span','mc-native-run');flow.append(run)
   }
   const stack=[{el:run,end:text.length}];
   let pos=0;
   function fill(to){
     if(to>pos){
       const chunk=text.slice(pos,to);
       if(stack.length===1&&flow!==bubble&&chunk.includes('\n\n')){
         const parts=chunk.split('\n\n');
         stack[0].el.append(parts[0]);
         for(const part of parts.slice(1)){
           stack[0].el.append('\n');
           stack[0].el=node('span','mc-native-run',part);
           flow.append('\n',stack[0].el)
         }
       }else stack.at(-1).el.append(chunk)
     }
     pos=to
   }
   for(const span of spans){
     while(stack.length>1&&stack.at(-1).end<=span.start)fill(stack.at(-1).end),stack.pop();
     if(span.start<pos||span.end>stack.at(-1).end||stack.length>32)continue;
     fill(span.start);
     stack.at(-1).el.append(span.el);
     stack.push(span)
   }
   while(stack.length){
     fill(stack.at(-1).end);stack.pop()
   }
   return bubble
 }
 function nativeOrder(body,{order,inline,layout},groups,lazy){
   const used=new Set(),counts=new Map(),times=new Map(layout?.stamps||[]);
   for(const [pos,entry] of order.entries()){
     if(!Array.isArray(entry))continue;
     const [kind,index]=entry,items=groups.get(kind);
     if(kind==='follow'&&inline.has(index)){
       const el=followupNode(inline.get(index));
       el.classList.add('mine');
       body.append(el);inline.delete(index);continue
     }
     if(!items)continue;
     const n=index??(counts.get(kind)||0);
     counts.set(kind,n+1);
     if(!Number.isInteger(n)||!items[n])continue;
     const block=items[n];
     if(!used.has(block)){
       if(times.has(pos))body.append(node('time','mc-stamp mc-arrival',times.get(pos)));
       body.append(...block.nodes);used.add(block)
     }else if(block.asset&&['video','image'].includes(kind)){
       // A second real card may reference the same file. Reuse the download.
       body.append(media(block.asset,false,lazy))
     }
   }
 }
 function gridView(rows,markdown=false){
   const view=node('div','mc-sheet'),table=node('table');
   for(const [i,row] of rows.entries()){
     const tr=node('tr');
     for(const value of row){
       const cell=node(i?'td':'th');
       if(markdown)mdInline(cell,value);else cell.textContent=value;
       tr.append(cell)
     }
     table.append(tr)
   }
   view.append(table);return view
 }
 // Bounded preview only. Quoted delimiters, escaped quotes and embedded
 // newlines stay inside the cell. Never evaluate formulas or markup.
 function delimited(text,sep,limit){
   const rows=[];let row=[],field='',quoted=false;
   for(let i=0;i<=text.length;i++){
     const c=text[i];
     if(i===text.length||!quoted&&(c===sep||c==='\n'||c==='\r')){
       if(row.length>=40)return null;
       row.push(field);field='';
       if(c===sep)continue;
       if(row.length>1||row[0])rows.push(row);
       if(rows.length>=limit)break;
       row=[];
       if(c==='\r'&&text[i+1]==='\n')i++
     }else if(c==='"'&&(quoted||!field)){
       if(quoted&&text[i+1]==='"'){field+='"';i++}
       else quoted=!quoted
     }else field+=c
   }
   return rows.length?rows:null
 }
 function mdInline(el,text){
   const chunks=text.split(/(\x60[^\x60\n]+\x60|\*\*[^*\n]+\*\*|\*[^*\n]+\*|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\))/g);
   for(const part of chunks){
     const link=part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
     if(link){
       const a=nativeLink(link[2],'');
       if(a){a.textContent=link[1];el.append(a);continue}
     }
     if(/^\*[^*]+\*$/.test(part))el.append(node('em','',part.slice(1,-1)));
     else inline(el,part)
   }
 }
 function mdView(text){
   const page=node('article','mc-paper');
   let code,ul;
   const lines=text.replace(/\r\n?/g,'\n').split('\n');
   const offsets=[0];
   for(const match of text.matchAll(/\r\n?|\n/g))offsets.push(match.index+match[0].length);
   const markSource=(el,i)=>{
     const end=offsets[i]+lines[i].length;
     if(el.mdSource)el.mdSource[1]=end;else el.mdSource=[offsets[i],end]
   };
   const cells=s=>s.trim().slice(1,-1).split(/(?<!\\)\|/).map(c=>c.trim().replace(/\\\|/g,'|'));
   const tableLine=s=>s&&s.trim().startsWith('|')&&s.trim().endsWith('|')&&s.length>2;
   for(let i=0;i<lines.length;i++){
     const line=lines[i];
     if(!code&&tableLine(line)&&tableLine(lines[i+1])){
       const header=cells(line),rule=cells(lines[i+1]);
       if(header.length<=40&&rule.length===header.length&&rule.every(s=>/^:?-{3,}:?$/.test(s))){
         const rows=[header],start=i;i++;ul=null;
         while(rows.length<301&&tableLine(lines[i+1])){
           const next=cells(lines[i+1]);if(next.length!==header.length)break;
           rows.push(next);i++
         }
         const table=gridView(rows,true);
         table.firstChild.mdRule=lines[start+1];
         markSource(table,start);markSource(table,i);page.append(table);continue
       }
     }
     if(/^\s*(?:\x60{3}|~~~)/.test(line)){
       ul=null;
       if(code){markSource(code,i);code=null}
       else{code=node('pre');code.mdFence=line;markSource(code,i);page.append(code)}
       continue
     }
     if(code){code.append(line+'\n');markSource(code,i);continue}
     const m=line.match(/^(#{1,6}\s+|[-*+]\s+|\d+\.\s+|>\s?)(.*)$/);
     const mark=m?.[1]||'',type=/^\d/.test(mark)?'ol':/^[-*+]/.test(mark)?'ul':'';
     if(type&&ul?.localName!==type){
       ul=node(type);
       if(type==='ol')ul.start=parseInt(mark,10);
       page.append(ul)
     }
     if(!type)ul=null;
     if(!line.trim())continue;
     const el=node(type?'li':mark.startsWith('#')?'h'+mark.trim().length:mark.startsWith('>')?'blockquote':'p');
     mdInline(el,m?m[2]:line);(ul||page).append(el);markSource(ul||el,i)
   }
   return page
 }
 function download(w){
   const link=node('a','','下载');
   link.download=w.name;link.href=url(w);link.ariaLabel='下载 '+w.name;return link
 }
 function originalCard(w){
   const ext=fileExt(w.name),label=ext.toUpperCase();
   const text=['txt','csv','tsv','json','srt','vtt'].includes(ext);
   const preview=(el,limit)=>{
     w.file.slice(0,limit).text().then(s=>{
       const max=el.classList.contains('mc-sample')?7:301;
       const rows=['csv','tsv'].includes(ext)&&delimited(s,ext==='csv'?',':'\t',max);
       if(rows)el.replaceChildren(gridView(rows));else el.textContent=s;
       if(w.file.size>limit||rows?.length===max)el.append(node('small','mc-hint','仅显示部分内容，请下载原件查看全文。'))
     })
       .catch(()=>{el.textContent='预览不可用，请下载原件。'})
   };
   const card=button('查看 '+w.name,()=>{
     const d=node('dialog','mc-search mc-reader'),head=node('div','mc-search-head');
     head.append(node('strong','',w.name),button('引用',()=>{
       if(quote?.asset?.file===w.file||refs.some(a=>a.file===w.file))return d.close();
       d.close();add([w.file])
     }),download(w),button('关闭文档',()=>d.close(),'close'));
     d.append(head);
     if(ext==='pdf'){
       // Keep the workbench's frame policy intact. A local PDF opens only
       // on a user gesture in the browser's own PDF reader.
       const pdf=node('a','mc-pdf','在浏览器中查看 PDF');
       pdf.href=url(w);pdf.target='_blank';pdf.rel='noopener noreferrer';d.append(pdf)
     }else{
       const paper=node('div','mc-source',text?'正在读取…':label+' 文件 · 请下载原件后打开。');
       if(text)preview(paper,512*1024);
       d.append(paper)
     }
     root.append(d);d.onclose=()=>d.remove();d.showModal()
   });
   card.className='mc-file';
   const caption=node('span','mc-caption'),name=node('span');
   name.append(node('strong','',w.name),node('small','',label+' · '+(w.file.size<1024?w.file.size+' B':Math.ceil(w.file.size/1024)+' KB')));
   caption.append(node('span','mc-page-icon',label),name);
   card.replaceChildren(caption);
   if(text){
     const sample=node('div','mc-paper mc-sample');
     card.prepend(sample);preview(sample,1100)
   }
   return card
 }
 const sameFile=(a,b)=>a?.card&&b?.card&&a.account===b.account&&a.thread===b.thread&&a.card===b.card;
 const mdCards=new WeakMap(),mdReads=new Map(),mdJobs=new Map();
 const mdKey=o=>JSON.stringify([o.account,o.thread,o.card]);
 // A short-lived, verified copy also covers server-only task rows. Never
 // cache a thumbnail, a failed read, or a locally edited draft as source.
 const mdCopies=new Map();
 function mdCopy(origin){
   if(!origin?.card)return;
   const key=mdKey(origin),copy=mdCopies.get(key);
   if(copy&&performance.now()-copy.at<60000)return copy.text;
   mdCopies.delete(key)
 }
 function mdRequest(origin,action,previous='',text=''){
   const {account,thread,card,task,step}=origin,key=mdKey(origin);
   const read=action==='read';
   if(read&&mdReads.has(key))return mdReads.get(key);
   const run=async()=>{
     if(!read)mdCopies.delete(key);
     const data=await api('/studio-chat/markdown',{method:'POST',body:JSON.stringify({
       account,thread,card,task,step,action,previous,text})});
     if(action==='delete'?data?.deleted!==true:typeof data?.text!=='string')throw Error('无法确认 Muse 文件状态。');
     if(action!=='delete'){
       mdCopies.delete(key);
       mdCopies.set(key,{text:data.text,at:performance.now()});
       if(mdCopies.size>12)mdCopies.delete(mdCopies.keys().next().value)
     }
     return data.text
   };
   const pending=(mdJobs.get(account)||Promise.resolve()).then(run,run).finally(()=>{
     if(mdJobs.get(account)===pending)mdJobs.delete(account);
     if(read&&mdReads.get(key)===pending)mdReads.delete(key)
   });
   mdJobs.set(account,pending);
   if(read)mdReads.set(key,pending);
   return pending
 }
 function documentCard(w,r,taskFile,step){
   const origin=taskFile?.origin?.task?{...taskFile.origin,step}:w.origin;
   const preview=w.preview||taskFile?.preview;
   const wrap=node('div','mc-md-card'),caption=node('span','mc-caption'),label=node('span');
   const card=button('查看 '+w.name,()=>openMarkdown(w,r,card,origin,preview));
   card.className='mc-file';
   label.append(node('strong','',w.name),node('small','','MD'));
   caption.append(node('span','mc-page-icon','MD'),label);
   const sample=mdView((mdCopy(origin)??w.text??preview??w.name).slice(0,1800));
   sample.inert=true;
   card.replaceChildren(sample,caption);
   const more=button('更多选项',()=>openMarkdown(w,r,card,origin,preview,true),'dots');
   more.className='mc-md-options';
   wrap.append(card,more);mdCards.set(wrap,w);
   // Warm just the selected document, not the task list or other accounts.
   if(taskFile&&origin?.task&&w.text==null){
     let timer;
     const warm=()=>{
       clearTimeout(timer);
       timer=setTimeout(()=>{
         if(!card.isConnected||!detail.open||mdJobs.has(origin.account)||mdCopy(origin)!=null||w.text!=null)return;
         mdRequest(origin,'read').catch(()=>{})
       },180)
     };
     card.onpointerenter=card.onfocus=warm;
     card.onpointerleave=card.onblur=()=>clearTimeout(timer)
   }
   return wrap
 }
 // Convert only the supported editable DOM. Preserve unedited source blocks,
 // including table spacing, literal HTML and fenced code language identifiers.
 function mdText(el){
   if(el.nodeType===3)return el.data.replace(/\u00a0/g,' ');
   const tag=el.localName;
   const children=()=>Array.from(el.childNodes,mdText).join('');
   if(tag==='br')return el.parentNode?.childNodes.length===1?'':'\n';
   if(tag==='pre'){
     const start=el.mdFence||'\x60\x60\x60';
     return start+'\n'+el.textContent.replace(/\n$/,'')+'\n'+start.trim().slice(0,3)
   }
   if(tag==='code')return '\x60'+el.textContent+'\x60';
   if(tag==='b'||tag==='strong')return '**'+children()+'**';
   if(tag==='i'||tag==='em')return '*'+children()+'*';
   if(tag==='a')return '['+children()+']('+el.getAttribute('href')+')';
   if(/^h[1-6]$/.test(tag))return '#'.repeat(+tag[1])+' '+children();
   if(tag==='blockquote')return '> '+children();
   if(tag==='ol'||tag==='ul')return Array.from(el.children,(li,i)=>
      (tag==='ul'?'- ':(el.start+i)+'. ')+mdText(li)).join('\n');
   if(tag==='table'){
     const lines=Array.from(el.rows,row=>'| '+Array.from(row.cells,c=>mdText(c).replace(/\|/g,'\\|').replace(/\n/g,' ')).join(' | ')+' |');
     if(lines.length)lines.splice(1,0,el.mdRule||'|'+'---|'.repeat(el.rows[0].cells.length));
     return lines.join('\n')
   }
   return children()
 }
 function editablePaper(text){
   const paper=mdView(text);
   paper.contentEditable='true';paper.spellcheck=false;
   paper.setAttribute('role','textbox');paper.ariaLabel='编辑 Markdown';paper.ariaMultiLine='true';
   // Keep markup, script attributes and embeds from the clipboard out of the editor.
   paper.onpaste=e=>{e.preventDefault();document.execCommand('insertText',false,e.clipboardData.getData('text/plain'))};
   paper.ondrop=e=>e.preventDefault();
   paper.onclick=e=>{if(e.target.closest('a'))e.preventDefault()};
   const original=new Map(Array.from(paper.children,el=>[el,mdText(el)]));
   paper.markdown=()=>{
     const items=Array.from(paper.childNodes),lines=items.map(mdText);
     if(!items.length)return '';
     if(items.length===original.size&&items.every((el,i)=>original.has(el)&&el.mdSource)){
       let s='',pos=0;
       for(const [i,el] of items.entries()){
         const [start,end]=el.mdSource;
         if(start<pos)return lines.join('\n\n');
         s+=text.slice(pos,start)+(original.get(el)===lines[i]?text.slice(start,end):lines[i]);
         pos=end
       }
       return s+text.slice(pos)
     }
     return items.map((el,i)=>el.mdSource&&original.get(el)===lines[i]?text.slice(...el.mdSource):lines[i]).join('\n\n')
   };
   return paper
 }
 const pdfTree=el=>el.nodeType===3?el.data:[el.localName==='a'?'span':el.localName,...Array.from(el.childNodes,pdfTree)];
 function mdDownload(blob,name){
   const a=node('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();
   setTimeout(()=>URL.revokeObjectURL(a.href),30000)
 }
 let mdSession;
 function openMarkdown(w,r,trigger,origin,preview,showMenu=false){
   if(mdSession&&!mdSession.close())return;
   const previous=detail.open?{id:activeId,step:chosenStep}:null;
   if(previous)detail.close();
   const restore=!side.hidden&&!root.classList.contains('with-space');
   showSide(true);root.classList.add('with-md');
   const reader=node('section','mc-reader mc-md'),bar=node('div','mc-md-bar'),tools=node('div','mc-md-tools');
   const title=node('strong','',w.name),message=node('div','mc-md-status');
   title.title=w.name;message.setAttribute('role','status');
   const body=node('div','mc-md-scroll'),source=node('textarea','mc-md-source');
   source.ariaLabel='Markdown 源代码';source.spellcheck=false;source.hidden=true;
   const remote=!!(origin?.card&&origin.thread&&origin.account);
   const cached=mdCopy(origin)??w.text;
   const openAfterLoad=showMenu&&cached==null;
   let loaded=cached!=null,initial=cached??'',dirty=false,busy=false,loading=false;
   let paper=loaded?editablePaper(initial):mdView(preview||'');
   const value=()=>!loaded?'':source.hidden?paper.markdown():source.value;
   const retry=button('重新读取',()=>sync('read'));
   retry.className='mc-md-retry';
   const announce=text=>{message.textContent=text;message.hidden=!text};
   const localHint=remote?'':'本机副本 · 更改仅保存在本机';
   const update=()=>{
     dirty=loaded&&value()!==initial;
     saveBtn.hidden=!dirty;saveBtn.disabled=busy||loading;remove.disabled=!loaded||busy||loading;
     if(paper.isContentEditable!==(loaded&&!busy))paper.contentEditable=String(loaded&&!busy);
     source.readOnly=busy||!loaded;
     tools.inert=busy||!loaded;
     more.disabled=busy||!loaded;
     if(!busy)announce(loading&&dirty?'正在核对 Muse 原件，完成后可保存。':localHint)
   };
   const replace=text=>{
     const next=editablePaper(text);
     next.hidden=!source.hidden;paper.replaceWith(next);paper=next;source.value=text
   };
   const unload=e=>{if(dirty||busy){e.preventDefault();e.returnValue=true}};
   function close(force=false){
     if(!force&&(busy||dirty&&!confirm('放弃未保存的修改？')))return false;
     mdSession=null;window.removeEventListener('beforeunload',unload);
     document.removeEventListener('keydown',keys);
     document.removeEventListener('selectionchange',formatState);
     root.classList.remove('with-md');
     reader.remove();if(previous||restore&&innerWidth>850)openTasks(false);else hideSide();
     if(previous){
       const item=allTasks().find(i=>i.id===previous.id);
       if(item){openDetail(item);chosenStep=previous.step;drawDetail(item)}
     }else if(trigger.isConnected)trigger.focus({preventScroll:true});
     return true
   }
   async function sync(action){
     if(busy||loading)return;
     const removeFile=action==='delete';
     if(removeFile&&!confirm('删除'+w.name+'？\n'+(remote?'这将从 Muse 资源库删除原文件，此操作无法撤销。':'这将删除本机副本，此操作无法撤销。')))return;
     loading=action==='read';busy=!loading;update();
     const text=value();announce(loading?(loaded?'':preview?'文件预览 · 正在核对 Muse 原件…':'正在读取 Muse 原件…'):removeFile?'正在删除…':'正在保存…');
     try{
       const next=remote?await mdRequest(origin,action,loading?'':initial,loading?'':text):text;
       if(!reader.isConnected)return;
       const keepDraft=()=>{
         if(!loading||!loaded||!dirty)return false;
         loading=false;update();
         if(initial!==next)announce('Muse 原文件已更改，请先下载草稿再重新打开。');
         return true
       };
       if(keepDraft())return;
       if(loading&&loaded&&initial===next&&w.text===next){loading=false;update();return}
       if(!removeFile&&typeof next!=='string')throw Error('没有取得文档内容。');
       if(r&&!remote&&!r.widgets?.includes(w))throw Error('文件已更改，请重新打开。');
       if(r&&rows.includes(r)){
         const match=x=>x===w||sameFile(x.origin,origin);
         if(!remote&&!db)throw Error('本机存储不可用，请下载草稿。');
         const widgets=r.widgets,deleted=r.deletedDocuments;
         const docs=new Set([w,...(widgets||[]).filter(match)]);
         for(const ev of r.nativeSteps||[])for(const doc of ev.documents||[]){
           if(sameFile(doc.origin,origin))docs.add(doc)
         }
         const old=Array.from(docs,d=>[d,d.text,d.updated]);
         if(removeFile){
           r.widgets=widgets?.filter(x=>!match(x));
           if(remote)r.deletedDocuments=[...(deleted||[]),origin]
         }else for(const doc of docs){doc.text=next;doc.updated=Date.now()}
         if(db){
           try{await transaction(s=>s.put(r))}
           catch{
             if(!remote){
               r.widgets=widgets;
               for(const [doc,text,updated] of old){doc.text=text;doc.updated=updated}
               throw Error('本机存储失败，请下载草稿。')
             }
             warn('Muse 已确认操作，本机缓存未更新。')
           }
         }
       }
       if(!reader.isConnected)return;
       for(const el of root.querySelectorAll('.mc-md-card')){
         const doc=mdCards.get(el);
         if(!doc||!(doc===w||sameFile(doc.origin,origin)))continue;
         if(removeFile)el.remove();
         else{
           doc.text=next;
           const preview=mdView(next.slice(0,1800));preview.inert=true;
           el.querySelector('.mc-paper').replaceWith(preview)
         }
       }
       if(removeFile){close(true);return}
       if(keepDraft())return;
       if(!loaded||initial!==next)replace(next);
       loaded=true;initial=next;loading=busy=false;update();
       if(action==='save')announce(remote?'已保存到 Muse':'已保存在本机');
       else if(openAfterLoad)more.click()
     }catch(e){
       if(!reader.isConnected)return;
       loading=busy=false;update();
       announce((!loaded&&preview?'仅显示预览 · ':'')+(e.message||'操作未完成，请重试。'));
       if(action==='read')message.append(retry);
     }
   }
   const wide=button('最大化',()=>{
     const full=root.classList.toggle('wide-space');
     wide.ariaPressed=String(full);wide.title=wide.ariaLabel=full?'还原':'最大化'
   },'panel');
   const saveBtn=button('保存',()=>sync('save'));saveBtn.className='mc-md-save';
   const closeBtn=button('关闭文档',()=>close(),'close');
   const formats=[];
   function formatState(){
     if(source.hidden&&paper.contains(getSelection()?.anchorNode)){
       const tag=document.queryCommandValue('formatBlock').toLowerCase();
       for(const {control,command,arg} of formats){
         control.ariaPressed=String(arg?tag===arg:document.queryCommandState(command))
       }
     }
   }
   document.addEventListener('selectionchange',formatState);
   for(const [label,command,arg,icon] of [
     ['粗体','bold',null,'bold'],['斜体','italic',null,'italic'],
     ...[1,2,3].map(i=>['标题 '+i,'formatBlock','h'+i]),
     ['点符清单','insertUnorderedList',null,'list'],['编号清单','insertOrderedList',null,'numbers']]){
     const control=button(label,()=>{
       const sel=getSelection();
       if(!paper.contains(sel.anchorNode))paper.focus();
       const tag=arg&&document.queryCommandValue('formatBlock')===arg?'p':arg;
       document.execCommand(command,false,tag);update();formatState()
     },icon);
     formats.push({control,command,arg});
     if(arg)control.textContent=arg.toUpperCase();
     control.onmousedown=e=>e.preventDefault();tools.append(control)
   }
   const more=button('更多操作',null,'dots'),menu=node('div','mc-md-menu');
   function option(label,icon,fn){
     const b=button(label,async()=>{
       if(!loaded||busy)return;
       try{await fn()}catch(e){announce(e.message||'操作未完成，请重试。')}
     },icon);
     b.append(label);menu.append(b);return b
   }
   const toggle=option('查看源代码','source',()=>{
     if(source.hidden){source.value=value();source.hidden=false;paper.hidden=tools.hidden=true;source.focus()}
     else{source.hidden=true;replace(source.value);tools.hidden=false;paper.focus()}
     toggle.title=toggle.ariaLabel=toggle.lastChild.data=source.hidden?'查看源代码':'查看预览';
     update()
   });
   menu.append(node('hr'));
   option('复制','copy',async()=>{await navigator.clipboard.writeText(value());announce('已复制')});
   option('下载','save',()=>mdDownload(new Blob([value()],{type:'text/markdown;charset=utf-8'}),w.name));
   option('下载为 PDF','pdf',async()=>{
     const tree=Array.from(mdView(value()).childNodes,pdfTree);
     announce('正在导出 PDF…');
     const res=await request('/studio-chat/markdown-pdf',{method:'POST',body:JSON.stringify(tree)});
     if(!res.ok||!res.headers.get('Content-Type')?.startsWith('application/pdf'))return announce('PDF 导出失败，请尝试打印。');
     mdDownload(await res.blob(),w.name.replace(/\.m(?:arkdown|d)$/i,'.pdf'));announce(localHint)
   });
   option('打印','printer',()=>{
     const print=mdView(value());print.classList.add('mc-print');document.body.append(print);
     try{window.print()}finally{print.remove()}
   });
   menu.append(node('hr'));
   const remove=option('删除','trash',()=>sync('delete'));
   bar.append(wide,title,tools,more,saveBtn,closeBtn);
   popup(more,menu);
   body.append(paper,source);reader.append(bar,message,body);side.replaceChildren(reader);
   const keys=e=>{
     if(root.hidden||$('operations').hidden||root.querySelector('dialog[open]'))return;
     if(e.key==='Escape'&&!menu.matches(':popover-open')&&!e.defaultPrevented){e.preventDefault();close()}
     if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();if(dirty&&!busy)sync('save')}
   };
   mdSession={close};window.addEventListener('beforeunload',unload);document.addEventListener('keydown',keys);
   body.oninput=update;update();
   if(remote)sync('read');
   if(showMenu&&loaded)more.click();
   else if(loaded)paper.focus({preventScroll:true})
 }
 function popup(anchor,panel){
   panel.classList.add('mc-floating');panel.popover='auto';anchor.ariaHasPopup='true';
   anchor.after(panel);
   anchor.onclick=()=>{
     panel.togglePopover();
     if(!panel.matches(':popover-open'))return;
     const rect=anchor.getBoundingClientRect();
     panel.style.left=Math.max(6,Math.min(innerWidth-panel.offsetWidth-6,rect.right-panel.offsetWidth))+'px';
     panel.style.top=(rect.bottom+panel.offsetHeight+10>innerHeight?Math.max(6,rect.top-panel.offsetHeight-5):rect.bottom+5)+'px'
   };
   panel.onclick=()=>panel.hidePopover()
 }
 function player(w){
   const wrap=node('div','mc-player'),audio=media(w),clock=node('span','','0:00'),track=node('div','mc-track'),bars=node('div','mc-wave'),seek=node('input');
   audio.hidden=true;audio.controls=false;
   const play=button('播放',async()=>{if(audio.paused)await audio.play();else audio.pause()});
   play.className='mc-play';play.textContent='';
   const refresh=()=>{
     play.classList.toggle('playing',!audio.paused);
     play.ariaLabel=play.title=audio.paused?'播放':'暂停'
   };
   audio.addEventListener('play',refresh);audio.onpause=refresh;audio.onended=refresh;
   audio.onerror=()=>{play.disabled=true;clock.textContent='无法播放'};
   const fmt=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');
   seek.type='range';seek.min=0;seek.max=1000;seek.value=0;seek.ariaLabel='语音进度';
   const sync=()=>{
     const t=audio.currentTime,d=audio.duration;
     if(!Number.isFinite(d)||d<=0)return;
     seek.value=Math.round(1000*t/d);
     clock.textContent=fmt(t);clock.title=fmt(t)+' / '+fmt(d);seek.ariaValueText=clock.title;
     bars.style.setProperty('--played',100*t/d+'%')
   };
   audio.ontimeupdate=audio.onloadedmetadata=sync;
   seek.oninput=()=>{if(Number.isFinite(audio.duration)){audio.currentTime=audio.duration*seek.value/1000;sync()}};
   const more=button('音频选项'),menu=node('div'),rate=node('div','mc-rates');
   more.textContent='•••';more.className='mc-audio-more';
   for(const speed of [.75,1,1.25,1.5,2]){
     const b=button(speed+'×',()=>{audio.playbackRate=speed;for(const t of rate.children)t.ariaPressed=String(b===t)});
     b.ariaPressed=String(speed===1);rate.append(b)
   }
   menu.append(rate,download(w));
   track.append(bars,seek);wrap.append(audio,play,track,clock,more);popup(more,menu);
   // Defer decoding until visible. Use the real amplitude envelope, never synthetic bars.
   const observer=new IntersectionObserver(async entries=>{
     if(!entries.some(e=>e.isIntersecting))return;
     observer.disconnect();
     if(w.file.size>8*1024*1024)return;
     try{
       const buffer=await new OfflineAudioContext(1,1,16000).decodeAudioData(await w.file.arrayBuffer());
       const data=buffer.getChannelData(0),peaks=[];
       for(let i=0;i<28;i++){
         let peak=0;
         for(let j=Math.floor(i*data.length/28);j<(i+1)*data.length/28;j+=4)peak=Math.max(peak,Math.abs(data[j]));
         peaks.push(peak)
       }
       const max=Math.max(.001,...peaks);
       const shape=peaks.map((v,i)=>'M'+(i*6+2)+' '+(16-14*v/max)+'v'+Math.max(1,28*v/max)).join(' ');
       const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 168 32" preserveAspectRatio="none"><path stroke="black" stroke-width="3" stroke-linecap="round" d="'+shape+'"/></svg>';
       bars.style.mask='url("data:image/svg+xml,'+encodeURIComponent(svg)+'") center/100% 100% no-repeat';
       bars.classList.add('ready')
     }catch{/* The basic seek bar also works without Web Audio. */}
   });
   observer.observe(wrap);return wrap
 }
 // A choice is a reply to one specific question, never a submit of the
 // current composer. Resolve its source at send time, including after reload.
 function choiceChain(r){
   const chain=[];
   while(r.choiceOf!=null){
     const parent=rows.find(t=>t.time===r.choiceOf&&t.time<r.time);
     if(!parent||parent.time<=(memory().since||0))throw Error('原问题已不在当前上下文，请重新提问。');
     chain.unshift(parent);r=parent
   }
   return chain
 }
 function choiceButtons(w,choose){
   const group=node('div','mc-choices');group.setAttribute('role','group');group.ariaLabel='选择后发送回复';
   const paint=()=>Array.from(group.children).forEach((el,i)=>{
     el.ariaPressed=String(w.chosen===i);el.disabled=w.chosen!=null||!!w.disabled?.[i]
   });
   w.options.forEach((label,i)=>{
     const item=button(label,()=>{if(w.chosen==null&&!w.disabled?.[i]&&group.isConnected)return choose(i,paint)});
     item.title='发送「'+label+'」';group.append(item)
   });
   paint();return group
 }
 async function storeChoice(parent,w,r){
   if(!db)return;
   // Check and save both bubbles in a single transaction before any network
   // request. Another tab may have answered this same question already.
   const native=parent.layout?.controls?.indexOf(w)??-1;
   const index=parent.widgets?.indexOf(w);
   let conflict=false;
   try{
     await transaction(store=>{
       const req=store.get(parent.time);
       req.onsuccess=()=>{
         const prior=native>=0?req.result?.layout?.controls?.[native]:req.result?.widgets?.[index];
         if(!prior||prior.chosen!=null||prior.disabled?.[w.chosen]||prior.target!==w.target||
            req.result.account!==parent.account||req.result.thread?.id!==parent.thread?.id||
            JSON.stringify(prior.options)!==JSON.stringify(w.options)){
           conflict=true;return
         }
         prior.chosen=w.chosen;
         if(native>=0)(req.result.picks||={})[pickKey(parent,w)]=w.chosen;
         store.put(req.result);store.add(r)
       };
       return req
     })
   }catch{throw Error('无法保存选择，尚未发送。请检查本机存储空间后重试。')}
   if(conflict)throw Error('问题状态已更新，请刷新查看。未重复发送。')
 }
 function pickKey(r,w){
   return JSON.stringify([r.account,w.target,w.options])
 }
 function nativeChoices(r,bubble,layout,index){
   if(!Array.isArray(layout?.controls)||bubble.tagName==='A'||layout.cards?.[index]?.kind==='schedule')return;
   for(const w of layout.controls){
     if(w?.target!==index||!Array.isArray(w.options)||!w.options.length||
        !w.options.every(t=>typeof t==='string'&&t.trim()))continue;
     const key=pickKey(r,w);
     const follow=r.followups?.find(f=>f.pick===key&&f.account===r.account&&f.state!=='rejected');
     const chosen=follow?.option??r.picks?.[key];
     if(Number.isInteger(chosen)&&w.chosen==null)w.chosen=chosen;
     const group=choices(w,r,true);
     if(r.error)for(const item of group.children)item.disabled=true;
     bubble.append(group)
   }
 }
 function choices(w,parent,native=false){
   return choiceButtons(w,async(i,paint)=>{
     if(native){
       const key=pickKey(parent,w);
       if(!parent.layout?.controls?.includes(w)||parent.picks?.[key]!=null)
         return warn('问题已更新，请查看最新回复。');
       if(busy&&parent===activeTurn){
         if(!liveKey||ending||!parent.account)return warn('正在同步回复，请稍后选择。');
         if((parent.followups?.length||0)>=40)return warn('本轮已达到补充消息上限。');
         if(parent.followups?.some(f=>f.pick===key&&f.state!=='rejected'))return;
         const f={id:crypto.randomUUID(),text:w.options[i],account:parent.account,state:'pending',pick:key,option:i};
         markPosition(parent,f,parent.partial||'');
         (parent.followups||=[]).push(f);
         w.chosen=i;paint();drawFollowups(parent);save(parent);flush(parent);bottom();
         return
       }
     }
     if(!loaded||busy||voice||joining||updating)return warn('请等待当前操作完成。');
     const prompt=w.options[i],since=memory().since||0;
     const r={choiceOf:parent.time,since,kind:'chat',prompt,instruction:prompt,params:{},
       time:nextTurnTime(),previousTime:rows.at(-1)?.time,attachments:[]};
     choiceChain(r);
     w.chosen=i;paint();busy=true;ending=true;update();
     try{await storeChoice(parent,w,r)}
     catch(e){delete w.chosen;paint();busy=false;ending=false;update();throw e}
     if(native)(parent.picks||={})[pickKey(parent,w)]=i;
     rows.push(r);start(r);
     const pending=node('div','mc-row');list.append(pending);bottom();redraw();
     await run(r,pending)
   })
 }
 function liveChoices(r,w,channel,bubble){
   return choiceButtons(w,(i,paint)=>{
     if(!busy||ending||r!==activeTurn||channel!==liveKey||r.liveQuestion?.id!==w.id)
       return warn('问题已更新，请查看最新回复。');
     if((r.followups?.length||0)>=40)return warn('本轮已达到补充消息上限。');
     if(r.followups?.some(f=>f.question?.id===w.id))return;
     w.chosen=i;paint();
     (r.followups||=[]).push({id:crypto.randomUUID(),text:w.options[i],account:r.account,state:'pending',question:w});
     bubble.remove();drawFollowups(r);save(r);flush(r);bottom()
   })
 }
 function widgets(body,r,layout,group){
   let index=0;
   for(const w of r.widgets||[]){
     const prev=body.lastElementChild;
     if(w.kind==='space')body.append(spaceCard(w,r));
     if(w.kind==='markdown'&&!r.deletedDocuments?.some(x=>sameFile(x,w.origin)))body.append(documentCard(w,r));
     if(w.kind==='document')body.append(originalCard(w));
     if(w.kind==='audio')body.append(player(w));
     if(w.kind==='notice')body.append(node('div','mc-hint',w.text));
     if(body.lastElementChild!==prev)group(['markdown','document'].includes(w.kind)?'file':w.kind,[body.lastElementChild]);
     if(w.kind==='choices'&&!r.error&&!Array.isArray(layout?.controls)){
       const target=layout?.choices?.[index++];
       let bubble=Number.isInteger(target)?body.querySelectorAll(':scope > .mc-native')[target]:
         Array.from(body.querySelectorAll(':scope > .mc-text')).at(-1);
       if(!bubble){bubble=node('div','mc-text');body.prepend(bubble)}
       bubble.append(choices(w,r))
     }
   }
 }

 function replyAssets(r){
   const images=taskAssets(r.nativeAssets).filter(a=>a.kind==='image'&&!a.poster);
   images.push(...taskAssets(r.earlierVideos));
   if(r.output&&!images.some(a=>url(a)===url(r.output)))images.push(r.output);
   return images
 }
 function replaceReply(previous,r){
   const next=render(r);
   // Neither a late bubble nor the final [DONE] should interrupt playback.
   if(previous.isConnected&&previous.moveBefore&&previous.querySelector('video')){
     const players=new Map();
     for(const v of previous.querySelectorAll('video')){
       if(!players.has(v.src))players.set(v.src,[]);
       players.get(v.src).push(v)
     }
     previous.before(next);
     for(const placeholder of next.querySelectorAll('video')){
       const playing=players.get(placeholder.src)?.shift();
       if(!playing)continue;
       placeholder.parentNode.moveBefore(playing,placeholder);
       placeholder.remove()
     }
     previous.remove()
   }else previous.replaceWith(next)
 }
 function render(r,mine=false,lazy=false){
   const preflightFailure=!mine&&r.notSent&&r.error&&!answerText(r);
   const text=mine?r.prompt:preflightFailure?'':answerText(r)||r.error||'';
   const assets=mine?r.attachments:replyAssets(r);
   const row=node('div','mc-row'+(mine?' mine':'')),body=node('div','mc-body'),actions=node('div','mc-actions');
   row.id='turn-'+r.time+'-'+Number(mine);
   const sent=mine?r.time:r.receivedAt||r.time;
   if(!mine&&r.inboxStatus){
     const notice=node('div','mc-hint',r.inboxStatus==='waiting'?'工作台 · 正在等待 Muse 返回内容':'工作台 · 接收已断开，请核对 Muse 原对话。');
     notice.setAttribute('role','status');body.append(notice);row.append(body);return row
   }
   if(!mine&&!r.error&&!r.sideThread)row.append(stamp(sent,!r.receivedAt));
   row.append(body);
   if(mine&&r.quote){
     const jump=button('↩ '+r.quote.slice(0,55),()=>locate(document.getElementById(r.anchor)));
     jump.className='mc-backlink';body.append(jump)
   }
   function assetTools(target,a,player){
     if(['video','image'].includes(a.kind)){
       target.append(button('修改',()=>reply(a,a.kind)),a.kind==='image'?button('生成视频',()=>reply(a,'video')):button('续拍',()=>reply(a,'extend')))
     }
     if(a.kind==='video')target.append(button('取当前帧',()=>frame(
       // Two tiles can show different frames of the same File. Use the
       // clicked player unless a live reply has already replaced its node.
       player?.isConnected?player:[...body.querySelectorAll('video')].find(v=>v.src===player?.src)||player
     )));
     const link=node('a','','下载');link.href=url(a);link.download=a.name;target.append(link)
   }
   const groups=new Map();
   function group(kind,nodes,asset){
     if(!groups.has(kind))groups.set(kind,[]);
     groups.get(kind).push({nodes,asset})
   }
   if(mine&&assets.length>1){
     sentAttachments(body,assets,lazy,(menu,a,player)=>{
       menu.append(button('引用',()=>reply(a)));
       assetTools(menu,a,player)
     })
   }else for(const [i,a] of assets.entries()){
     const player=attachmentView(a,lazy);
     body.append(player);
     if(assets.length>1){
       const tools=node('div','mc-asset-tools');
       tools.setAttribute('role','group');tools.ariaLabel='素材 '+(i+1)+' · '+a.name;
       tools.append(button('引用',()=>reply(a)));
       assetTools(tools,a,player);
       body.append(tools)
     }
     if(!mine)group(a.kind,assets.length>1?[player,body.lastElementChild]:[player],a)
   }
   // Keep Muse's own replies to follow-ups alongside the finished clip,
   // even if the last media poll replaces the live preview or reports failure.
   if(!mine&&r.error&&r.kind!=='chat'&&r.followups?.some(f=>!f.question)&&r.mediaReply&&
      r.mediaReply!==text&&!text.includes(r.mediaReply))body.append(rich(r.mediaReply));
   if(!mine&&Array.isArray(r.officialNotices)){
     for(const info of r.officialNotices){
       if(typeof info?.text!=='string'||(info.text===text&&info.account===r.account))continue;
       const messages=Array.isArray(info.bubbles)?info.bubbles:[info.text];
       for(const [i,message] of messages.entries())if(typeof message==='string')
         body.append(Array.isArray(info.layout?.styles)?nativeBubble(message,info.layout,i):rich(message))
     }
   }
   if(!mine&&r.quotaSwitches)body.append(node('div','mc-hint','额度不足，已换号继续同一任务 · '+r.quotaSwitches+' 次'));
   if(!mine&&r.params?.video_mode==='extend'&&!r.extension&&r.output?.name?.startsWith('joined_'))
     body.append(node('div','mc-hint','完整续拍 · 已补拼原片'));
   if(!mine&&r.extension){
     const {source,added,total,method}=r.extension;
     const fmt=n=>Number(n.toFixed(1))+' 秒';
     body.append(node('div','mc-hint','原片 '+fmt(source)+' ＋ 续拍 '+fmt(added)+' · '+(method==='muse'?'Muse 合片':'本机合片')+' '+fmt(total)))
     const player=body.querySelector('video');
     if(player)actions.append(button('回看接点',async()=>{
       try{
         if(!player.isConnected)throw Error();
         player.currentTime=Math.max(0,source-1.5);
         await player.play()
       }catch{warn('无法回看接点，请检查成片是否仍在媒体库。')}
     }))
   }
   const plan=mine?{parts:[text]}:replyPlan(r,text);
   const {parts,layout}=plan;
   if(text||layout?.controls?.length){
     for(const [index,part] of parts.entries()){
       const el=mine?node('div','mc-text',part):layout?nativeBubble(part,layout,index,r):
         rich(part,(r.widgets||[]).flatMap(w=>w.bold||[]));
       body.append(el);
       if(!mine){nativeChoices(r,el,layout,index);group('text',[el])}
     }
   }
   if(preflightFailure){
     // Composer alerts are literal UI text, never generated Markdown.
     const hint=node('div','mc-hint',attachmentErrorText(r));
     hint.style.whiteSpace='pre-wrap';
     hint.setAttribute('role','status');body.append(hint)
   }
   if(!mine&&r.referenceOnly){
     const link=node('a','mc-hint','下载原附件（未确认为成片）');
     link.href=url(r.referenceOnly);link.download=r.referenceOnly.name;body.append(link)
   }
   if(mine){drawReceipt(r,body);drawFollowups(r,body)}
   if(!mine&&(!r.error||r.missingVideo||r.widgets?.some(w=>w.kind==='document'||w.kind==='markdown')))widgets(body,r,layout,group);
   if(plan.order?.length){
     nativeOrder(body,plan,groups,lazy);
     if(r.followups?.length)drawMoods(r,body,true)
   }
   if(!mine&&pendingVideo(r)&&!interrupted(r)&&!r.error)
     body.append(node('div','mc-hint','工作台 · 正在接收 Muse 已返回的视频文件'));
   if(!mine&&r.imagePending)
     body.append(node('div','mc-hint','工作台 · 尚未取回全部原图，可在 Muse 原会话查看。'));
   if(!mine&&r.libraryPending)body.append(node('div','mc-hint','工作台 · 原图已收到，暂未写入作品库。'));
   if(!mine&&r.localNotice)body.append(node('div','mc-hint','工作台 · '+r.localNotice));
   const asset=assets.length===1?assets[0]:null;
   if(r.output&&!mine&&r.attachments.some(a=>a.kind===r.output.kind)){
     const src=r.attachments.find(a=>a.kind===r.output.kind);
     actions.append(button('对比',()=>compare(src,r.output)))
   }
   function reply(a=asset,k='auto'){
     if(a&&refs.length>=10)return warn('连同引用最多 10 份素材，请先移除一份。');
     if(a&&refs.some(x=>a.file?x.file===a.file:x.url===a.url))return warn('这份素材已在输入框中。');
     omit=false;
     quote={anchor:row.id,name:mine?'自己':'Muse',text:(mine?text:summary(r))||r.prompt,asset:a};
     mode.value=k;tray();input.focus()
   }
   const reedit=()=>{
     if(voice)return warn('请先结束语音输入，再重新编辑。');
     if((quote||refs.length||input.value.trim())&&!confirm('将当前草稿换成这条消息和它的附件？'))return;
     input.value=userText(r);refs=r.attachments.slice();mode.value=turnPreset(r);
     ratio.value=r.params?.aspect_ratio||'';sec.value=String(r.params?.duration||'');
     quote=r.quote?{name:r.anchor?.endsWith('-1')?'自己':'Muse',text:r.quote,anchor:r.anchor}:null;
     omit=true;warn('');tray();input.focus()
   };
   if(!mine&&r.error){
     actions.classList.add('keep');
     if(r.mediaReply)actions.append(button('查看 Muse 回复',()=>inspectTurn(r)));
     if(r.job)actions.append(button('继续查询',()=>resume(r,row)));
     else{
       if(r.kind==='video'&&r.params?.video_mode==='extend'&&r.attachments.some(a=>a.kind==='video')){
         const local=button('本机补拼',()=>chooseSegment(r,row,local));
         local.title='选择后来收到的新增段，接回本条原片。仅在本机处理，不消耗生成额度。';
         actions.append(local)
       }
       actions.append(button('重新编辑',reedit))
     }
   }else{
     const extra=node('div'),other=mine?actions:extra;
     if(text)other.append(button('复制回复',async()=>{await navigator.clipboard.writeText(text);warn('已复制');setTimeout(()=>warn(''),1200)},mine?'copy':null));
     actions.append(button('回复',()=>reply(),'reply'));
     if(!mine){
       const heart=button('收藏回复',()=>{r.liked=!r.liked;heart.textContent=r.liked?'❤️':'♡';actions.classList.toggle('saved',!!r.liked);save(r)});actions.classList.toggle('saved',!!r.liked);
       heart.textContent=r.liked?'❤️':'♡';actions.append(heart);
       if(SpeechSynthesisSupported()&&text)extra.append(button('朗读',()=>{if(speechSynthesis.speaking)speechSynthesis.cancel();else speechSynthesis.speak(new SpeechSynthesisUtterance(text))}));
       const more=button('更多操作');more.textContent='•••';
       if(!r.sideThread)extra.prepend(stamp(sent,!r.receivedAt));
       actions.append(more);popup(more,extra)
     }else actions.append(button('重新编辑',reedit));
     if(assets.length)actions.classList.add('keep');
     if(asset)assetTools(actions,asset,body.querySelector('video'))
   }
   row.append(actions);return row
 }
 function SpeechSynthesisSupported(){return 'speechSynthesis' in window}
 function empty(){
   const welcome=node('div','mc-empty');welcome.append(node('strong','','今天想一起做点什么？'));
   for(const [k,label] of [['image','生成图片'],['video','生成视频'],['auto','分析文件']]){
     welcome.append(button(label,()=>{mode.value=k;tools=true;update();input.focus();if(k==='auto')files.click()}))
   }
   list.replaceChildren(welcome)
 }
 function start(r){
   q('.mc-empty')?.remove();
   list.append(render(r,true))
 }
 async function payload(attachments,signal){
   const timeout=ms=>signal?AbortSignal.any([signal,AbortSignal.timeout(ms)]):AbortSignal.timeout(ms);
   const data=[];let total=0;
   if(attachments.length>10)throw Error('连同引用最多可发送 10 个附件。');
   for(const a of attachments){
     signal?.throwIfAborted();
     let file=a.file;
     if(!file){
       const response=await fetch(a.url,{redirect:'error',signal:timeout(30000),cache:'no-store'});
       if(!response.ok)throw Error('引用的原作品已不可用，请换一份素材。');
       file=await response.blob()
     }
     total+=file.size;
     if(file.size>40*1048576||total>100*1048576)throw Error('单份素材不能超过 40 MiB，总计不能超过 100 MiB。');
     const ext=a.name.split('.').pop().toLowerCase();
     data.push(await encode({file,type:(a.type||mime[ext]||file.type||'application/octet-stream').split(';')[0]}))
   }
   return {data}
 }
 // Old records may contain several growing snapshots separated by the same
 // quick-reply control. Only collapse proven replays, never generic repeats.
 function legacyReply(text){
   if(!text||text.length<110||text.includes('\x60\x60\x60')||text.length>60000)return text;
   const controls=/\n{2,}((?:帮我|请帮我|帮忙|请把|换成|再来|继续生成|生成一)[^\n]{1,90})/g;
   let item;
   while((item=controls.exec(text))){
     const start=item.index+item[0].length-item[1].length;
     for(let i=start+3;i<=start+item[1].length;i++){
       const key=text.slice(i,i+52);
       if(key.length<52)break;
       const first=text.indexOf(key);
       if(first>=item.index||first===i)continue;
       const prefix=text.slice(first,item.index).trimEnd();
       if(prefix.length<52||!text.startsWith(prefix,i))continue;
       const label=text.slice(start,i);
       const pieces=text.slice(first).split('\n\n'+label);
       if(pieces.length<2)continue;
       if(!pieces.at(-1))pieces.pop();
       if(pieces.length<2||!pieces.every((s,j)=>!j||s.startsWith(pieces[j-1].trimEnd())))continue;
       if(pieces.at(-1).length<=pieces[0].length)continue;
       return text.slice(0,first)+pieces.at(-1)
     }
   }
   return text
 }
 // Persist the most recent replacement as well as deltas on navigation.
 function checkpointReply(){
   const r=activeTurn;
   if(r?.kind!=='chat'||typeof r.partial!=='string')return;
   try{sessionStorage.setItem('mv.chat.partial.'+r.time,r.partial)}catch{}
 }
 window.addEventListener('pagehide',checkpointReply);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)checkpointReply()});
 async function stream(r,attachments,originals,show,signal=controller.signal){
   const messages=[];
   let budget=14000,previousAccount;
   const chain=choiceChain(r),origin=chain[0];
   // Late answers must never pick up intervening tasks or their references.
   const latest=rows.find(t=>t.time===r.previousTime);
   const sameThread=origin?.thread?.id&&origin.thread.account===origin.account&&origin.account===latest?.account&&
     latest.thread?.account===origin.account&&latest.thread.id===origin.thread.id;
   const history=origin&&!sameThread?[...rows.slice(0,rows.indexOf(origin)),...chain]:rows;
   for(const t of history.slice().reverse()){
     if(t.time<=r.since||messages.length>=24||budget<100)break;
     if(t.time>=r.time||t.sideThread)continue;
     if(t.error&&!t.stopped)continue;
     if(t.stopped)previousAccount??=t.account||'';
     // A pending media card still belongs to its account. It is not a reply
     // to replay on another account, nor evidence that generation succeeded.
     if(!t.inboxStatus&&!hasReply(t))continue;
     previousAccount??=t.account||'';
     if(t.inboxStatus)continue;
     const prior=summary(t);
     if(!prior)continue;
     const original=(origin===t||t.preset)&&t.instruction&&t.instruction!==t.prompt?
       t.instruction+userText(t).slice(t.prompt.length):userText(t);
     const p=original.slice(-Math.min(origin?5000:2000,Math.floor(budget/2)));
     const answer=prior.slice(-Math.min(3500,budget-p.length));
     messages.unshift({role:'user',content:p},{role:'assistant',content:answer});
     budget-=p.length+answer.length
   }
   const text=r.instruction;
   if(!text)messages.length=0;
   messages.push({role:'user',content:text});
   update();redraw();
   const answering=chain.at(-1);
   const body={messages,delivery_id:r.deliveryId,previous_account:previousAccount||'',choice_reply:!!answering,
     detached:!!answering&&!sameThread&&answering.time!==r.previousTime,
     files:attachments.map((data,i)=>({name:originals[i].name,data}))};
   // A failed preflight has no bubble on Muse. Walk only explicit links,
   // never skip an uncertain delivery, another owner or a context reset.
   const byTime=new Map(history.map(t=>[t.time,t]));
   let prior=byTime.get(r.previousTime);
   while(prior&&prior.time>r.since&&prior.previousTime<prior.time&&
         prior.error&&!prior.thread&&!prior.receipt&&!hasReply(prior)&&
         (!prior.account||prior.account===previousAccount)&&
         prior.notSent===true){
     prior=byTime.get(prior.previousTime)
   }
   if(prior&&prior.time<=r.since)prior=null;
   if(!body.detached&&prior?.thread?.account&&prior.account===prior.thread.account&&prior.account===previousAccount){
     body.previous_thread=prior.thread.id;
     const last=prior.followups?.findLast(f=>f.account===prior.account&&['sent','posted'].includes(f.state));
     const prompt=last?last.text:prior.instruction??prior.prompt;
     body.previous_send=(prompt||'').replace(/\s+/g,'');
     if(prior.thread.proof){
       body.previous_proof=prior.thread.proof;
       delete body.previous_send
     }
   }
   if(temporary&&!answering){
     body.temporary_account=temporary;
     if(body.previous_account!==temporary){
       body.previous_account=temporary;
       delete body.previous_thread;delete body.previous_send;delete body.previous_proof
     }
   }
   if(r.scheduleAccount){
     body.messages=[{role:'user',content:r.instruction}];
     body.schedule_account=r.scheduleAccount;
     body.previous_account=body.temporary_account=r.scheduleAccount;
     body.detached=true;
     delete body.previous_thread;delete body.previous_send;delete body.previous_proof
   }
   const res=await request('/studio-chat/turn',{method:'POST',signal,body:JSON.stringify(body)});
   if(!res.ok){
     const info=await res.json().catch(()=>({}));
     throw Error(info.error?.message||(typeof info.detail==='string'&&info.detail)||'无法接收回复（HTTP '+res.status+'）')
   }
   if(res.headers.get('content-type')?.includes('application/json')){
     let data;
     try{data=await res.json()}catch(e){
       if(e.name!=='SyntaxError')throw e;
       throw Error('回复格式异常，请核对原对话。')
     }
     if(data?.error)throw Error(data.error.message||'对话失败');
     const message=data?.choices?.[0]?.message,text=message?.content;
     if(message?.mv_activity)activity(r,message.mv_activity);
     if(Array.isArray(message?.mv_widgets))r.widgets=readWidgets(message.mv_widgets);
     if(text==null&&(replyAssets(r).length||r.widgets?.some(w=>w.kind!=='format')))return '';
     if(typeof text!=='string')throw Error('回复格式异常，请核对原对话。');
     return text
   }
   if(!res.body)throw Error('没有收到回复。');
   const reader=res.body.pipeThrough(new TextDecoderStream()).getReader();
   let buffer='',answer='',finished=false;
   try{
     while(!finished){
       const {value,done}=await reader.read();
       if(done&&!buffer)break;
       buffer+=done?'\n':value;
       const lines=buffer.split('\n');buffer=lines.pop();
       for(const line of lines){
         if(!line.startsWith('data:'))continue;
         const json=line.slice(5).trim();
         if(json==='[DONE]'){finished=true;break}
         if(!json)continue;
         let data;
         try{data=JSON.parse(json)}catch{throw Error('回复数据不完整，请核对已收到的内容。')}
         if(!data||typeof data!=='object')throw Error('回复数据不完整，请核对已收到的内容。');
         if(data.error)throw Error(data.error.message||'对话失败');
         const delta=data.choices?.[0]?.delta;
         if(delta?.mv_activity){
           if(delta.mv_activity.assignment?.attempt>1&&answer){
             answer='';show('')
           }
           const before=r.output;
           // The scoped snapshot also covers DOM-only updates, including
           // a controls-only bubble or a lost/late text delta.
           const {bubbles,layout}=delta.mv_activity;
           if(Array.isArray(bubbles)&&bubbles.length&&bubbles.length===layout?.styles?.length&&
              bubbles.every(t=>typeof t==='string')&&(answer!==bubbles.join('\n\n')||!answer&&layout.controls?.length)){
             answer=bubbles.join('\n\n');show(answer)
           }
           activity(r,delta.mv_activity);
           if(delta.mv_activity.video&&r.output!==before)show(answer,r.output)
         }
         if(Array.isArray(delta?.mv_widgets)){
           r.widgets=readWidgets(delta.mv_widgets);
           for(const w of r.widgets){
             const label={space:'已接收空间',audio:'已接收语音',markdown:'已接收文档',document:'已接收原件',choices:'收到可选回复',notice:'附件提示'}[w.kind];
             if(label)record(r,label,w.name||w.text||w.options?.join(' / '))
           }
         }
         if(typeof delta?.mv_replace==='string'){answer=delta.mv_replace;show(answer)}
         else if(typeof delta?.content==='string'&&delta.content){answer+=delta.content;show(answer)}
         else if(delta?.content)throw Error('回复格式异常，请核对已收到的内容。')
       }
     }
   }finally{
     // A proxy can keep the connection open after [DONE] or a malformed event.
     reader.cancel().catch(()=>{});
     reader.releaseLock()
   }
   if(r.stopped)throw new DOMException('已请求中止','AbortError');
   if(!answer&&receiptFailed(r.receipt))throw Error(r.receipt.text);
   if(!finished)throw Error('回复连接已中断，请重新编辑后发送。');
   return answer
 }
 async function poll(r,show){
   let misses=0,previous='',lastStage='',changedAt=Date.now();
   for(;;){
     let task;
     const id=encodeURIComponent(r.job.id);
     const live=api('/studio-media/'+id+'/live',{cache:'no-store',signal:AbortSignal.timeout(2500)}).catch(()=>null);
     try{task=await api(pathFor(r.kind)+'/'+id,{signal:AbortSignal.timeout(15000),cache:'no-store'});
       if(mvTaskState(task.status)==='unknown')throw Error('未能识别任务状态。');
       misses=0}
     catch(e){if(++misses>=4||[401,404].includes(e.httpStatus))throw Error('查询暂停，任务可能仍在运行。'+e.message);show('正在重新连接…');await new Promise(ok=>setTimeout(ok,2500));continue}
     const terminal=!mvActive(task.status);
     if(terminal){ending=true;liveKey='';update()}
     if(Array.isArray(task.account_route)){
       // A service still running the earlier protocol only sends the suffix
       // in route entries. Retain the full owner observed for each attempt.
       r.route=task.account_route.map((part,i,all)=>{
         const prior=r.route?.[i];
         const known=i===all.length-1?task.account:prior?.attempt===part?.attempt?prior?.account:'';
         return part?.account?{...part,account:ownerId(part.account,known)}:part
       })
     }
     // A parallel /live request can still describe the previous attempt or a closed channel.
     const account=ownerId(task.account||r.route?.at(-1)?.account,r.account);
     const matches=s=>!account||!s?.account||sameOwner(s.account,account);
     const current=terminal?null:await live;
     const stored=matches(task.mv_activity)?task.mv_activity:null;
     const info=task.quota_wait?null:terminal?stored:(current?.channel&&matches(current)?current:stored);
     if(account&&account!==r.account){liveKey='';previous='';activity(r,{account});update()}
     if(info&&(info.channel||info.closed)){
       const snapshot=JSON.stringify(info);
       if(snapshot!==previous){activity(r,info);previous=snapshot;await save(r)}
     }else if(current&&liveKey){liveKey='';previous='';update();redraw()}
     if(task.quota_wait){liveKey='';delete r.liveQuestion;delete r.mediaReply;update()}
     if(task.quota_switches)r.quotaSwitches=task.quota_switches;
     if(terminal){
       const failed=task.error||mvTaskState(task.status)!=='completed';
       // Keep the query handle if a completed task hasn't published its file yet.
       if(!failed){
         try{r.output=result(task,r.kind)}catch{throw Error('任务已完成，暂未取到成品地址。请继续查询原任务，无需再次生成。')}
       }
       clearSignature(r.job);delete r.job;
       if(failed)throw Error(task.error||(/cancel/.test(task.status)?'任务已取消':'任务未完成'));
       if(validExtension(task.extension))r.extension=task.extension;
       window.mvRecent();return
     }
     const stage=mvStage({...task,kind:r.kind});
     const waitingFile=task.progress===40&&/^(已完成|Completed|Done)$/i.test(r.nativeSteps?.at(-1)?.label);
     const waitingChoice=r.liveQuestion&&liveKey&&!r.followups?.some(f=>f.question?.id===r.liveQuestion.id);
     const action=info&&!info.closed&&(task.progress??0)<50?taskLabel(info):'';
     const generic=/^(?:生成中|正在生成|努力工作中|Generating)[.… ]*$/i.test(action);
     const status=task.quota_wait?'额度不足，正在交接任务':r.receipt?.text||(waitingChoice?'等待你选择':waitingFile?stage[2]:
       generic?'正在生成'+labels[r.kind]:action||(task.progress===40?stage[2]:stage[0]));
     record(r,stage[0],stage[2],Date.now(),task.account);
     const stageKey=[account,task.attempt,task.progress,status,info?.steps?.length,info?.steps?.at(-1),r.mediaReply].join('|');
     if(stageKey!==lastStage){lastStage=stageKey;changedAt=Date.now()}
     const wait=task.progress===40&&status===stage[0]?stage[2]:status;
     const quiet=(Date.now()-changedAt)/1000;
     if(quiet>=120&&!r.receipt&&!waitingChoice&&task.progress===40){
       setWork(r,'仍在等待'+labels[r.kind]+'结果')
     }else setWork(r,status);
     const note=quiet>=120?' · '+Math.floor(quiet/60)+' 分钟未见新进度，仍在查询原任务':'';
     const waitingMedia=task.progress===40&&r.followups?.length&&action&&!waitingChoice&&!waitingFile&&!r.receipt;
     show((task.quota_switches?'已换号，沿用原要求和素材 · ':task.attempt>1?'第 '+task.attempt+' 次尝试 · ':'')+wait+(waitingMedia&&wait!==stage[2]?' · '+stage[2]:'')+note,true);
     await new Promise(ok=>setTimeout(ok,document.hidden?4000:liveKey?950:1800))
   }
 }
 // During final collection the worker has already sealed its input queue.
 // Move only never-submitted messages to the next native turn. Do not touch
 // ambiguous deliveries or whatever the user is still typing.
 function nextPending(r){
   if(!collecting.delete(r)||r.error||controller?.signal.aborted)return;
   const pending=(r.followups||[]).filter(f=>!f.question&&!f.submitted&&['pending','posting'].includes(f.state));
   if(!pending.length)return;
   const [first,...rest]=pending;
   r.followups=r.followups.filter(f=>!pending.includes(f));
   return {since:r.since,kind:'chat',preset:'auto',prompt:first.text,instruction:first.text,
     params:{},attachments:first.attachments||[],time:nextTurnTime(),previousTime:r.time,
     followups:rest.map(f=>({...f,afterReply:undefined,account:undefined,state:'pending'}))}
 }
 async function run(r,holder){
   activeTurn=r;liveKey='';ending=false;if(!r.job)controller=new AbortController();
   busy=true;update();warn('');delete r.error;
   let shownReply='';
   function show(msg,monitor=false){
     if(monitor){
       // The engine's numbers are stage codes, not an estimate of time remaining.
       let status=holder.querySelector('.mc-progress');
       if(!status){
         status=button('查看任务进度',()=>inspectTurn(r));status.className='mc-progress';
         status.replaceChildren(glyph('pending'),node('span'),node('time'),glyph('chevron'));
         holder.replaceChildren(status)
       }
       // Keep only the current attempt's visible reply. The media file may arrive later.
       const question=liveKey&&!ending?r.liveQuestion:null;
       const answered=question&&r.followups?.some(f=>f.question?.id===question.id);
       const reply=question?question.text:r.mediaReply||'';
       const version=JSON.stringify([reply,question?.id,answered,liveKey]);
       if(shownReply!==version){
         holder.querySelector('.mc-live-reply')?.remove();
         if(!answered&&(reply||question)){
           const bubble=rich(reply);bubble.classList.add('mc-live-reply');
           if(question)bubble.append(liveChoices(r,question,liveKey,bubble));
           status.before(bubble)
         }
         shownReply=version
       }
       status.querySelector('span').textContent=msg;
       status.querySelector('time').textContent=mvElapsed((Date.now()-r.time)/1000);
       status.ariaLabel='查看任务进度，'+msg;
       if(pinned)bottom();
       return
     }
     const follow=pinned,bubble=node('div','mc-text',msg);
     if(r.kind==='chat'&&!r.partial){
       bubble.classList.add('mc-typing');bubble.setAttribute('role','status');bubble.ariaLabel=msg;bubble.title=msg;
       bubble.replaceChildren(node('i'),node('i'),node('i'))
     }
     holder.replaceChildren(bubble);if(follow)bottom()
   }
   try{
     setWork(r,r.job?'恢复任务查询':r.attachments.length?'准备参考附件':'正在发送');record(r,r.work);
     if(!r.job){
       r.kind='chat';r.deliveryId=crypto.randomUUID();
       const sources=choiceChain(r)[0]?.attachments||r.attachments;
       show(sources.length?'正在准备附件…':'正在发送…');await save(r);
       // A desktop update may serve new assets while its original server is
       // still running. Decide before POST and never replay a timed-out send.
       let originals=null;
       if(sources.length){
         const res=await request('/studio-chat/capabilities',{signal:AbortSignal.any([controller.signal,AbortSignal.timeout(8000)]),cache:'no-store'});
         if(res.ok&&(await res.json()).original_files===true)originals=sources;
         else
           throw Error('当前后台尚未开放原件发送。请重启 MuseVideo2API 后重新发送。')
       }
       const {data}=await payload(sources,controller.signal);
       controller?.signal.throwIfAborted();
       if(r.kind==='chat'){
         let first=true;activity(r,{step:'等待 Muse 回复'});
         const tick=setInterval(()=>{
           if(first)show('等待 Muse 回复 · '+mvElapsed((Date.now()-r.time)/1000))
         },1000);
         // Keep every delta for recovery, but paint at most once per frame.
         // A stalled background tab still gets a synchronous pagehide checkpoint.
         let lastSaved=0,frame=0,live=null;
         const paint=()=>{
           frame=0;
           if(first)return;
           if(!live){
             live=node('div','mc-body');
             holder.replaceChildren(live)
           }
           live.hidden=!r.partial&&!!r.output;
           const plan=replyPlan(r),groups=new Map();
           const texts=plan.parts.map((part,i)=>{
             const el=plan.layout&&(part||plan.layout.controls?.length)?nativeBubble(part,plan.layout,i,r):
               node('div','mc-text',part||r.work||'正在接续任务');
             nativeChoices(r,el,plan.layout,i);
             return {nodes:[el]}
           });
           groups.set('text',texts);
           live.replaceChildren(...texts.flatMap(t=>t.nodes));
           nativeOrder(live,plan,groups,false);
           drawMoods(r,live,true);
           if(pinned)bottom()
         };
         liveViews.set(r,()=>{if(!first&&!frame)frame=requestAnimationFrame(paint)});
         try{r.answer=await stream(r,data,originals,(part,clip)=>{
           if(first&&part)record(r,'接收回复正文');
           if(part&&!r.receipt&&(!r.liveLabel||/等待 Muse 回复/.test(r.liveLabel)))setWork(r,'正在回复');
           const revised=r.partial&&!part.startsWith(r.partial);
           if(revised)for(const f of r.followups||[]){
             if(f.afterReply&&!part.startsWith(r.partial.slice(0,f.afterReply.offset)))delete f.afterReply
           }
           first=false;r.partial=part;
           if(revised&&r.followups?.length)drawFollowups(r);
           if(clip){
             cancelAnimationFrame(frame);paint();
             const block=node('div','mc-body'),player=media(clip);
             const tools=node('div','mc-asset-tools'),link=node('a','','下载');
             link.href=url(clip);link.download=clip.name;
             tools.append(link);block.append(player,tools);holder.append(block);
             if(pinned)bottom()
           }else if(!frame)frame=requestAnimationFrame(paint);
           if(Date.now()-lastSaved>500){
             lastSaved=Date.now();scheduleRedraw();
             checkpointReply()
           }
         })}
         finally{liveViews.delete(r);clearInterval(tick);cancelAnimationFrame(frame)}
         r.replyFormat=3;
         delete r.partial;
         if(r.missingVideo&&!r.undelivered&&!r.widgets?.some(w=>w.kind==='choices')){
           r.localNotice='本轮未取回可播放的视频，请核对 Muse 原对话。';
           if(!r.answer){r.error=r.localNotice;delete r.localNotice}
         }
         if(!r.output)r.output=replyAssets(r)[0];
         if(!r.error&&!hasReply(r)){
           if(!inboxes.has(r.time))throw Error('没有收到回复。');
           r.inboxStatus='waiting'
         }
       }
     }
     if(r.job)await poll(r,show)
   }catch(e){
     const reason=r.stopped?'已请求中止，仍会接收原对话的新消息。':e.name==='AbortError'?'已停止接收回复':e.name==='TimeoutError'?'等待超时，请核对任务记录。':e.message==='Failed to fetch'?'网络连接已中断，请核对任务记录后重试。':e.message;
     if(r.partial){r.answer=r.partial;r.replyFormat=3;r.localNotice=reason}
     if(r.thread&&!r.stopped&&!r.job&&(e.message==='Failed to fetch'||e.name==='TypeError'||reason.startsWith('回复连接已中断')))r.streamLost=true;
     r.error=reason;delete r.partial
   }
   finally{
     waitNotice.remove();
     const next=nextPending(r);
     liveKey='';ending=true;controller=null;delete r.liveQuestion;delete r.work;delete r.liveLabel;settle(r);
     try{
       if(r.error)record(r,r.attachmentSource?'附件未发送':r.notSent?'消息未发送':'本轮中断',attachmentErrorText(r));
       else if(!r.inboxStatus)r.receivedAt=Date.now();
       r.receipt=finalReceipt(r);
       drawReceipt(r);drawFollowups(r);
       if(next&&db){
         try{await transaction(store=>{store.put(r);return store.add(next)})}
         catch{warn('未能在本机保存消息，请勿刷新。')}
       }else await save(r)
     }finally{activeTurn=null;busy=false;idle();update()}
     try{sessionStorage.removeItem('mv.chat.partial.'+r.time)}catch{}
     const follow=pinned;
     if(deliveryEnded(r))holder.remove();else replaceReply(holder,r);
     if(!r.error)announceResult(r);
     else if(interrupted(r))recoverDeliveries([r]);
     if(follow)bottom()
     redraw();
     if(next){
       rows.push(next);start(next);
       const pending=node('div','mc-row');list.append(pending);bottom();
       return run(next,pending)
     }
   }
 }
 function resume(r,row){
   if(busy)return;
   const pending=node('div','mc-row');row.replaceWith(pending);return run(r,pending)
 }
 // A second click on the newly swapped stop/microphone must not undo a send.
 send.addEventListener('click',e=>{if(e.detail>1)e.preventDefault()});
 box.onsubmit=e=>{e.preventDefault();return submitMessage()};
 async function submitMessage(){
   if(!loaded||busy&&!activeTurn)return;
   if(voice)return voice.stop();
   if(busy){
     const text=input.value;
     if(text.trim()||refs.length||quote?.asset)return supplement(activeTurn,text);
     if(controller||liveKey)return stopChat();
     return
   }
   if(scheduleDraft&&scheduleDraft.account!==(chosen||currentTurn()?.account))return warn('工作台 · 请切回此定时任务的原账号。');
   const prompt=input.value.trim()?input.value:'';
   if(!prompt&&!refs.length&&!quote?.asset){
     if(canDictate)return voiceInput();
     return
   }
   const {k,use}=plan();
   if(updating)return warn('更新进行中，请稍后发送。');
   const attachments=use?[use,...refs]:refs.slice();
   if(attachments.length>10||attachments.reduce((n,a)=>n+(a.file?.size||a.bytes||0),0)>100*1048576)
     return warn('含引用最多 10 个附件，总计不能超过 100 MiB。');
   const params={};
   if(k!=='auto'&&ratio.value)params.aspect_ratio=ratio.value;
   if((k==='video'||k==='extend')&&sec.value)params.duration=Number(sec.value);
   if(k==='extend')params.video_mode='extend';
   const {brief='',since=0}=memory();
   const history=[];
   if(brief)history.push('固定要求：'+brief);
   if(quote?.text)history.push('引用：'+quote.text);
   const current=presetText(prompt,k,params);
   const instruction=current&&history.length?history.join('\n')+'\n当前要求（优先）：'+current:current;
   const r={since,preset:k,time:nextTurnTime(),previousTime:rows.at(-1)?.time,
     prompt,kind:'chat',params,attachments,quote:quote?.text,anchor:quote?.anchor,instruction};
   if(scheduleDraft){r.scheduleAccount=scheduleDraft.account;r.instruction=prompt;scheduleDraft=null}
   rows.push(r);start(r);const pending=node('div','mc-row');list.append(pending);
   input.value='';mode.value='auto';omit=false;ratio.value='';sec.value='';refs=[];quote=null;tools=false;tray();bottom();
   await run(r,pending)
 };
 const menu=q('.mc-pop');
 act('menu').onclick=()=>{menu.hidden=!menu.hidden;act('menu').ariaExpanded=String(!menu.hidden)};
 root.addEventListener('click',e=>{if(!act('menu').contains(e.target)){menu.hidden=true;act('menu').ariaExpanded='false'}});
 async function pickWork(){
   const d=node('dialog','mc-search mc-picker'),grid=node('div','mc-works');
   const head=node('div','mc-search-head');
   head.append(node('strong','','从作品库添加参考'),button('管理作品',()=>{d.close();goTab('media')}),button('关闭作品库',()=>d.close(),'close'));
   d.append(head,node('div','mc-alert'),grid);root.append(d);d.onclose=()=>d.remove();d.showModal();
   grid.textContent='正在读取作品…';
   try{
     const {media:items}=await api('/admin/media',{signal:AbortSignal.timeout(15000),cache:'no-store'});
     if(!d.open)return;
     grid.replaceChildren();
     for(const a of items){
       if(!a?.name||a.name.startsWith('.')||!a.bytes||!['image','video'].includes(a.kind))continue;
       const source=location.origin+'/v1/media/'+encodeURIComponent(a.name);
       const pick=button('添加参考 '+a.name,()=>{
         if(refs.length+Number(!!quote?.asset)>=10)throw Error('最多 10 份参考素材');
         if(refs.some(r=>r.url===source)||quote?.asset?.url===source)throw Error('已经添加这份作品');
         if(a.bytes>40*1048576)throw Error('单个参考素材不能超过 40 MiB');
         refs.push({name:a.name,url:source,kind:a.kind,bytes:a.bytes});tray();d.close();input.focus()
       });
       const thumb=node('img');thumb.alt=a.name;thumb.loading='lazy';
       thumb.src=a.kind==='video'?source+'/thumbnail':source;
       pick.replaceChildren(thumb,node('span','',labels[a.kind]+' · '+new Date(a.mtime*1000).toLocaleDateString()));
       grid.append(pick)
     }
     if(!grid.children.length)grid.textContent='作品库还没有可用的图片或视频。'
   }catch(e){if(d.open)grid.textContent=e.name==='TimeoutError'?'读取作品超时，请重新打开作品库。':e.message}
 }
 act('library').onclick=pickWork;
 async function frame(video){
   if(!video||video.readyState<2)throw Error('请先播放到想要的画面。');
   video.pause();
   const canvas=node('canvas');canvas.width=video.videoWidth;canvas.height=video.videoHeight;
   canvas.getContext('2d').drawImage(video,0,0);
   const blob=await new Promise(ok=>canvas.toBlob(ok,'image/png'));
   if(!blob)throw Error('当前帧无法读取。');
   const file=new File([blob],'画面-'+video.currentTime.toFixed(2)+'s.png',{type:'image/png'});
   add([file]);tools=true;update()
 }
 act('export').onclick=()=>{
   const link=node('a');link.href=URL.createObjectURL(new Blob([rows.map(t=>['我：'+userText(t),'Muse：'+(summary(t,true)||'处理中')].join('\n')).join('\n\n')],{type:'text/plain'}));
   link.download='Muse 对话.txt';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000)
 };
 let joining=false;
 function chooseSegment(r,row,local){
   if(joining||updating)return warn('请等待当前本机操作结束。');
   const pick=node('input');pick.type='file';pick.accept='video/mp4,video/webm,video/quicktime,.mov';
   pick.onchange=async()=>{
     const segment=pick.files[0],src=r.attachments.find(a=>a.kind==='video');
     if(!segment||joining||updating||!row.isConnected)return;
     if(!segment.size||segment.size>40*1048576)return warn('请选择不超过 40 MiB 的续段视频。');
     joining=local.disabled=true;local.textContent='正在补拼…';warn('');
     try{
       let file=src.file;
       if(!file){
         const url=new URL(src.url,location.origin);
         if(url.origin!==location.origin||!url.pathname.startsWith('/v1/media/'))throw Error('原片地址无效。');
         const response=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(30000)});
         if(!response.ok)throw Error('原片已不在媒体库，无法补拼。');
         file=await response.blob()
       }
       const body=new FormData();body.append('original',file,'original.mp4');body.append('segment',segment,'segment.mp4');
       const task=await api('/studio-join'+(r.params.duration?'?seconds='+r.params.duration:''),{method:'POST',body,signal:AbortSignal.timeout(720000)});
       if(!validExtension(task.extension))throw Error('未能核实补拼结果，请查看媒体库。');
       r.output=result(task,'video');r.extension=task.extension;r.recovered=true;r.receivedAt=Date.now();
       record(r,'本机补拼完成','使用本条原片和所选续段，未重新提交生成。');
       delete r.error;await save(r);
       const replacement=render(r);row.replaceWith(replacement);locate(replacement);redraw();window.mvRecent()
     }catch(e){warn(e.message+' 本机补拼未调用 Muse。')}
     finally{joining=local.disabled=false;local.textContent='本机补拼'}
   };
   pick.click()
 }
 function compare(before,after){
   list.querySelectorAll('video,audio').forEach(v=>v.pause());
   const d=node('dialog','mc-compare'),pair=node('div','mc-pair');
   d.append(button('关闭对比',()=>d.close(),'close'),pair);
   for(const [label,a] of [['原始参考',before],['本次结果',after]]){
     const pane=node('div');pane.append(node('div','',label),media(a));pair.append(pane)
   }
   if(after.kind==='video'){
     const [left,right]=pair.querySelectorAll('video');left.muted=true;
     const seek=node('input');seek.type='range';seek.min=0;seek.max=1000;seek.value=0;seek.ariaLabel='对比进度';
     const length=()=>Math.min(left.duration,right.duration);
     seek.oninput=()=>{
       if(!Number.isFinite(length()))return;
       left.currentTime=right.currentTime=length()*Number(seek.value)/1000
     };
     const pause=()=>{left.pause();right.pause();toggle.textContent='同步播放'};
     left.onended=right.onended=pause;
     left.ontimeupdate=()=>{
       if(!Number.isFinite(length())||left.paused||right.paused)return;
       seek.value=left.currentTime/length()*1000;
       if(Math.abs(left.currentTime-right.currentTime)>.12)right.currentTime=left.currentTime
     };
     const toggle=button('同步播放',async()=>{
       if(!left.paused||!right.paused){pause();return}
       if(left.ended||right.ended)left.currentTime=right.currentTime=0;
       else right.currentTime=left.currentTime;
       try{await Promise.all([left.play(),right.play()]);toggle.textContent='同步暂停'}
       catch{pause();toggle.textContent='无法播放，请检查原文件'}
     });
     d.append(seek,toggle)
   }
   d.onclose=()=>{d.querySelectorAll('video').forEach(v=>v.pause());d.remove()};
   root.append(d);d.showModal()
 }
 function search(){
   const d=node('dialog','mc-search'),field=node('input'),hits=node('div','mc-hits'),tabs=node('div','mc-filters');
   field.type='search';field.placeholder='搜索消息和作品';field.ariaLabel=field.placeholder;
   const head=node('div','mc-search-head');head.append(glyph('find'),field,button('关闭搜索',()=>d.close(),'close'));
   d.append(head,tabs,hits);root.append(d);
   // Search a snapshot of the displayed conversation. Pending supplements are
   // searchable locally, but never become confirmed context for later requests.
   const entries=[];
   for(let index=rows.length-1;index>=0;index--){
     const r=rows[index];
     for(const mine of [false,true]){
       if(!mine&&deliveryEnded(r))continue;
       const files=mine?[...r.attachments,...(r.followups||[]).flatMap(f=>f.attachments||[])]:replyAssets(r);
       const text=mine?[r.prompt,...(r.followups||[]).map(f=>f.text),r.receipt?.text].filter(Boolean).join('\n'):summary(r,true);
       const body=[text,...files.map(a=>a.name)].filter(Boolean).join(' ');
       if(body)entries.push({mine,r,files,body,lower:body.toLowerCase()})
     }
   }
   let filter='全部',matches=[],shown=0;
   const count=node('div','mc-search-count');
   count.setAttribute('role','status');tabs.after(count);
   function more(){
     const fragment=document.createDocumentFragment(),end=Math.min(shown+60,matches.length);
     for(;shown<end;shown++){
       const {entry:{mine,r,body},i}=matches[shown];
       const hit=button('',()=>{
         d.close();
         locate(document.getElementById('turn-'+r.time+'-'+Number(mine))||document.getElementById('turn-'+r.time+'-1'))
       });
       const who=mine?'我':'Muse',when=new Date(mine?r.time:r.receivedAt||r.time).toLocaleString();
       const snippet=body.slice(Math.max(0,i-15),i+85).replace(/\s+/g,' ');
       hit.ariaLabel=who+' · '+snippet;
       hit.append(node('span','',who+' · '+when),node('div','',snippet));
       fragment.append(hit)
     }
     count.textContent=shown<matches.length?'显示 '+shown+' / '+matches.length+' 条':'共 '+shown+' 条';
     if(shown<matches.length){
       const next=button('加载更多',()=>{
         const previous=next.previousElementSibling;
         next.remove();more();previous.nextElementSibling?.focus({preventScroll:true})
       });
       next.className='mc-more';fragment.append(next)
     }
     hits.append(fragment)
   }
   function draw(){
     matches=[];shown=0;hits.replaceChildren();
     const key=field.value.trim().toLowerCase();
     for(const entry of entries){
       const {r,mine,files,lower}=entry;
       if(filter==='文件'&&!(mine?files.some(a=>a.kind==='document'):r.widgets?.some(w=>w.kind==='markdown'||w.kind==='document')))continue;
       if(filter==='语音'&&!(mine?files.some(a=>a.kind==='audio'):r.widgets?.some(w=>w.kind==='audio')))continue;
       if(filter==='收藏'&&(mine||!r.liked))continue;
       if(['图片','视频'].includes(filter)&&!files.some(a=>labels[a.kind]===filter))continue;
       const i=lower.indexOf(key);
       if(i>=0)matches.push({entry,i})
     }
     more();
     hits.scrollTop=0;
     if(!matches.length)hits.append(node('div','mc-hint','暂无匹配内容'))
   }
   for(const v of ['全部','图片','视频','文件','语音','收藏']){
     const tab=button(v,()=>{filter=v;for(const b of tabs.children)b.ariaPressed=String(tab===b);draw()});
     tab.ariaPressed=String(v===filter);tabs.append(tab)
   }
   field.oninput=draw;field.onkeydown=e=>{
     if(e.isComposing)return;
     if(e.key==='Escape'){e.preventDefault();d.close()}
     if(e.key==='Enter')hits.querySelector('button')?.click()
   };
   d.onclose=()=>d.remove();d.onclick=e=>{if(e.target===d&&e.clientY<d.getBoundingClientRect().top)d.close()};
   draw();d.showModal();field.focus()
 }
 act('find').onclick=search;
 document.addEventListener('keydown',e=>{
   if(root.hidden||$('operations').hidden)return;
   if(e.key==='Escape'){menu.hidden=true;act('menu').ariaExpanded='false'}
   if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!q('dialog[open]')){e.preventDefault();search()}
 });
 act('clear').onclick=async()=>{
   if(voice)return warn('请先结束语音输入。');
   if(busy||joining||!loaded)return warn('请等本轮回复或本机补拼完成。');
   if(mdSession&&!mdSession.close())return;
   if(!confirm('清空此浏览器的对话、固定要求和上传附件？媒体库作品会保留。'))return;
   loaded=false;update();
   try{if(db)await transaction(s=>s.clear())}
   catch{warn('清空失败，请稍后重试。');return}
   finally{loaded=true;update()}
   for(const key of inboxes.keys())stopInbox(key,true);
   selectOwner('',false);mainTurn=null;
   showOwner("","");
   for(const u of urls.values())URL.revokeObjectURL(u);
   readyLink.hidden=true;readyLink.replaceChildren();
   clearRecording();localStorage.removeItem(prefsKey);showMemory();
   closePreview();if(root.classList.contains('with-space'))closeSpace();scope='';urls.clear();lengths.clear();rows=[];refs=[];quote=null;input.value='';omit=false;mode.value='auto';ratio.value='';sec.value='';tools=false;warn('');tray();empty();redraw()
 };
 async function recoverJoins(){
   const legacy=rows.filter(t=>t.kind==='video'&&t.params?.video_mode==='extend'&&!t.extension&&t.output?.name&&/^[a-f0-9]{32}\.mp4$/i.test(t.output.name));
   if(!legacy.length)return;
   try{
     const {media}=await api('/admin/media',{signal:AbortSignal.timeout(3500)});
     const byName=new Map(media.map(a=>[a.name,a]));
     for(const t of legacy){
       const joined=byName.get('joined_'+t.output.name);
       if(!joined||joined.kind!=='video'||!joined.bytes)continue;
       const url=location.origin+'/v1/media/'+encodeURIComponent(joined.name);
       t.output={name:joined.name,kind:'video',url,bytes:joined.bytes}
     }
   }catch{/* Original files remain available when the library is offline. */}
 }
 const usableAsset=a=>['image','video','audio','document'].includes(a?.kind)&&typeof a.name==='string'&&
   (a.file instanceof Blob||typeof a.url==='string'&&!!a.url);
 const validExtension=ext=>ext&&['source','added','total'].every(k=>Number.isFinite(ext[k])&&ext[k]>0);
 function restoreTurn(r){
   // Normalize old or interrupted records in memory only. One damaged card
   // must not prevent the entire conversation from opening.
   if(!r||!Number.isFinite(r.time)||!Number.isFinite(new Date(r.time).getTime()))return false;
   for(const key of ['answer','error','nativeTitle','nativeSummary','quote','partial']){
     if(typeof r[key]!=='string')delete r[key]
   }
   if(typeof r.prompt!=='string')r.prompt='历史消息';
   if(!Array.isArray(r.bubbles)||!r.bubbles.every(v=>typeof v==='string')){delete r.bubbles;delete r.layout}
   if(!['chat','image','video'].includes(r.kind))r.kind='chat';
   if(r.preset)r.preset=presetOf(r.preset);
   delete r.auto;
   if(!Array.isArray(r.ownerHistory))delete r.ownerHistory;
   if(!Number.isFinite(new Date(r.receivedAt).getTime()))delete r.receivedAt;
   const keep=(key,valid)=>{r[key]=Array.isArray(r[key])?r[key].filter(valid):[]};
   keep('attachments',usableAsset);
   keep('followups',f=>typeof f?.text==='string');
   delete r.liveQuestion;
   for(const f of r.followups){
     f.attachments=Array.isArray(f.attachments)?f.attachments.filter(usableAsset):[];
     f.receipt=readReceipt(f.receipt);
     if(f.question&&(typeof f.question.text!=='string'||!Array.isArray(f.question.options)||
        !f.question.options.every(label=>typeof label==='string')))delete f.question
   }
   if(!r.params||typeof r.params!=='object'||Array.isArray(r.params))r.params={};
   if(typeof r.instruction!=='string')delete r.instruction;
   keep('events',ev=>typeof ev?.label==='string');
   keep('nativeSteps',ev=>typeof ev?.label==='string');
   keep('constraints',s=>typeof s==='string');
   keep('widgets',w=>{
     if(w?.kind==='document')return w.file instanceof File&&w.file.name===w.name&&Object.hasOwn(documentTypes,fileExt(w.name))&&w.file.type===documentTypes[fileExt(w.name)];
     if(w?.kind==='audio')return w.file instanceof Blob;
     if(w?.kind==='space')return typeof w.name==='string'&&(!w.body||typeof w.body==='string');
     if(w?.kind==='choices'){
       if(!Array.isArray(w.options)||!w.options.length||
          !w.options.every(s=>typeof s==='string'&&s.trim()))return false;
       if(!Number.isInteger(w.chosen)||!w.options[w.chosen])delete w.chosen;
       return true
     }
     if(w?.kind==='format')return Array.isArray(w.bold);
     if(w?.kind==='markdown')return typeof w.name==='string'&&(typeof w.text==='string'||!!w.origin?.card);
     return w?.kind==='notice'&&typeof w.text==='string'
   });
   if(typeof r.mediaReply!=='string')delete r.mediaReply;
   if(r.output&&!usableAsset(r.output))delete r.output;
   if(r.referenceOnly&&!usableAsset(r.referenceOnly))delete r.referenceOnly;
   // Older clients accepted a reference card even when the tool returned zero bytes.
   if(r.kind==='chat'&&r.output?.kind==='video'&&r.replyFormat!==3&&
      /无成片可附|没有视频文件被交付/.test(r.answer)&&/返回字节数为\s*0|没有返回视频/.test(r.answer)&&
      !/重试成功|已成功生成|视频已生成|已附上成片/.test(r.answer)){
     r.referenceOnly=r.output;delete r.output;r.undelivered=true
   }
   if(!validExtension(r.extension))delete r.extension;
   if(typeof r.job?.id!=='string'||!r.job.id.trim()||r.kind==='chat')delete r.job;
   else if(typeof r.job.signature!=='string')delete r.job.signature;
   return true
 }
 // An interrupted tab may have missed the final inbox event. Only an
 // exact local delivery receipt can restore it. Never replay the prompt.
 const recoveryTimers=new Map();
 async function recoverDeliveries(targets=rows,manual=false,attempt=0){
   let found=false;
   for(const r of targets){
     const lost=interrupted(r)||r.inboxStatus==='closed';
     if(r.kind!=='chat'||!r.account||r.job||activeTurn===r)continue;
     const bound=r.thread?.account===r.account&&r.thread.id;
     // Older unscoped file-only records can contain the previous answer
     // before the current one. Never edit them on text similarity alone.
     const legacy=bound&&!r.instruction&&!r.prompt&&r.attachments?.length&&!r.followups?.length&&
       !r.bubbles?.length&&!r.layout&&!r.output&&r.answer&&!r.error&&!r.stopped;
     const pending=pendingVideo(r);
     // An older client saved only the last question and skipped
     // poster-backed video steps. Backfill only an identical verified turn.
     const missingChoice=r.layout?.choices?.length&&!r.widgets?.some(w=>w.kind==='choices');
     const missingDoc=r.widgets?.some(w=>w.kind==='notice'&&/\.m(?:d|arkdown)未能取回，请在 Muse 查看原件。$/i.test(w.text));
     const staleSteps=r.nativeTitle&&r.nativeSteps?.length&&(/^(进行中|In progress)$/i.test(r.nativeState)||
       r.thread?.proof&&r.nativeSteps.some(e=>!e.body&&!e.assets?.length&&!e.documents?.length&&
         !/^(子智能体|Subagent)\s*\d+$/i.test(e.label)));
     const enrich=bound&&!lost&&!pending&&!legacy&&r.answer&&r.layout&&r.bubbles?.length&&
       (missingDoc||staleSteps||!Array.isArray(r.layout.controls)&&(missingChoice||r.followups?.length&&rows.indexOf(r)>=rows.length-24));
     if(!(bound&&(lost||pending||legacy||enrich)||!r.output&&(r.stopped||r.error==='已停止接收回复')))continue;
     const id=r.deliveryId||r.followups?.at(-1)?.id;
     if(!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(id))continue;
     clearTimeout(recoveryTimers.get(r));recoveryTimers.delete(r);
     try{
       const before={account:r.account,thread:r.thread?.id,proof:r.thread?.proof,answer:r.answer};
       const data=await api('/studio-chat/recovered',{method:'POST',
         body:JSON.stringify({account:r.account,delivery_id:id,thread:r.thread?.id||''}),signal:AbortSignal.timeout(4000)});
       if(!rows.includes(r)||activeTurn===r||(r.thread?.id&&data.thread!==r.thread.id))continue;
       // A live update, account change or newer turn beats a stale disk read.
       if(r.account!==before.account||r.thread?.id!==before.thread||r.thread?.proof!==before.proof||
          r.answer!==before.answer||lost&&!(interrupted(r)||r.inboxStatus==='closed')||
          (r.deliveryId||r.followups?.at(-1)?.id)!==id||before.proof&&data.proof&&data.proof!==before.proof)continue;
       if(enrich){
         if(data.thread!==bound||JSON.stringify(data.bubbles)!==JSON.stringify(r.bubbles)||
            r.answer!==r.bubbles.join('\n\n')||r.thread.account!==r.account||
            r.thread.proof&&data.proof!==r.thread.proof)continue;
         let updated=false;
         const controls=data.layout?.controls;
         if(!Array.isArray(r.layout.controls)&&Array.isArray(controls)&&controls.length&&
            controls.every(w=>Number.isInteger(w?.target)&&r.bubbles[w.target]!=null&&
              Array.isArray(w.options)&&w.options.length&&w.options.every(s=>typeof s==='string'&&s.trim()))&&
            !r.widgets?.some(w=>w.kind==='choices'&&w.chosen!=null)){
           r.layout.controls=controls;updated=true
         }
         // Never replace an edited or deleted file or guess among same-name cards.
         if(missingDoc&&Array.isArray(data.documents)){
           for(const [index,w] of r.widgets.entries()){
             if(w.kind!=='notice')continue;
             const matches=data.documents.filter(d=>d?.kind==='markdown'&&
               d.origin?.account===r.account&&d.origin.thread===bound&&
               /^hatch-chat-file-card-(?:[\da-f]{2}){1,2048}$/i.test(d.origin.card)&&
               w.text===d.name+'未能取回，请在 Muse 查看原件。');
             if(matches.length!==1||r.widgets.some(other=>sameFile(other.origin,matches[0].origin))||
                r.deletedDocuments?.some(x=>sameFile(x,matches[0].origin)))continue;
             r.widgets[index]=matches[0];updated=true
           }
         }
         if(r.nativeTitle&&data.task?.title===r.nativeTitle){
           // A task may complete after the last message. Only extend the exact
           // same ordered prefix, never roll back, substitute or merge owners.
           const labels=data.task.steps,state=data.task.task_state;
           const compatible=staleSteps&&data.proof&&Array.isArray(labels)&&labels.every(s=>typeof s==='string')&&
             r.nativeSteps.every((s,i)=>s.account===r.account&&s.label===labels[i])&&
             (r.nativeState===state||/^(进行中|In progress)$/i.test(r.nativeState)&&
               /^(已完成|Completed|错误|Error|失败|Failed|已屏蔽|Blocked|已取消|Cancelled)$/i.test(state));
           if(compatible&&(labels.length>r.nativeSteps.length||r.nativeState!==state)){
             applyTask(r,{steps:labels,task_state:state,generating:data.task.generating||{},description:data.task.description});
             updated=true
           }
           for(const d of data.task.details||[]){
             const ev=r.nativeSteps?.[d.index];
             if(!ev||ev.account!==r.account||ev.label!==d.label||!d.body||typeof d.body!=='string')continue;
             if(compatible&&!ev.body){
               ev.body=d.body;ev.heading=d.heading;updated=true
             }
             if(d.body!==ev.body)continue;
             const media=taskAssets(d.assets);
             if(!media.some(a=>a.kind==='video')||ev.assets?.some(a=>a.kind==='video'))continue;
             ev.assets=media;updated=true
           }
         }
         if(updated){
           const row=document.getElementById('turn-'+r.time+'-0');
           if(row)replaceReply(row,r);
           found=true;redraw();await save(r)
         }
         continue
       }
       if(data.inbox&&r.account===(chosen||currentTurn()?.account)&&inboxes.get(r.time)?.token!==data.inbox){
         listen(r,data.inbox);
         found=true
       }
       if(!data.videos?.length&&!(lost&&data.bubbles?.length))continue;
       if(legacy&&!data.bubbles?.length)continue;
       if(data.bubbles){
         if(!Array.isArray(data.bubbles)||!data.bubbles.every(t=>typeof t==='string')||
            data.layout?.styles?.length!==data.bubbles.length)continue;
         const full=data.bubbles.join('\n\n');
         // Muse may rewrite an entire draft. Require a verified binding to
         // replace, rather than append to, an interrupted partial response.
         const revised=lost&&bound&&/^[a-f0-9]{64}$/.test(before.proof)&&before.proof===data.proof;
         if(!revised&&!full.startsWith(r.answer||'')){
           const prior=legacy&&rows.find(t=>t.time===r.previousTime);
           if(!prior?.answer||prior.account!==r.account||prior.thread?.account!==r.account||
              prior.thread.id!==bound||r.answer!==prior.answer+'\n\n'+full)continue
         }
         r.bubbles=data.bubbles;r.layout=data.layout;r.replyFormat=3;
         r.answer=full;rememberOrder(r)
       }
       for(const video of data.videos||[])receivedVideo(r,video);
       if(data.task?.title&&(!r.nativeTitle||data.task.title===r.nativeTitle))applyTask(r,data.task);
       bindThread(r,r.account,data.thread,data.proof);
       clearInterruption(r);delete r.stopped;
       if(!data.inbox&&(pendingVideo(r)||/^(进行中|In progress)$/i.test(r.nativeState))){
         r.streamLost=true;r.localNotice='已取回内容，任务状态待核对。'
       }
       found=true;
       const row=document.getElementById('turn-'+r.time+'-0');
       drawFollowups(r);
       if(row)replaceReply(row,r);
       redraw();await save(r)
     }catch{/* Keep the local record when the server is temporarily unavailable. */}
     finally{
       // A new tab can load before the old stream has released its worker.
       if(interrupted(r)&&r===rows.at(-1)&&!inboxes.has(r.time)&&!recoveryTimers.has(r)&&!r.output){
         recoveryTimers.set(r,setTimeout(()=>{
           recoveryTimers.delete(r);
           if(r===rows.at(-1)&&interrupted(r)&&!inboxes.has(r.time))recoverDeliveries([r],false,attempt+1)
         },Math.min(60000,1500*2**Math.min(attempt,6))))
       }
     }
   }
   if(manual&&!found)warn('暂未找到这条消息的新回执，请核对 Muse 原会话。工作台没有重发。')
 }
 async function init(){
   try{
     db=await new Promise((ok,no)=>{
       const req=indexedDB.open('mv-main-conversation',1);
       req.onupgradeneeded=()=>req.result.createObjectStore('turns',{keyPath:'time'});
       req.onsuccess=()=>ok(req.result);req.onerror=()=>no(req.error)
     });
     rows=(await transaction(s=>s.getAll(IDBKeyRange.bound(0,Number.MAX_SAFE_INTEGER)))).filter(restoreTurn);
     const drafts=await transaction(s=>s.getAll(IDBKeyRange.lowerBound('draft:')));
     for(const d of drafts){
       if(d.time===draftKey){
         draftRevision=d.revision||'';
         refs=Array.isArray(d.refs)?d.refs.filter(usableAsset):[];
         quote=typeof d.quote?.text==='string'&&(!d.quote.asset||usableAsset(d.quote.asset))?d.quote:null
       }
       else if(Date.now()-d.at>86400000)await transaction(s=>s.delete(d.time))
     }
   }catch{warn('无法打开本地记录，本次对话仅在当前页面保留。')}
   try{
     const options=JSON.parse(sessionStorage.getItem('mv.chat.options'));
     if(options){
       mode.value=presetOf(options.mode);
       ratio.value=mode.value==='auto'?'':options.ratio||'';
       sec.value=options.timeMode&&['video','extend'].includes(mode.value)?options.seconds||'':'';
       omit=!!options.omit;tools=!!options.tools;
       const mismatch=options.draftRevision!=null&&options.draftRevision!==draftRevision;
       if(options.hasFiles===false||mismatch){refs=[];quote=null}
       if(options.hasFiles&&(mismatch||(!refs.length&&!quote)||
          (options.fileCount!=null&&(refs.length!==options.fileCount||!!quote!==options.hasQuote)))){
         omit=true;mode.value='auto';warn('附件草稿未能完整恢复，请核对素材并确认发送方式。')
       }
     }
   }catch{warn('未能恢复创作选项，请核对后再发送。')}
   tray();
   await recoverJoins();
   const waiting=[],history=document.createDocumentFragment();
   // Restore the subscriptions first so an empty, still-live turn survives reload.
   try{
     for(const item of JSON.parse(sessionStorage.getItem(subscriptions)||'[]')){
       if(!Array.isArray(item))continue;
       const [time,token,revision]=item,r=rows.find(item=>item.time===time);
       if(r&&!r.inbound&&r.account===(chosen||rows.at(-1)?.account))listen(r,token,revision)
     }
   }catch{}
   for(const [i,r] of rows.entries()){
     const lazy=i<rows.length-8;
     // This legacy error was raised before Send. Preserve the record and
     // allow re-edit to resolve its last verified predecessor.
     if(r.kind==='chat'&&!r.thread&&!r.receipt&&!hasReply(r)&&r.attachments?.length&&
        !r.attachmentSource&&r.error===legacyAttachmentError){
       r.notSent=true;r.attachmentSource='local'
     }
     if(r.kind==='chat'&&!r.thread&&!r.receipt&&!hasReply(r)&&
        r.error==='内部错误: 未能核对原 Muse 会话，消息未发送。请检查原对话后重试。')r.notSent=true;
     if(!r.job||r.error)settle(r);
     else for(const f of r.followups||[])if(f.state==='pending'||f.state==='posting')f.state='unknown';
     if(r.answer&&!r.replyFormat){
       const clean=legacyReply(r.answer);
       if(clean!==r.answer){r.originalAnswer=r.answer;r.answer=clean}
     }
     r.receipt=r.job&&!r.error?readReceipt(r.receipt):finalReceipt(r);
     if(r.job&&!r.error){history.append(render(r,true,lazy));const holder=node('div','mc-row');history.append(holder);waiting.push([r,holder])}
     else{
       if(r.inboxStatus){
         if(r.error||hasReply(r))delete r.inboxStatus;
         else r.inboxStatus=inboxes.has(r.time)?'waiting':'closed'
       }
       if(!r.inboxStatus&&!r.error&&!hasReply(r)){
         const key='mv.chat.partial.'+r.time;
         const partial=sessionStorage.getItem(key)??r.partial;
         r.error='上次回复已中断，请核对任务记录后再试。';
         if(partial){r.answer=partial;r.replyFormat=3;r.localNotice=r.error}
         delete r.partial;
         if(partial!=null)transaction(s=>s.put(r)).then(()=>sessionStorage.removeItem(key)).catch(()=>{})
       }
       if(!r.inbound)history.append(render(r,true,lazy));
       if(!deliveryEnded(r))history.append(render(r,false,lazy))
     }
   }
   if(!rows.length)empty();else list.replaceChildren(history);
   loaded=true;remember();update();bottom();
   reconnect();ensureMain();
   recoverDeliveries();
   const preference=localStorage.getItem('mv.side');
   if(!root.hidden&&side.hidden&&(preference==='open'||(!preference&&innerWidth>=1320)))openTasks(false);
   for(const pair of waiting)await run(...pair)
 }
 window.mvChatBusy=()=>busy||joining||!!voice;
 let started=null;
 function startReceiver(){
   if(!started){update();started=init()}
   return started
 }
 window.mvStartReceiver=startReceiver;
 window.mvConversation=active=>{
   sessionStorage.setItem('mv.chat.visible',active?'1':'0');
   if(!active){
     if(closing)hideSide();else cancelMotion();
     stopPolling();detail.close();closePreview();
     root.querySelectorAll('audio,video').forEach(v=>v.pause());voice?.leave();return
   }
   if(!started)startReceiver();
   else if(loaded&&side.hidden&&(localStorage.getItem('mv.side')==='open'||(!localStorage.getItem('mv.side')&&innerWidth>=1320)))openTasks(false);
   else if(!side.hidden){redraw();if(!sideTimer&&!sideRequest)pollSide()}
   requestAnimationFrame(()=>{update();if(pinned)bottom()})
 };
 if(sessionStorage.getItem('mv.chat.visible')==='1'&&performance.getEntriesByType('navigation')[0]?.type==='reload')goTab('chat');
 else if(chosen)startReceiver();
})();
