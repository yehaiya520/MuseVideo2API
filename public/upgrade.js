'use strict';
(()=>{
 const button=$('mvUpgrade'),msg=$('updateMsg');
 function installServiceControl(){
   const appearance=$('mvAppearance');
   if(!appearance)return;
   const card=document.createElement('section');
   card.id='mvService';card.setAttribute('aria-label','后台服务');
   card.innerHTML=`<div class="mv-service-icon" aria-hidden="true">
     <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="7" rx="2.5"/><rect x="3" y="13" width="18" height="7" rx="2.5"/><path d="M6.5 7.5h.3m-.3 9h.3M15 7.5h2.5M15 16.5h2.5"/></svg>
   </div>
   <div class="mv-service-copy" role="status" aria-atomic="true">
     <div><strong>后台服务</strong><span>检查中</span></div>
     <div class="mv-service-note"></div>
   </div>
   <button type="button" id="mvRestart" aria-label="一键重启后台服务">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4v6h6M4.3 10a8 8 0 1 1 .7 6"/></svg>
    <span>一键重启</span>
   </button>`;
   appearance.after(card);
   const action=$('mvRestart'),badge=card.querySelector('.mv-service-copy span'),note=card.querySelector('.mv-service-note');
   const hint='重启后自动连接，保留当前页面和草稿。';
   let running=false,verifyOnly=false,sequence=0,prior='',timer;
   const localBusy=()=>window.mvStudioBusy?.()||window.mvChatBusy?.();
   function show(state,title,info){
     clearTimeout(timer);verifyOnly=false;
     card.dataset.state=state;badge.textContent=title;note.textContent=info;
     const pending=state==='pending';
     action.disabled=pending;
     action.setAttribute('aria-busy',String(pending));
     const label=pending?title:prior?'重新连接':'一键重启';
     action.lastElementChild.textContent=label;
     action.setAttribute('aria-label',label==='一键重启'?'一键重启后台服务':label);
     if(state==='busy')timer=setTimeout(check,4000)
   }
   async function probe(){
     const info=await window.mvAPI('/studio-service',{cache:'no-store',signal:AbortSignal.timeout(3200)});
     if(typeof info.instance!=='string'||!info.instance)throw Error('未能核实后台状态。');
     return info
   }
   function unavailable(e){
     if(e.httpStatus===404){
       show('warn','待启用','首次启用需要先退出旧后台，再从快捷方式启动工作台。');
       verifyOnly=true;action.lastElementChild.textContent='检查连接';action.setAttribute('aria-label','检查后台连接');
       return
     }
     show('warn','连接异常',e.httpStatus===401?'请从快捷方式重新打开工作台。':'无法连接本机服务，请检查后台是否已启动。')
   }
   function display(info){
     if(!info.managed)return show('warn','独立运行','请通过 MuseVideo2API 启动器打开，才能自动重启。');
     if(info.restarting)return show('busy','重启中','后台正在切换，请稍候。');
     if(info.busy||localBusy())return show('busy','使用中','请等当前任务结束后再重启。');
     show('ok','运行中',hint)
   }
   async function check(){
     if(running||prior||updating||document.hidden||!card.getClientRects().length)return;
     const id=++sequence;
     try{const info=await probe();if(id===sequence)display(info)}
     catch(e){if(id===sequence)unavailable(e)}
   }
   new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting))check()}).observe(card);
   document.addEventListener('visibilitychange',check);
   async function reconnect(){
     const until=Date.now()+45000;
     show('pending','连接中','正在等待新服务启动，请稍候。');
     do{
       await new Promise(resolve=>setTimeout(resolve,700));
       try{
         const info=await probe();
         if(info.instance===prior||info.restarting)continue;
         await window.mvAPI('/readyz',{cache:'no-store',signal:AbortSignal.timeout(3000)});
         prior='';
         show('ok','已重启','后台服务已重新连接，可以继续使用。');
         window.mvStatus?.();
         timer=setTimeout(check,6500);
         return
       }catch(e){if(e.httpStatus===401)return unavailable(e)}
     }while(Date.now()<until);
     show('warn','等待连接','尚未确认新服务已启动。可重新连接，不会重复重启。')
   }
   action.onclick=async()=>{
     if(updating||running)return;
     if(verifyOnly)return check();
     sequence++;
     if(!prior&&localBusy())return show('busy','使用中','请先完成当前任务或语音录入，再重启服务。');
     running=true;button.disabled=updating=true;
     try{
       if(prior)return await reconnect();
       show('pending','检查中','正在检查对话和任务队列…');
       const info=await probe();
       if(info.restarting){prior=info.instance;return await reconnect()}
       if(!info.managed||info.busy||localBusy())return display(info);
       prior=info.instance;
       show('pending','重启中','正在安全关闭旧服务…');
       try{
         await window.mvAPI('/studio-service/restart?expected='+encodeURIComponent(prior),{
           method:'POST',signal:AbortSignal.timeout(6000)
         })
       }catch(e){
         // A closed socket may mean shutdown already began. Never repeat POST.
         if(e.httpStatus>=400){
           prior='';
           return show('warn','未重启',e.httpStatus===404?'当前后台尚未支持重启，请先重新启动后台服务。':e.message)
         }
       }
       await reconnect()
     }catch(e){unavailable(e)}
     finally{running=false;button.disabled=updating=false}
   }
 }
 installServiceControl();
 function notice(text){msg.textContent=text;msg.hidden=!text}
 msg.onclick=()=>{if(!updating)notice('')};
 button.onclick=async()=>{
   if(updating)return;
   if(!$('mvBusy').hidden||window.mvChatBusy?.())return notice('请等当前对话或作品生成完成再更新。');
   button.disabled=updating=true;
   notice('正在检查 MuseVideo2API 正式版…');
   try{
     const v=await window.mvAPI('/studio-update',{cache:'no-store'});
     if(!v.available)return notice('MuseVideo2API '+v.current+' 已是最新版本。');
     if(!confirm('将 MuseVideo2API '+v.current+' 更新至 '+v.tag+' 并重启工作台？\n请先保存草稿。生成服务、作品和账号不变。'))return notice('');
     notice('正在下载和校验 MuseVideo2API…');
     const installed=await window.mvAPI('/studio-update?tag='+encodeURIComponent(v.tag),{method:'POST'});
     notice('更新已安装，正在重新连接…');
     for(let i=0;i<55;i++){
       await new Promise(ok=>setTimeout(ok,1200));
       try{
         const info=await window.mvAPI('/studio-id',{cache:'no-store',signal:AbortSignal.timeout(2500)});
         if('v'+info.studio===installed.tag){location.reload();return}
       }catch{}
     }
     throw Error('未确认工作台重启，请重新打开快捷方式。备份目录 '+installed.backup)
   }catch(e){notice('MuseVideo2API · '+e.message)}
   finally{button.disabled=updating=false}
 };
})();
