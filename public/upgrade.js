'use strict';
(()=>{
 const button=$('mvUpgrade'),msg=$('updateMsg');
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
