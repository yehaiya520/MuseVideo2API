"""Read rich replies from this app's isolated Muse chat before the turn closes."""
import base64
import queue
import secrets
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
import json
import re
import threading
import time
from pathlib import Path

from delivery import CAPTION_MATCH, FILE_GROUPS, USER_GAPS

# A single Muse request may span several sends. Check the entire ordered
# sequence before opening a card. Never open links found in message text.
USER_SELECTORS = r"""
 const user='.hatch-chat-groupable-bubble[class*=chat-user-bubble],.hatch-chat-groupable-bubble[class*=hatch-user-bubble-bg],[data-message-author-role=user]';
 const outside='aside,nav,form,dialog,[role=dialog],[hidden],[aria-hidden=true],[class*="group/status-avatar"],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]';
"""
TURN_USERS = r"""(keys=>{
 // Main chat has no thread ID or local send. Only take nodes following
 // the native message present when this account first connected.
 if(keys.length===1&&typeof keys[0]?.after==='string'){
   if(location.origin!=='https://muse.ai')return null;
   if(keys[0].side){
     if(location.pathname!=='/thread/'+keys[0].side)return null;
     const messages=[...document.querySelectorAll('[data-message-id][data-message-role]')].filter(n=>
       !n.closest('aside,nav,dialog,[role=dialog],[hidden],[aria-hidden=true],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]'));
     if(messages.findLast(n=>n.dataset.messageRole==='user')?.dataset.messageId!==keys[0].user)return null;
     const pos=messages.findIndex(n=>n.dataset.messageId===keys[0].after);
     return pos>=0?[messages[pos]]:null
   }
   if(location.pathname!=='/')return null;
   const anchor=keys[0].after?[...document.querySelectorAll('[data-message-id]')]
     .find(el=>el.dataset.messageId===keys[0].after):document.head;
   return anchor?[anchor]:null
 }
 __SELECTORS__
 const groups=__GROUPS__;
 const mounted=[...new Set([...document.querySelectorAll(user),...groups])].filter(e=>!e.closest(outside)&&e.getClientRects().length);
 const gaps=__USER_GAPS__(mounted);
 const users=[...mounted,...gaps]
   .sort((a,b)=>a===b?0:(a.compareDocumentPosition(b)&4)?-1:1).slice(-keys.length);
 if(users.length!==keys.length||!users.every((e,i)=>{
   if(gaps.includes(e))return false;
   if(keys[i]?.attachment!=null)return groups[keys[i].attachment]===e;
   const s=e.innerText||'',matches=t=>t.replace(/\s+/g,'').slice(0,512)===keys[i];
   const plain=s.replace(/^\s*(?:你|您|You)\s*[:：][ \t]*\n+/i,'');
   if(keys[i]?.caption)return __CAPTION__(plain,keys[i].caption);
   return matches(s)||matches(plain)
 }))return null;
 return users
})""".replace('__SELECTORS__',USER_SELECTORS).replace('__USER_GAPS__',USER_GAPS).replace('__GROUPS__',FILE_GROUPS).replace('__CAPTION__',CAPTION_MATCH)

SCAN = r"""
const outside='form,aside,nav,dialog,[role=dialog],[hidden],[aria-hidden=true],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]';
const keys=/*turn*/null;
const users=keys?__USERS__(keys):[...document.querySelectorAll('div.hatch-chat-groupable-bubble[class*=chat-user-bubble]')].slice(-1);
const user=users?.[0];
if (!user) return [];
const uploads=keys?.some(k=>k?.attachment!=null)?__GROUPS__:[];
const parts = [...document.querySelectorAll('div.hatch-chat-groupable-bubble[class*=hatch-agent-bubble-bg], [data-message-author-role=assistant], [data-testid="hatch-chat-attachment-presentation-audio"],[data-testid="hatch-chat-attachment-presentation-file"]')]
  .filter(e=>user.compareDocumentPosition(e)&4 && !users.some(u=>u.contains(e)) &&
    !uploads.some(u=>u.contains(e)) && !e.closest(outside+',[class*=chat-user-bubble]') &&
    !e.closest('[class~="group/msg"]')?.querySelector('[class*=chat-user-bubble],[data-message-author-role=user]'));
""".replace('__GROUPS__',FILE_GROUPS).replace('__USERS__',TURN_USERS)
# Keep the label and state together, including equal labels on different
# questions. Only project reply controls, never generic toolbars or links.
CHOICE_GROUP = r"""
function choiceGroup(el){
  const selector='button,[role=button],[role=radio],[data-testid*="quick-reply"],[data-testid*="suggestion"]';
  const buttons=[...el.querySelectorAll(selector)].filter(b=>
    !b.querySelector(selector)&&!b.closest('pre,code,a,form,[role=toolbar],[hidden],[aria-hidden=true],[data-pel-click="text_with_button_click"],[data-pel-click="navigation_widget_click"]')&&
    b.getClientRects().length&&getComputedStyle(b).visibility==='visible'&&b.innerText?.trim());
  if(!buttons.length)return null;
  const group={options:buttons.map(b=>b.innerText.trim())};
  const disabled=buttons.map(b=>!!b.closest('[aria-disabled=true],[disabled],[inert]'));
  if(disabled.some(Boolean))group.disabled=disabled;
  const chosen=buttons.findIndex(b=>b.matches('[aria-checked=true],[aria-pressed=true],[aria-selected=true]'));
  if(chosen>=0)group.chosen=chosen;
  return group
}
"""
INSPECT = '(()=>{' + SCAN + CHOICE_GROUP + r"""
const result=[];
let fileIndex=0;
for(const [index,el] of parts.entries()){
  if(el.matches('div[role=button][aria-label]')&&el.querySelector('img')&&/(空间|Space)$/i.test(el.innerText.trim())){
    result.push({kind:'space',index,name:el.ariaLabel.slice(0,120)})
  }else if(el.dataset.testid?.endsWith('presentation-file')){
    const slot=fileIndex++;
    const card=el.querySelector('[data-testid^="hatch-chat-file-card-"]');
    if(!card){result.push({kind:'notice',text:'文件卡片无法识别，请在 Muse 查看原件。'});continue}
    const id=card.dataset.testid.split('-').pop();
    const name=new TextDecoder().decode(Uint8Array.from(id.match(/[a-f0-9]{2}/gi)||[],s=>parseInt(s,16))).split('/').pop();
    // Muse may show a localized document title instead of the storage name.
    const lines=card.innerText.trim().split(/\n+/);
    const title=/^md$/i.test(lines.at(-1))?lines.at(-2)?.trim():'';
    result.push({kind:/\.(md|markdown)$/i.test(name)?'markdown':'document',index:slot,name,
      cardId:card.dataset.testid,title:title||'',thread:location.pathname.match(/^\/thread\/([\w-]+)$/)?.[1]||''});
  }else if(el.dataset.testid?.endsWith('presentation-audio')){
    result.push({kind:'audio',index});
  }else{
    const group=choiceGroup(el);
    // Legacy clients can only answer the last question. All earlier
    // groups travel as anchored layout.controls in the native protocol.
    if(group&&(users.at(-1).compareDocumentPosition(el)&4))result.push({kind:'choices',...group});
    const bold=[...el.querySelectorAll('strong,b,h1,h2,h3,[class*=font-bold],[class*=font-semibold]')]
      .filter(b=>!b.closest('button,pre,code')).map(b=>b.innerText?.trim()).filter(t=>t&&t.length<=240);
    if(bold.length)result.push({kind:'format',bold:bold.slice(0,60)});
  }
}
return result.slice(0,24)
})()"""

OPEN = '(async()=>{' + SCAN + r"""
const target=parts.filter(e=>e.dataset.testid?.endsWith(CARDTYPE))[INDEX];
if(!target)return;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function waitFor(fn){
  for(let i=0;i<45;i++){
    const found=fn();if(found)return found;
    await sleep(100)
  }
}
const byId=id=>document.querySelector('[data-testid="hatch-file-editor-'+id+'"]');
if(target.dataset.testid?.endsWith('presentation-file')){
  const card=target.querySelector('[data-testid^="hatch-chat-file-card-"]');
  const {cardId,name,title,readSource}=FILEMETA;
  if(!card||card.dataset.testid!==cardId||byId('file-name'))return;
  const names=[name,name.replace(/\.[^.]+$/,'')];
  if(title)names.push(title);
  const matches=()=>names.includes(byId('file-name')?.innerText.trim());
  // The file editor replaces the activity pane. Closing the editor alone
  // leaves it collapsed, so subsequent passive polls can never see completion.
  const panel=()=>document.querySelector('[data-testid=hatch-status-panel-sliding-surface]');
  const width=panel()?.getBoundingClientRect().width;
  const thread=location.pathname;
  card.click();
  try{
    const more=await waitFor(()=>matches()&&byId('more-actions'));
    if(!more)return 'not-ready';
    more.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerType:'mouse',button:0,buttons:1}));
    more.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,pointerType:'mouse',button:0}));
    more.click();
    // A passive reconnection can revisit the same file many times.
    // Prefer the verified editor's read-only source over repeated downloads.
    if(readSource){
      const view=await waitFor(()=>byId('view-source')||byId('download'));
      if(view===byId('view-source')&&view&&!view.disabled&&matches()){
        view.click();
        const field=await waitFor(()=>byId('textarea'));
        if(location.pathname!==thread||!matches()||typeof field?.value!=='string')return 'not-ready';
        return {source:field.value}
      }
    }
    const download=await waitFor(()=>!byId('download')?.disabled&&byId('download'));
    if(download&&matches()){download.click();await sleep(400);return 'download'}
    return 'not-ready'
  }finally{
    byId('close')?.click();
    await waitFor(()=>!byId('file-name'));
    if(width&&!panel()&&location.pathname===thread){
      // Only restore the pane we displaced, using its native edge handle.
      // Never activate a chat control or a task from this cleanup path.
      for(let i=0;i<10&&!panel();i++){
        await sleep(80);
        if(location.pathname!==thread||panel()||byId('file-name')||document.querySelector('[role=dialog]'))break;
        const handle=document.querySelector('[data-testid=hatch-status-panel-open-drag-handle]');
        const box=handle?.getBoundingClientRect();
        if(!box?.width||!box.height||getComputedStyle(handle).visibility!=='visible')continue;
        const rtl=getComputedStyle(handle).direction==='rtl';
        const x=rtl?box.right-2:box.left+2,y=box.top+box.height/2;
        if(!handle.contains(document.elementFromPoint(x,y)))continue;
        const drag=(type,dx)=>handle.dispatchEvent(new PointerEvent(type,{
          bubbles:true,pointerId:1,pointerType:'mouse',isPrimary:true,buttons:type==='pointerup'?0:1,
          button:0,clientX:x+(rtl?dx:-dx),clientY:y}));
        drag('pointerdown',0);drag('pointermove',20);drag('pointermove',width);drag('pointerup',width);
        break
      }
    }
  }
}
if(!target.dataset.testid?.endsWith('presentation-audio'))return;
const btn=target.querySelector('button[aria-label*="播放"],button[aria-label^="Play" i]');
if(!btn)return;
// Muse creates the audio element on demand. Only read the new player in
// this worker tab, mute it before playback, and only accept a local Blob.
const old=HTMLMediaElement.prototype.play;
let player;
try{
  HTMLMediaElement.prototype.play=function(...args){
    if(this.tagName==='AUDIO'){this.muted=true;player=this}
    return old.apply(this,args)
  };
  btn.click();
  const src=await waitFor(()=>player?.currentSrc||player?.src);
  if(!src?.startsWith('blob:'+location.origin+'/'))return;
  player.pause();
  const blob=await (await fetch(src)).blob();
  if(!blob.size||blob.size>LIMIT)return;
  return await new Promise(resolve=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(reader.result.split(',')[1]);
    reader.onerror=()=>resolve(null);
    reader.readAsDataURL(blob)
  });
}finally{
  HTMLMediaElement.prototype.play=old;
  player?.pause()
}
})()"""


SPACE = '(async()=>{' + SCAN + r"""
const card=parts.find(e=>e.matches('div[role=button][aria-label]')&&e.ariaLabel===TITLE&&/(空间|Space)$/i.test(e.innerText.trim()));
if(!card)return;
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const images=[...card.querySelectorAll('img')];
async function png(img){
  if(!img)return '';
  try{
    await Promise.race([img.decode(),wait(1800)]);
    const c=document.createElement('canvas');
    c.width=Math.min(900,img.naturalWidth);c.height=Math.min(650,img.naturalHeight);
    c.getContext('2d').drawImage(img,0,0,c.width,c.height);
    return c.toDataURL().split(',')[1]||''
  }catch{return ''}
}
const item={cover:await png(images[0]),icon:await png(images[1])};
const old=location.pathname;
card.click();
  for(let i=0;i<45;i++){
    await wait(150);
    if(location.pathname!==old&&/^\/library\/artifacts\/[\w-]+$/.test(location.pathname)){
      item.path=location.pathname;
      const frame=[...document.querySelectorAll('iframe')].find(f=>f.title===card.ariaLabel&&f.src.startsWith(location.origin+'/api/hatch/cvm-frame'));
      if(!frame)continue;
      await wait(2000);
      // Plain text only. Never embed or execute the remote Space in Studio.
      item.body=frame.contentDocument?.body?.innerText?.trim().slice(0,50000)||'';
      const rect=frame.getBoundingClientRect();
      if(rect.width>=300 && rect.height>=260 && rect.top>=0 && rect.left>=0 &&
         rect.bottom<=innerHeight+1 && rect.right<=innerWidth+1 &&
         document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2)===frame){
        item.clip={x:Math.ceil(rect.left)+1,y:Math.ceil(rect.top)+1,
                   width:Math.floor(rect.width)-3,height:Math.floor(rect.height)-3,scale:1};
      }
      break
    }
  }
return item
})()"""


def audio_type(data):
    if data.startswith(b'RIFF') and data[8:12]==b'WAVE':
        return 'wav', 'audio/wav'
    if data.startswith(b'OggS'):
        return 'ogg', 'audio/ogg'
    if data[4:8]==b'ftyp':
        return 'm4a', 'audio/mp4'
    if data.startswith(b'\x1aE\xdf\xa3'):
        return 'webm', 'audio/webm'
    if data.startswith(b'ID3') or (len(data)>1 and data[0]==255 and data[1]&224==224):
        return 'mp3', 'audio/mpeg'
    raise ValueError('unsupported audio')


DOCUMENTS = {'.pdf', '.docx', '.xlsx', '.pptx', '.csv', '.tsv', '.json', '.txt',
             '.md', '.markdown', '.srt', '.vtt', '.zip', '.ods', '.odt', '.odp'}


def scope(script,keys):
    return script.replace('/*turn*/null',json.dumps(keys),1)


def fetch_item(engine, item, limit, stopped, keys=None):
    if item['kind']=='space':
        try:
            result=engine.page.js(scope(SPACE.replace('TITLE',json.dumps(item['name'])),keys),await_promise=True,timeout=15)
            if not isinstance(result,dict) or not (result.get('cover') or result.get('path')):
                raise ValueError('space unavailable')
            clip=result.pop('clip',None)
            if clip and not stopped():
                # Capture just the visible Space stage. Never capture the chat or side panel.
                try:
                    shot=engine.page.send('Page.captureScreenshot',dict(format='png',clip=clip,captureBeyondViewport=False),timeout=5)
                    preview=shot['result']['data']
                    if len(preview)<min(limit,4*1024*1024):
                        result['preview']=preview
                except Exception:
                    pass
            return dict(kind='space',name=item['name'],**result)
        finally:
            engine.page.js("""document.querySelector('[data-testid="hatch-space-stage-close"]')?.click()""")
    script = OPEN.replace('INDEX',str(int(item['index']))).replace('LIMIT',str(limit))
    script = script.replace('CARDTYPE',json.dumps('presentation-audio' if item['kind']=='audio' else 'presentation-file'))
    title=item.get('title','') if item['kind']=='markdown' else ''
    if len(title)>200 or title in ('.','..') or re.search(r'[\\/:*?"<>|\x00-\x1f]',title):
        title=''
    passive=keys and isinstance(keys[0],dict) and ('after' in keys[0] or 'caption' in keys[0])
    meta=dict(name=item.get('name',''),cardId=item.get('cardId'),title=title,
              readSource=bool(passive and item['kind']=='markdown'))
    script = scope(script.replace('FILEMETA',json.dumps(meta)),keys)
    if item['kind']=='audio':
        data = engine.page.js(script, await_promise=True, timeout=12)
        if not isinstance(data,str) or len(data)>limit*4//3+4:
            raise ValueError('audio unavailable')
        ext, mime = audio_type(base64.b64decode(data[:64],validate=True))
        return dict(kind='audio',name='Muse 语音.'+ext,mime=mime,data=data)
    name=item['name']
    ext=Path(name).suffix.lower()
    if ext not in DOCUMENTS or re.search(r'[\\/:*?"<>|\x00-\x1f]',name):
        raise ValueError('unsupported document')
    stems={Path(name).stem.casefold()}
    if title:
        stems.add(title.casefold())
    folder = Path(engine.download_dir)
    before = set(folder.iterdir())
    state=engine.page.js(script,await_promise=True,timeout=16)
    if state=='not-ready' and not stopped():
        # Retry opening only when the editor never offered a download.
        # Never replay a click after an ambiguous download or an exception.
        state=engine.page.js(script,await_promise=True,timeout=16)
    if meta['readSource'] and isinstance(state,dict) and isinstance(state.get('source'),str):
        if len(state['source'].encode())>min(limit,1024*1024):raise ValueError('invalid document')
        return dict(kind='markdown',name=name,text=state['source'])
    if state!='download':
        raise ValueError('editor unavailable')
    for _ in range(60):
        if stopped():
            break
        for f in set(folder.iterdir())-before:
            if (f.suffix.lower()!=ext or not any(
                    re.fullmatch(re.escape(stem)+r'(?: \(\d+\))?',f.stem.casefold()) for stem in stems)
                    or f.is_symlink() or not f.is_file()):
                continue
            cap=min(limit,1024*1024) if item['kind']=='markdown' else limit
            with f.open('rb') as src:
                data=src.read(cap+1)
            if not data or len(data)>cap or (ext=='.pdf' and not data.startswith(b'%PDF-')):
                raise ValueError('invalid document')
            if item['kind']=='markdown':
                return dict(kind='markdown',name=name,text=data.decode('utf-8-sig'))
            return dict(kind='document',name=name,data=base64.b64encode(data).decode('ascii'))
        time.sleep(.1)
    raise ValueError('download timeout')


def collect(engine, stop_event, prompt='', keys=None):
    def stopped():
        return stop_event is not None and stop_event.is_set()
    if stopped() or not engine.page:
        return []
    try:
        # Attachment cards may mount after the final text and Stop disappear.
        want_file=any(k in prompt[-650:].lower() for k in ('附件','文件','.md','markdown','语音','音频','audio','voice','空间','space','按钮','选项'))
        deadline=time.monotonic()+(4 if want_file else 1)
        script=scope(INSPECT,keys)
        hard_limit=deadline+2
        prior=None
        stable_at=0
        while True:
            items=engine.page.js(script,timeout=4)
            if stopped() or not isinstance(items,list):
                return []
            now=time.monotonic()
            cards=[i for i in items if isinstance(i,dict) and i.get('kind') in ('audio','markdown','document','space')]
            if cards and cards!=prior:
                prior=cards
                stable_at=now+.85
                deadline=max(deadline,min(now+1,hard_limit))
            if now>=deadline or (cards and now>=stable_at) or (not cards and any(
                    isinstance(i,dict) and i.get('kind')=='choices' for i in items)):
                break
            time.sleep(.18)
    except Exception:
        return []
    result=[]
    limit=20*1024*1024
    count=0
    indices={'audio':0,'space':0}
    for item in items if isinstance(items,list) else []:
        if stopped():
            return []
        if not isinstance(item,dict):
            continue
        kind=item.get('kind')
        if kind in ('choices','format','notice'):
            result.append(item)
        elif kind in indices or kind in ('markdown','document'):
            count+=1
            if kind in indices:
                item['index']=indices[kind]
                indices[kind]+=1
            origin=None
            if kind=='markdown' and item.get('thread') and getattr(engine,'current_acc_id',None):
                origin=dict(account=engine.current_acc_id,thread=item['thread'],card=item.get('cardId'))
            try:
                if count>6 or limit<=0:
                    raise ValueError('turn limit')
                part=fetch_item(engine,item,limit,stopped,keys)
                if origin:part['origin']=origin
                limit-=sum(len(part.get(k,''))*3//4 for k in ('data','cover','icon','preview'))+len(part.get('text','').encode())
                result.append(part)
            except Exception:
                label=item.get('name') or {'audio':'语音','space':'空间'}.get(kind,'文件')
                if origin and origin['card'] and count<=6:
                    # A slow download must not suppress the verified file card.
                    # Its editor can still read the source on demand.
                    result.append(dict(kind='markdown',name=label,origin=origin))
                else:
                    result.append(dict(kind='notice',text=label+'未能取回，请在 Muse 查看原件。'))
    return result


# Read the worker's currently visible status. Match a new task by time and
# prompt before opening details, never import a neighbouring account's history.
STATUS = r"""((prompt,started,open,title,seen,canOpen,reading)=>{
 const surface=document.querySelector('[data-testid=hatch-status-panel-sliding-surface]');
 const visible=n=>n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden'&&
   !n.closest('[hidden],[aria-hidden=true],aside nav,[role=dialog],.hatch-chat-groupable-bubble');
 const selector='[class*="group/status-avatar"],[data-testid="hatch-status-avatar"]';
 const avatars=[...document.querySelectorAll(selector)].filter(visible);
 // Prefer the visible avatar, never a hidden copy in the sliding panel.
 let status='';
 for(const avatar of avatars){
   const lines=(avatar.innerText||'').split('\n').map(s=>s.trim()).filter(Boolean);
   const line=lines.at(-1)||'';
   if(line&&line.length<=100&&!/^(Muse|已连接|Connected|Connecting|连接中|编辑|Edit)$/i.test(line)){
     status=line;
     break
   }
 }
 const out={status};
 const dialog=[...document.querySelectorAll('[role=dialog],dialog[open]')].find(el=>el.getClientRects().length);
 if(open){
   if(!dialog)return {...out,_closed:true};
   const compact=s=>s.replace(/\s+/g,'');
   // A Markdown preview can contain its own h1. Only the dialog header
   // identifies the task, never the title of a document inside its detail.
   const headings=[...dialog.querySelectorAll('h1,h2,[data-testid="task-title"]')].filter(h=>
     !h.closest('[data-testid^="hatch-chat-file-card-"],[hidden],[aria-hidden=true]')&&h.getClientRects().length);
   const statePattern=/^(已完成|未完成|进行中|已取消|失败|错误|已屏蔽|已定时|Blocked|Completed|Failed|Error|In progress|Cancelled|Scheduled)$/i;
   const lines=dialog.innerText.trim().split('\n').map(s=>s.trim());
   const state=statePattern.test(lines[0])?lines[0]:'';
   const taskHeading=headings.find(h=>h.dataset.testid==='task-title')||
     headings.find(h=>statePattern.test(h.innerText.split('\n')[0].trim()))||headings.find(h=>h.tagName==='H1');
   if(!title)return out;
   // Schedules have a separate read-only summary here. No synthetic steps,
   // no clicking permission, run, toggle or delete controls during polling.
   if(/^(已定时|Scheduled)$/i.test(state)){
     const toggle=dialog.querySelector('[role=switch][aria-checked]');
     const native=dialog.querySelector('[data-pel-impression=scheduled_task_detail_impression]');
     if(!native&&(!toggle?.getClientRects().length||toggle.closest('[hidden],[aria-hidden=true]'))||
        !headings.some(h=>h.innerText.trim()===title)||lines[1]!==title)return out;
     return {...out,task_state:state,schedule:{...(toggle?{enabled:toggle.getAttribute('aria-checked')==='true'}:{}),
       body:lines.slice(2).join('\n').trim()}}
   }
   if(!compact(taskHeading?.innerText||dialog.innerText).includes(compact(title)))return out;
   const buttons=[...dialog.querySelectorAll('button.items-start')].filter(b=>b.innerText.trim()&&b.getClientRects().length);
   if(!buttons.length)return out;
   if(state)out.task_state=state;
   const steps=[],rows=[];
   const first=buttons[0],rect=first.getBoundingClientRect();
   let pane;
   for(let n=first.parentElement;n&&n!==dialog;n=n.parentElement){
     pane=[...n.children].find(el=>{
       const box=el.getBoundingClientRect();
       return box.left>=rect.right-1&&box.width>100&&(el.innerText?.trim()||el.querySelector('img,video,audio'))
     });
     if(pane)break
   }
   const clean=s=>s.replace(/[\u2066-\u2069\u200e\u200f]/g,'').trim();
   const key=s=>compact(clean(s)).replace(/^(?:(?:正在运行|已完成|Running|Completed)[：:])+/gi,'');
   let lastGroup;
   for(const b of buttons.slice(0,240)){
     if(pane?.contains(b))continue;
     const label=clean(b.innerText);
     if(!label)continue;
     let group='';
     for(let n=b.parentElement;n&&n!==dialog&&n.getBoundingClientRect().width<=rect.width+50;n=n.parentElement){
       const prev=n.previousElementSibling;
       const heading=prev&&!prev.querySelector('button')?clean(prev.innerText||''):'';
       if(/^(子智能体|Subagent)\s*\d+$/i.test(heading)){group=heading;break}
     }
     if(group&&group!==lastGroup){steps.push(group);lastGroup=group}
     rows.push({b,label,index:steps.length});
     steps.push(label)
   }
   out.steps=steps;
   // The native activity footer is a sibling of the last step wrapper in
   // each group. Keep it out of the button indices used for detail/media reads.
   out.generating={};
   if(!state||/^(进行中|In progress)$/i.test(state)){
     for(const {b,index} of rows){
       const footer=b.parentElement.nextElementSibling;
       if(!footer?.matches('div.items-start')||footer.querySelector('button,[role=button]'))continue;
       const text=footer.querySelector('span.text-footnote');
       if(!text?.getClientRects().length||text.closest('[hidden],[aria-hidden=true]')||
          getComputedStyle(text).visibility!=='visible')continue;
       const label=clean(text.innerText);
       if(/^(正在生成|Generating)(?:\.{3}|…)?$/i.test(label))out.generating[index]=label
     }
   }
   if(pane){
     const heading=clean(pane.innerText.split('\n').find(s=>s.trim())||'');
     const marked=rows.find(({b})=>b.matches('[aria-selected=true],[aria-pressed=true],[data-state=active],[aria-current=step]')||
       b.classList.contains('dark:bg-bg-primary')||b.classList.contains('bg-[var(--ai-gray-150)]'));
     const summary=/^(摘要|Summary)$/i.test(heading);
     const matches=rows.filter(({label})=>summary?/^(已完成|未完成|Completed|Done|Failed)$/i.test(label):key(label)===key(heading));
     const selected=matches.includes(marked)?marked:matches.length===1?matches[0]:
       matches.find(({b})=>b.dataset.mvSelected===String(started))||(!summary&&!matches.length?marked:null);
     if(selected){
       const {index,label}=selected;
       // Serialize visible semantics only. Never insert source HTML, link targets
       // or event handlers into the workbench.
       // A file preview is an attachment, not another paragraph of the summary.
       const documents=[],cards=new Set();
       const thread=location.pathname.match(/^\/thread\/([\w-]+)$/)?.[1];
       if(thread)for(const el of pane.querySelectorAll('[data-testid^="hatch-chat-file-card-"]')){
         if(!el.getClientRects().length||el.closest('[hidden],[aria-hidden=true]')||
            getComputedStyle(el).visibility!=='visible'||documents.length>=6)continue;
         const card=el.dataset.testid;
         const hex=card.match(/^hatch-chat-file-card-((?:[\da-f]{2}){1,2048})$/i)?.[1];
         if(!hex)continue;
         const name=new TextDecoder().decode(Uint8Array.from(hex.match(/../g),x=>parseInt(x,16))).split('/').pop();
         if(!/\.m(?:d|arkdown)$/i.test(name))continue;
         const lines=[];
         for(const part of el.querySelectorAll('h1,h2,h3,p:not(td p,th p),tr,li,pre')){
           if(lines.length>=20)break;
           if(part.tagName==='TR'){
             lines.push('| '+[...part.cells].map(cell=>cell.innerText.replaceAll('|','\\|')).join(' | ')+' |');
             if(part.querySelector('th'))lines.push('|'+ '---|'.repeat(part.cells.length))
           }else lines.push((/^H/.test(part.tagName)?'#'.repeat(+part.tagName[1])+' ':'')+part.innerText)
         }
         documents.push({name,origin:{thread,card,task:title},preview:lines.join('\n').slice(0,1800)});
         cards.add(el)
       }
       const render=n=>{
         if(cards.has(n))return '';
         if(n.nodeType===3)return n.data.replace(/\s+/g,' ');
         if(n.nodeType!==1||n.matches('script,style,button,svg,img,video,audio,[hidden],[aria-hidden=true]')||
            getComputedStyle(n).display==='none'||getComputedStyle(n).visibility==='hidden')return '';
         if(n.tagName==='BR')return '\n';
         if(n.tagName==='PRE'){
           const code=n.querySelector('code')||n;
           const lang=code.className.match?.(/language-([\w.+-]+)/)?.[1]||n.dataset.language||'';
           return '\n\x60\x60\x60'+lang+'\n'+code.innerText.trimEnd()+'\n\x60\x60\x60\n'
         }
         if(n.tagName==='CODE')return '\x60'+n.innerText.trim()+'\x60';
         if(n.matches('b,strong'))return '**'+n.innerText.trim()+'**';
         const content=[...n.childNodes].map(render).join('');
         if(!content.trim())return content;
         if(n.tagName==='LI')return '\n'+(n.parentElement.tagName==='OL'?(1+[...n.parentElement.children].indexOf(n))+'. ':'- ')+content.trim()+'\n';
         if(n.matches('p,h1,h2,h3,h4,h5,div,section,article,ul,ol,blockquote'))return '\n'+content.trim()+'\n';
         return content
       };
       let body=render(pane).trim();
       const line=body.split('\n')[0];
       if(heading&&compact(line.replace(/\*\*|\x60/g,''))===compact(heading))body=body.slice(line.length).trim();
       const media=[];
       const videoPane=/视频|video|\.(mp4|mov|webm)\b/i.test(label+' '+body);
       for(const el of pane.querySelectorAll('img,video,audio')){
         // A document's glyph and preview belong to its card, not the gallery.
         if(el.closest('[data-testid^="hatch-chat-file-card-"]'))continue;
         if(!el.getClientRects().length||getComputedStyle(el).visibility==='hidden'||el.closest('[aria-hidden=true],[hidden]'))continue;
         const src=el.currentSrc||el.src||el.querySelector('source')?.src;
         if(!src||src.length>2_000_000||media.some(a=>a.src===src))continue;
         const kind=el.tagName==='IMG'?'image':el.tagName.toLowerCase();
         if(kind==='image'&&el.naturalWidth&&el.naturalWidth<60&&el.naturalHeight<60)continue;
         const box=el.closest('button,[role=button]');
         const poster=kind==='image'&&!!box&&videoPane&&
           !!(box.querySelector('svg,[data-testid*=play]')||/播放|play/i.test(box.ariaLabel||''));
         const original=kind==='image'&&!poster&&!!box&&(box.dataset.pelClick==='chat_media_click'||
           box.matches('button.hatch-chat-groupable-bubble')&&/^(打开.{0,8}图|open .{0,20}image)/i.test(box.ariaLabel||''));
         media.push({kind,src,poster,original,name:(el.alt||'').slice(0,160)});
         if(media.length>=24)break
       }
       if(body||media.length||documents.length||summary){
         out.detail={index,label,body:body.slice(0,32000)};
         if(heading&&heading!==label&&heading.length<=540)out.detail.heading=heading;
         if(media.length)out.detail._media=media;
         if(documents.length)out.detail.documents=documents;
         // A named Muse play button initially contains only a poster.
         // Only activate inline playback for the exact file in this step.
         // Never click a link, approval, or an unrelated result in a summary.
         const videoStep=videoPane&&!summary&&/\.(mp4|webm|mov)\b/i.test(body)&&/生成|制作|拼接|合成|导出|视频|video|render|export/i.test(label);
         const ticket=JSON.stringify([started,index,label]);
         const row=selected.b;
         if(videoStep&&!media.some(m=>m.kind==='video')){
           if(row.dataset.mvWait!==ticket){
             row.dataset.mvWait=ticket;row.dataset.mvUntil=String(Date.now()+2400)
           }
           const inline=[...pane.querySelectorAll('button.hatch-chat-groupable-bubble[aria-label]')].find(b=>{
             const name=b.ariaLabel.match(/^(?:播放视频|play video)\s*([^\r\n/\\]+\.(?:mp4|webm|mov))$/i)?.[1];
             return name&&body.includes(name)&&b.querySelector('img')&&b.getClientRects().length&&
               !b.closest('a,form,[hidden],[aria-hidden=true],[inert],[aria-disabled=true]')&&!b.disabled
           });
           if(inline&&row.dataset.mvPlay!==ticket){
             row.dataset.mvPlay=ticket;row.dataset.mvUntil=String(Date.now()+18000);
             const mute=()=>{for(const v of pane.querySelectorAll('video')){v.muted=true;v.pause()}};
             const observer=new MutationObserver(mute);
             observer.observe(pane,{childList:true,subtree:true});
             setTimeout(()=>observer.disconnect(),18000);
             inline.click();mute()
           }
           if(Date.now()<Number(row.dataset.mvUntil)){
             out._pending=true;out._waitingVideo=row.dataset.mvPlay===ticket;return out
           }
         }
         const hold=ticket+'-'+Number(media.length>0);
         if(row.dataset.mvHeld!==hold&&(media.length||seen[index]!==label&&
            (summary||/关键帧|\.(jpg|png|wav|mp4)\b/.test(label)))){
           row.dataset.mvHeld=hold;out._pending=true;return out
         }
         if(media.some(m=>m.kind==='video')&&(reading===index||row.dataset.mvVideo!==ticket)){
           row.dataset.mvVideo=ticket;
           out._pending=true;return out
         }
         seen[index]=label
       }
     }
     const priority=s=>/失败|未通过|被拒|拦截|error|fail|reject|blocked/i.test(s)?-1:/^(已完成|摘要|Done|Completed|Summary)$/i.test(s)?0:/\.(jpg|png|mp4|wav)\b|生成.*视频|generat.*video|关键帧|转录/i.test(s)?1:/^(已开始|Started)$/i.test(s)?3:2;
     const next=rows.filter(({b,label,index})=>b.getBoundingClientRect().left<pane.getBoundingClientRect().left&&
        !b.disabled&&!b.querySelector('a,input')&&!/^(正在生成[…\.]*|Generating\.*)$/i.test(label)&&
        seen[index]!==label&&b.dataset.mvTried!==started+label).sort((a,b)=>priority(a.label)-priority(b.label))[0];
     if(next){
       for(const {b} of rows)delete b.dataset.mvSelected;
       next.b.dataset.mvSelected=String(started);next.b.dataset.mvTried=started+next.label;
       out._pending=true;
       next.b.click()
     }
   }
   return out
 }
 if(!surface||dialog||!canOpen)return out;
 const candidates=[...surface.querySelectorAll('button.items-start')].filter(b=>b.innerText.trim());
 const now=new Date(),min=now.getHours()*60+now.getMinutes();
 const clean=s=>s.toLowerCase().replace(/[\s\p{P}]/gu,'');
 const queries=[prompt,title].filter(Boolean).flatMap(s=>s.split('\n')).map(clean).filter(s=>s.length>=3);
 for(const b of candidates.slice(0,4)){
    const parts=b.innerText.split('\n').map(s=>s.trim()).filter(Boolean);
    const stamp=parts.at(-1)?.match(/^(\d\d?):(\d\d)$/);
    if(!stamp||parts.length<2)continue;
    const ago=(min-(+stamp[1]*60+Number(stamp[2]))+1440)%1440;
    if(ago>Math.floor(Date.now()/60000)-Math.floor(started/60000))continue;
    const body=clean(parts.slice(0,-1).join(' '));
    let match=false;
    for(let i=0;i<body.length-2;i++){
      const token=body.slice(i,i+3);
      if(queries.some(q=>q.includes(token))&&!/^(文件附|生成一|可下载|ark|mar|dow|own|kdo|rkd|文档文|的文件|的语音)$/.test(token)){match=true;break}
    }
    if(!match||canOpen==='resume'&&parts[0]!==title)continue;
    out.title=parts[0];out.description=parts.slice(1,-1).join(' ');
    b.click();out.open=true;
    break
 }
 return out
})"""


# Limit final reply images to the same ordered user messages as the video.
# Ignore uploaded references, sidebar thumbnails and the active media viewer.
IMAGE_SELECTOR = '[data-testid^="hatch-chat-attachment-presentation-image"] img,img[data-testid^="hatch-chat-attachment-presentation-image"]'
REPLY_IMAGES = r"""(keys=>{
 const users=__USERS__(keys);
 if(!users?.length)return [];
 const images=document.querySelectorAll(__REPLY_IMAGES__);
 const outside='aside,nav,form,[hidden],[role=dialog],dialog,[aria-hidden=true],[data-testid^=hatch-status-panel]';
 const owned='[data-message-author-role=user],[class*=chat-user-bubble],[class*=hatch-user-bubble-bg]';
 const out=[];
 // One presentation can contain a whole gallery, or a single picture.
 for(const img of images){
   if(!(users[0].compareDocumentPosition(img)&4)||users.some(u=>u.contains(img))||img.closest(outside)||img.closest(owned)||
       img.closest('[class~="group/msg"]')?.querySelector(owned))continue;
   const src=img?.currentSrc||img?.src;
   if(!src||!img.getClientRects().length||src.length>2000000||out.some(a=>a.src===src)||
       (img.naturalWidth&&img.naturalWidth<60&&img.naturalHeight<60))continue;
   const original=!!img.closest('button,[role=button],[data-message-role=assistant]')||src.startsWith('blob:');
   out.push({kind:'image',src,original,name:(img.alt||'').slice(0,160)});
   if(out.length===24)break
 }
 return out
})""".replace('__USERS__',TURN_USERS).replace('__REPLY_IMAGES__',json.dumps(IMAGE_SELECTOR))


# Read only sources already mounted by the matched task. Limit reads in the
# browser as well as Python. Never return a signed URL or source HTML to a client.
TASK_BYTES = r"""(async(items,limit,reply)=>{
 const mounted=reply?__REPLY_IMAGES__:
   '[role=dialog] :is(img,video,audio),dialog[open] :is(img,video,audio)';
 const result=[],controller=new AbortController(),timer=setTimeout(()=>controller.abort(),1800);
 try{
   for(const [id,src] of items){
     try{
       const u=new URL(src,location.href);
       if(!(u.protocol==='blob:'&&u.origin===location.origin||u.protocol==='data:'||
         u.protocol==='https:'&&u.origin===location.origin))continue;
       if(![...document.querySelectorAll(mounted)]
            .some(el=>(el.currentSrc||el.src||el.querySelector('source')?.src)===src))continue;
       const res=await fetch(src,{signal:controller.signal,redirect:'error'});
       if(!res.ok||Number(res.headers.get('content-length'))>limit)continue;
       const reader=res.body.getReader(),parts=[];
       let size=0;
       while(true){
         const {value,done}=await reader.read();
         if(done)break;
         size+=value.length;
         if(size>limit){await reader.cancel();break}
         parts.push(value)
       }
       if(!size||size>limit)continue;
       const encoded=await new Promise((ok,no)=>{
         const f=new FileReader();f.onload=()=>ok(f.result.split(',')[1]);f.onerror=no;
         f.readAsDataURL(new Blob(parts))
       });
       result.push([id,encoded]);limit-=size
     }catch{}
   }
 }finally{clearTimeout(timer)}
 return result
})""".replace('__REPLY_IMAGES__',json.dumps(IMAGE_SELECTOR))


# The chat card, the lightbox backdrop and adjacent gallery entries are all
# previews. Read the active canvas only, while this card still owns the viewer.
ORIGINAL_IMAGE = r"""(async(src,limit,wait,step)=>{
 const current=el=>el.currentSrc||el.src;
 const visible=el=>el.getClientRects().length&&!el.closest('[hidden],[aria-hidden=true]');
 const close='button[data-pel-click="media_close"]';
 const selector=step?'[role=dialog] img,dialog[open] img':__IMAGES__;
 const cards=[...document.querySelectorAll(selector)].filter(el=>visible(el)&&current(el)===src&&
   !el.closest('aside,nav,form,[data-message-role=user],[data-message-author-role=user],[class*=chat-user-bubble],[class*=hatch-user-bubble-bg]'));
 if(cards.length!==1||document.querySelector(close))return null;
 const card=cards[0],open=card.closest('button,[role=button]');
 if(!open||open.disabled||open.ariaDisabled==='true'||!card.naturalWidth||
    open.closest('a,form')||open.dataset.pelClick&&open.dataset.pelClick!=='chat_media_click')return null;
 const stale=new Set(document.querySelectorAll('[role=dialog],dialog[open]'));
 const sleep=()=>new Promise(ok=>setTimeout(ok,80));
 const path=location.pathname,end=performance.now()+wait;
 let viewer,button;
 try{
   open.click();
   while(performance.now()<end){
     await sleep();
     if(location.pathname!==path)return null;
     if(!viewer){
       button=document.querySelector(close);
       if(!button)continue;
       viewer=button.closest('[role=dialog],dialog[open]');
       if(!viewer||stale.has(viewer))return null;
     }
     if(!viewer.isConnected||!card.isConnected||current(card)!==src)return null;
     // Task-step lightboxes have a single foreground layer and no edit toolbar.
     const canvas=step?':scope > .relative > img':'[data-pel-click=media_edit_action] img';
     const active=[...viewer.querySelectorAll(canvas)]
       .filter(im=>visible(im)&&!im.closest('button,[role=button]'));
     if(active.length!==1)continue;
     const im=active[0],source=current(im),w=im.naturalWidth,h=im.naturalHeight;
     if(!im.complete||!source||source===src||!w||!h||w<card.naturalWidth||h<card.naturalHeight)continue;
     if(card.alt&&im.alt&&card.alt!==im.alt)return null;
     const data=await __BYTES__([[0,source]],limit,false);
     if(data.length&&viewer.contains(im)&&current(im)===source&&location.pathname===path&&
        card.isConnected&&current(card)===src)return [data[0][1],w,h];
     return null
   }
   return null
 }finally{
   if(viewer&&!stale.has(viewer)&&viewer.contains(button)&&button.isConnected){
     button.click();
     for(let i=0;i<10&&viewer.isConnected;i++)await sleep()
   }
 }
})""".replace('__IMAGES__',json.dumps(IMAGE_SELECTOR)).replace('__BYTES__',TASK_BYTES)


def original_image(page,src,limit=24*1024*1024,*,step=False,wait=12000):
    args=json.dumps([src,limit,wait,step])
    result=page.js(ORIGINAL_IMAGE+'(...'+args+')',await_promise=True,timeout=wait/1000+5)
    if not isinstance(result,list) or len(result)!=3 or len(result[0])>limit*4//3+4:
        raise ValueError('Muse 原图尚未就绪')
    return result


# Do not put an entire movie in one CDP frame (or in a chat event).
# Range reads use only a blob mounted in the matched official dialog.
TASK_VIDEO = r"""(async(src,offset,limit)=>{
 const url=new URL(src,location.href);
 if(url.protocol!=='blob:'||url.origin!==location.origin)return null;
 const v=[...document.querySelectorAll('[role=dialog] video,dialog[open] video')]
   .find(v=>v.getClientRects().length&&(v.currentSrc||v.src||v.querySelector('source')?.src)===src);
 if(!v)return null;
 const end=offset+2097152-1;
 const res=await fetch(src,{headers:{Range:'bytes='+offset+'-'+end}});
 const range=res.headers.get('Content-Range')?.match(/^bytes (\d+)-(\d+)\/(\d+)$/);
 if(!range||res.status!==206||Number(range[1])!==offset||Number(range[2])>end||Number(range[3])>limit)return null;
 const blob=await res.blob();
 if(!blob.size||blob.size!==Number(range[2])-offset+1)return null;
 const data=await new Promise((ok,no)=>{
   const reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=no;reader.readAsDataURL(blob)
 });
 return [Number(range[3]),data]
})"""


def task_extension(data,kind):
    if kind=='image':
        if data.startswith(b'\x89PNG\r\n\x1a\n'):return 'png'
        if data.startswith(b'\xff\xd8\xff'):return 'jpg'
        if data.startswith((b'GIF87a',b'GIF89a')):return 'gif'
        if data[:4]==b'RIFF' and data[8:12]==b'WEBP':return 'webp'
        if data[4:12] in (b'ftypavif',b'ftypavis'):return 'avif'
    if kind=='audio':
        return audio_type(data)[0]
    if kind=='video':
        if data[4:8]==b'ftyp':return 'mp4'
        if data.startswith(b'\x1aE\xdf\xa3'):return 'webm'
    raise ValueError('unknown task media')


_library_lock=threading.Lock()


def publish_chat_image(media_dir, account, thread, asset):
    """Publish a verified chat original without moving the chat attachment."""
    import hashlib
    import os
    import tempfile
    if not account or not thread or thread=='new' or asset.get('poster') or asset.get('kind')!='image':
        return
    match=re.fullmatch(r'/studio-task-media/([a-f0-9]{40}\.(?:jpg|webp|png|gif|avif))',asset.get('url',''))
    if not match:return
    root=Path(media_dir)
    source=root/'task-previews'/match[1]
    index=source.parent/'published'
    for folder in (source.parent,index):
        if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():
            raise OSError('Invalid preview directory')
    if source.is_symlink() or not source.is_file():
        raise OSError('Missing chat original')
    size=source.stat().st_size
    if not 0<size<=24*1024*1024 or size!=asset.get('bytes'):
        raise ValueError('Invalid chat image length')
    data=source.read_bytes()
    if len(data)!=size or '.'+task_extension(data,'image')!=source.suffix:
        raise ValueError('Invalid chat image format')
    # Re-opening the same thread can assign a new blob URL and cache name.
    # The receipt survives a library deletion, so replay cannot undo it.
    identity=hashlib.sha256(json.dumps([account,thread]).encode())
    identity.update(data)
    digest=identity.hexdigest()
    target=root/(digest[:32]+source.suffix)
    receipt=index/digest
    with _library_lock:
        index.mkdir(exist_ok=True)
        if receipt.exists():
            return target if target.is_file() else None
        if target.is_symlink():raise OSError('Invalid library path')
        if target.exists():
            if target.read_bytes()!=data:raise OSError('Library name collision')
        else:
            # The library scanner lists every regular file at the root.
            # Stage below it so a partial write never appears as a work.
            handle=tempfile.NamedTemporaryFile(dir=index,delete=False)
            stage=Path(handle.name)
            try:
                with handle:
                    if handle.write(data)!=size:raise OSError('Incomplete library image')
                stamp=source.stat().st_mtime_ns
                os.utime(stage,ns=(stamp,stamp))
                os.replace(stage,target)
            finally:
                stage.unlink(missing_ok=True)
        receipt.touch()
        return target


class TaskMedia:
    """Per-turn deduplication; keep payload bytes out of SSE and task JSON."""
    _prune_lock=threading.Lock()
    _next_prune={}

    def __init__(self):
        self.sources={}
        self.reply_pending=False
        self.reply_sources=[]
        self.published=set()
        self.library_pending=False
        self.retry_after={}
        # Reserve a separate allowance for the final gallery. A long task's
        # intermediate frames must not consume the final delivery budget.
        self.reply_remaining=72*1024*1024
        self.attempts={}
        self.files={}
        self.remaining=72*1024*1024
        self.video_remaining=384*1024*1024
        self.transfer=None
        self.loading=False
        self.reading=None

    def video_chunk(self,engine,src,key):
        import hashlib
        import secrets
        if self.transfer is None or self.transfer[0]!=key:
            self.transfer=(key,bytearray(),None)
        _,data,total=self.transfer
        limit=min(96*1024*1024,self.video_remaining)
        try:
            size,part=engine.page.js(TASK_VIDEO+'(...'+json.dumps([src,len(data),limit])+')',
                                     await_promise=True,timeout=3)
            if not 0<size<=limit or total not in (None,size) or len(part)>2800000:raise ValueError()
            chunk=base64.b64decode(part,validate=True)
            if not chunk or len(data)+len(chunk)>size:raise ValueError()
            data.extend(chunk)
            if len(data)<size:
                self.transfer=(key,data,size)
                return
            ext=task_extension(data,'video')
            digest=('video',hashlib.sha256(data).digest())
            if digest not in self.files:
                folder=Path(engine.cfg.media_dir)/'task-previews'
                folder.mkdir(exist_ok=True)
                if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():raise ValueError()
                if not self.files:self.prune(folder,getattr(engine.cfg,'media_retention_days',0))
                path=folder/(secrets.token_hex(20)+'.'+ext)
                with path.open('xb') as out:
                    try:
                        if out.write(data)!=size:raise OSError()
                        out.flush()
                    except OSError:
                        out.close()
                        path.unlink(missing_ok=True)
                        raise
                self.files[digest]=dict(url='/studio-task-media/'+path.name,kind='video',bytes=size)
                self.video_remaining-=size
            self.sources[key]=self.files[digest]
        except Exception:
            self.attempts[key]=self.attempts.get(key,0)+1
            # Retry the same offset once. Never publish a partial transfer.
            if self.attempts[key]<2:return
        self.transfer=None

    def from_reply(self,engine,keys,*,library_thread=None):
        self.reply_pending=False
        self.reply_sources=[]
        self.library_pending=False
        if not keys or not keys[0]:return []
        try:
            items=engine.page.js(REPLY_IMAGES+'('+json.dumps(keys)+')',timeout=2)
            if isinstance(items,list) and items:
                self.reply_sources=[item['src'] for item in items]
                assets=self.read(engine,items,reply=True)
                if library_thread:
                    for item,asset in zip(items,assets):
                        if not item.get('original') or asset.get('poster'):continue
                        owner=engine.current_acc_id
                        key=(owner,library_thread,asset['url'])
                        if key in self.published:continue
                        try:
                            publish_chat_image(engine.cfg.media_dir,owner,library_thread,asset)
                            self.published.add(key)
                        except (OSError,ValueError):
                            # Preserve the chat attachment and retry on the next inbox scan.
                            self.library_pending=True
                return assets
        except Exception:
            pass
        return []

    def read(self,engine,items,reply=False):
        import hashlib
        import secrets
        pending=[]
        originals=[]
        requested=set()
        def source_key(item):
            # A step may already have cached the same blob as a poster.
            return ('original' if item.get('original') else item['kind'],hashlib.sha256(item['src'].encode()).digest())
        self.loading=False
        for i,item in enumerate(items):
            src=item['src']
            if len(src)>2_000_000:continue
            key=source_key(item)
            if item.get('original'):
                if (not self.sources.get(key) and key not in requested and
                        time.monotonic()>=self.retry_after.get(key,0)):
                    originals.append((i,src))
                    requested.add(key)
                continue
            if (key not in requested and not self.sources.get(key) and self.attempts.get(key,0)<2
                    and (key in self.sources or len(self.sources)<96)):
                requested.add(key)
                if item['kind']=='video' and src.startswith('blob:') and not reply:
                    if not self.loading:
                        self.sources[key]=None
                        self.video_chunk(engine,src,key)
                    if not self.sources.get(key) and self.attempts.get(key,0)<2:self.loading=True
                    continue
                pending.append((i,src))
                self.attempts[key]=self.attempts.get(key,0)+1
                self.sources[key]=None
        remaining=self.reply_remaining if reply else self.remaining
        if (pending or originals) and remaining:
            try:
                limit=min(24*1024*1024,remaining)
                batch=engine.page.js(TASK_BYTES+'(...'+json.dumps([pending,limit,reply])+')',
                                     await_promise=True,timeout=3) if pending else []
                # Stream a single response at a time. Never read the thumbnail
                # on viewer failure or treat a partial gallery as acknowledged.
                def payloads():
                    yield from batch or []
                    for index,src in originals:
                        available=self.reply_remaining if reply else self.remaining
                        if available<=0:break
                        try:
                            encoded,_,_=original_image(engine.page,src,min(24*1024*1024,available),step=not reply)
                            yield index,encoded
                        except Exception:
                            self.retry_after[source_key(items[index])]=time.monotonic()+3
                            if reply:break
                for i,encoded in payloads():
                    limit=min(24*1024*1024,self.reply_remaining if reply else self.remaining)
                    if not isinstance(i,int) or not 0<=i<len(items) or len(encoded)>limit*4//3+4:continue
                    item=items[i]
                    kind=item['kind']
                    try:
                        data=base64.b64decode(encoded,validate=True)
                        if not data or len(data)>limit:continue
                        ext=task_extension(data,kind)
                        digest=(kind,hashlib.sha256(data).digest())
                        if digest not in self.files:
                            folder=Path(engine.cfg.media_dir)/'task-previews'
                            folder.mkdir(exist_ok=True)
                            if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():continue
                            if not self.files:
                                self.prune(folder,getattr(engine.cfg,'media_retention_days',0))
                            name=secrets.token_hex(20)+'.'+ext
                            path=folder/name
                            try:
                                with path.open('xb') as f:
                                    if f.write(data)!=len(data):raise OSError('incomplete preview write')
                            except FileExistsError:
                                continue
                            except OSError:
                                path.unlink(missing_ok=True)
                                continue
                            self.files[digest]=dict(url='/studio-task-media/'+name,kind=kind,bytes=len(data))
                            if reply:self.reply_remaining-=len(data)
                            else:self.remaining-=len(data)
                        self.sources[source_key(item)]=self.files[digest]
                        self.retry_after.pop(source_key(item),None)
                    except (ValueError,OSError):continue
            except Exception:
                # A provisional thumbnail must never prevent the final file.
                pass
        found=[]
        for item in items:
            if len(item['src'])>2_000_000:continue
            asset=self.sources.get(source_key(item))
            if reply and not asset:
                self.reply_pending=True
                break
            if asset:
                found.append(dict(asset,name=item.get('name',''),poster=bool(item.get('poster'))))
        return found

    @classmethod
    def prune(cls,folder,days):
        if not days or days<=0:return
        # Reserve one sweep per directory and retention setting. Workers
        # saving unrelated previews never wait for the directory walk.
        key=(folder,days)
        with cls._prune_lock:
            now=time.monotonic()
            if cls._next_prune.get(key,0)>now:return
            cls._next_prune={k:v for k,v in cls._next_prune.items() if v>now}
            cls._next_prune[key]=now+3600
        cutoff=time.time()-days*86400
        try:
            for path in folder.iterdir():
                try:
                    if TASK_NAME.fullmatch(path.name) and path.is_file() and path.stat().st_mtime<cutoff:
                        path.unlink()
                except OSError:pass
        except OSError:
            with cls._prune_lock:
                cls._next_prune.pop(key,None)


TASK_NAME=re.compile(r'[a-f0-9]{40}\.(?:jpg|png|webp|gif|avif|mp4|webm|wav|ogg|m4a|mp3)')


class Monitor:
    def __init__(self, engine, prompt):
        self.engine=engine
        self.prompt=prompt[-500:].split('当前要求（优先）：')[-1]
        self.supplements=[]
        self.started=int(time.time()*1000)
        self.next=0
        self.open=False
        self.panel_ready=False
        self.last={}
        self.details={}
        self.pending=False
        self.waiting_video=False
        self.media=TaskMedia()
        self.history=[]
        self.revisit=0
        self.last_change=0

    def finish_sample(self,stop=None):
        # The last generation update often inserts several file steps at once.
        # Give the matched panel a short, bounded chance to mount those panes.
        if stop and stop.is_set():return
        end=time.monotonic()+2.4
        change=self.sample(final=True) or {}
        if not self.open:return change
        for _ in range(64):
            now=time.monotonic()
            if now>=end and (not self.waiting_video and self.media.reading is None or now>=end+22):break
            if stop:
                if stop.wait(.125):break
            else:time.sleep(.125)
            more=self.sample(final=True)
            if more:change.update(more)
            # A newly opened official dialog can first render an empty shell.
            # No delta during that mount does not mean the prior state is final.
            if self.panel_ready and not self.pending and not more:break
        return change

    def align(self,steps):
        # A subagent can shift down as new main steps are inserted above it.
        # Use section + label + occurrence, never just the prior array offset.
        def keys(labels):
            section=''
            repeats={}
            for label in labels:
                if re.fullmatch(r'(子智能体|Subagent)\s*\d+',label,re.I):section=label
                pair=(section,label)
                repeats[pair]=repeats.get(pair,0)+1
                yield pair,repeats[pair]
        old={key:self.details[i] for i,key in enumerate(keys(self.last.get('steps',[])))
             if i in self.details and self.details[i]['label']==key[0][1]}
        self.details={i:dict(old[key],index=i) for i,key in enumerate(keys(steps)) if key in old}
        if self.media.reading is not None:
            self.media.reading=next((i for i,key in enumerate(keys(steps))
                                     if key in old and old[key]['index']==self.media.reading),None)

    def sample(self, final=False):
        now=time.monotonic()
        if now<self.next and not final:
            return
        self.next=now+.7
        self.panel_ready=False
        try:
            page=self.engine.page
            if not page:
                return
            query='\n'.join([self.prompt,*self.supplements])
            args=json.dumps([query,self.started,self.open,self.last.get('title',''),
                             {i:v['label'] for i,v in self.details.items() if i!=self.media.reading},
                             ('resume' if self.last.get('title') else False) if final else now>=self.revisit,self.media.reading])
            info=page.js(STATUS+'(...'+args+')',timeout=3)
            if not isinstance(info,dict):
                return
            if info.pop('_closed',False) and not final:self.open=False
            self.panel_ready=bool((info.get('steps') or info.get('schedule')) and info.get('task_state'))
            if info.get('steps') or info.get('open') and self.last.get('title')!=info.get('title'):
                self.last.pop('schedule',None)
            if info.get('schedule') and self.last.get('steps'):
                self.details.clear()
                self.last.pop('steps',None)
                self.last.pop('details',None)
                info.update(details=[],generating={})
            if info.pop('open',False):
                if self.last.get('title')!=info.get('title'):
                    if self.last.get('steps'):
                        self.history.append({k:self.last[k] for k in ('title','description','steps','details') if k in self.last})
                        # A supplement can create a new, linked native task. Keep the earlier
                        # steps for this turn, without sending them back to Muse.
                        self.history=self.history[-8:]
                        info['history']=self.history
                        info['reset']=True
                    self.details.clear()
                    self.media.reading=None
                    self.media.transfer=None
                    self.last.pop('task_state',None)
                    self.last.pop('steps',None)
                    self.last.pop('details',None)
                self.open=True
                self.last_change=now
                self.next=now+.45
            self.pending=info.pop('_pending',False)
            self.waiting_video=info.pop('_waitingVideo',False)
            if info.get('steps') and self.last.get('steps')!=info['steps']:
                self.align(info['steps'])
                info['details']=list(self.details.values())
            detail=info.pop('detail',None)
            if detail:
                sources=detail.pop('_media',[])
                if not sources:self.media.reading=None
                if sources:
                    assets=self.media.read(self.engine,sources)
                    self.media.reading=detail['index'] if self.media.loading else None
                    if self.media.loading:self.next=now+.1
                    if assets:detail['assets']=assets
                index=detail['index']
                prev=self.details.get(index)
                # Inline playback adds an accessibility duration after the
                # official description. Do not overwrite it with player UI.
                if prev and prev['label']==detail['label'] and prev.get('body') and detail.get('body','').startswith(prev['body']):
                    extra=detail['body'][len(prev['body']):].strip()
                    if re.fullmatch(r'(视频时长|Video duration)\s*[:：]\s*[\d:]+',extra,re.I):
                        detail['body']=prev['body']
                if prev and prev['label']==detail['label'] and prev.get('assets') and not detail.get('assets'):
                    detail['assets']=prev['assets']
                if not detail.get('body') and prev:detail['body']=prev.get('body','')
                for doc in detail.get('documents',[]):
                    doc['origin']['account']=self.engine.current_acc_id
                if prev and prev.get('documents') and not detail.get('documents'):
                    detail['documents']=prev['documents']
                if detail.get('body') or detail.get('assets') or detail.get('documents'):
                    # Bound repeated SSE snapshots on large, verbose tasks.
                    used=sum(len(d.get('body','')) for i,d in self.details.items() if i!=index)
                    # Reserve space for late tool failures on very long timelines.
                    limit=272000 if re.search('失败|未通过|被拒|拦截|error|fail|reject|blocked',detail['label'],re.I) else 240000
                    detail['body']=detail.get('body','')[:max(0,limit-used)]
                    self.details[index]=detail
                    info['details']=list(self.details.values())
            reset=info.pop('reset',False)
            fresh={k:v for k,v in info.items() if (v or k=='details') and self.last.get(k)!=v}
            # Propagate disappearance even when the buttons have not changed.
            if 'generating' in info and not info['generating'] and self.last.get('generating'):
                fresh['generating']={}
            # An idle avatar clears the previous action even while the media
            # worker is still waiting for a playable file.
            if 'status' in info and not info['status'] and self.last.get('status'):
                fresh['status']=''
            if reset:
                fresh.update(steps=[],details=[],generating={},description=info.get('description',''))
            self.last.update(fresh)
            if self.open and not final:
                if 'steps' in fresh or 'details' in fresh:
                    self.last_change=now
                elif not self.pending and now-self.last_change>2.5:
                    # Don't leave a modal between the generation worker and the result viewer.
                    self.finish(False)
                    self.revisit=now+6
            return fresh or None
        except Exception:
            return

    def finish(self, stopped):
        page=self.engine.page
        if not page:
            return
        try:
            if self.open:
                page.js("""document.querySelector('[role=dialog] button[aria-label="关闭"],[role=dialog] button[aria-label="Close" i]')?.click()""",timeout=2)
                self.open=False
            if stopped:
                page.js("""document.querySelector('[data-testid="hatch-composer-stop-button"]')?.click()""",timeout=2)
        except Exception:
            pass


# Muse owns all scheduling and timekeeping. This adapter projects visible controls.
SCHEDULE_CARD = r"""
function scheduleCard(el){
 const box=el.querySelector('section[data-pel-impression=navigation_widget_impression]');
 const action=box?.querySelector('button[data-pel-click=navigation_widget_click]');
 const title=box?.querySelector('h3')?.innerText.trim(), label=action?.innerText.trim();
 const lines=box?[...box.querySelectorAll('p')].map(n=>n.innerText):[];
 if(!title||!action?.getClientRects().length||!lines.length||
    !/^(定时任务|预定任务|排程任務|預定任務|Scheduled task)$/i.test(lines[0]))return null;
 return {kind:'schedule',title,lines,label,disabled:action.disabled||action.ariaDisabled==='true',
   message:box.closest('[data-message-id]')?.dataset.messageId||''}
}
"""

SCHEDULE_READ = r"""
const all=(s,root=document)=>[...root.querySelectorAll(s)].filter(n=>n.getClientRects().length&&
 getComputedStyle(n).visibility!=='hidden'&&!n.closest('[hidden]'));
const rail=all('[data-pel-impression=activity_scheduled_tasks_impression]')[0];
const pel=(key,root)=>all('[data-pel-click="'+key+'"]',root)[0];
const rows=root=>all('[data-pel-click=status_task_context_menu_open] button.items-start',root)
 .map(btn=>({btn,title:btn.querySelector('span[title]')?.innerText.trim(),lines:btn.innerText.trim().split('\n').slice(1)}))
 .filter(r=>r.title);
function listing(){
 if(!rail)return null;
 const heading=rail.querySelector('[data-slot=collapsible-trigger]');
 const more=pel('status_activity_scheduled_tasks_see_all_click',rail);
 return {heading:heading?.innerText.trim(),more:more?.innerText.trim(),
   rows:rows(rail).map(({title,lines})=>({title,lines}))}
}
"""
SCHEDULE_RAIL = "(()=>{"+SCHEDULE_READ+r"""
 if(location.origin!=='https://muse.ai'||!navigator.onLine)return;
 const panel=all('[data-testid=hatch-status-panel-sliding-surface]')[0];
 if(!panel)return;
 const toggle=rail?.querySelector('[data-slot=collapsible-trigger][aria-expanded=false]');
 if(toggle){toggle.click();return}
 return listing()||{}
})()"""

# A capability represents a concrete mounted Muse control, never a selector,
# an ordinal supplied by the client, or a guessed task derived from a prompt.
SCHEDULE_SURFACE = "((arg)=>{"+SCHEDULE_READ+r"""
 if(location.origin!=='https://muse.ai'||!navigator.onLine)return null;
 const last=s=>all(s).filter(n=>!n.closest('[aria-hidden=true],[data-state=closed][role=dialog]')).at(-1);
 const dlg=all('[role=alertdialog],[role=dialog]').filter(n=>n.dataset.state!=='closed').at(-1);
 const top=last('[role=menu]');
 const registry=window.__mvScheduleButtons??=new WeakMap();
 let hit=null;
 function control(el,kind,label=el?.innerText.trim()){
   if(!el)return null;
   const disabled=!!el.disabled||el.ariaDisabled==='true'||el.getAttribute('aria-busy')==='true';
   if(!registry.has(el))registry.set(el,crypto.randomUUID());
   const id=registry.get(el);
   if(!disabled&&id===arg.id&&kind===arg.kind&&label===arg.label)hit=el;
   return {id,kind,label,disabled}
 }
 function view(){
   if(!dlg){
     if(arg.message){
       const cards=all('[data-message-role=assistant] section[data-pel-impression=navigation_widget_impression]')
        .filter(n=>n.closest('[data-message-id]').dataset.messageId===arg.message&&n.querySelector('h3')?.innerText.trim()===arg.title);
       if(cards.length===1)return {entry:control(pel('navigation_widget_click',cards[0]),'open')};
       return null
     }
     if(!rail)return null;
     const matches=rows(rail).filter(r=>r.title===arg.title);
     if(arg.title&&matches.length!==1)return null;
     return {entry:arg.title?control(matches[0].btn,'open'):control(pel('status_activity_scheduled_tasks_see_all_click',rail),'all')}
   }
   const title=dlg.querySelector('[data-slot=dialog-title],h2')?.innerText.trim();
   const detail=dlg.querySelector('[data-pel-impression=scheduled_task_detail_impression]');
   const list=dlg.querySelector('[data-pel-impression=scheduled_tasks_panel_impression]');
   if(list)return {type:'list',title,rows:rows(list).map(r=>({...control(r.btn,'open'),title:r.title,lines:r.lines}))};
   if(detail&&title){
     const action=(key,kind)=>control(pel('status_task_'+key+'_click',dlg),kind);
     const history=pel('status_task_run_history_toggle_click',dlg);
     const toggle=all('[role=switch][aria-checked]',dlg)[0];
     const description=dlg.querySelector('[data-slot=dialog-description]')?.innerText;
     const lines=dlg.innerText.split('\n').map(t=>t.trim()).filter(Boolean);
     const permissions=action('manage_permissions','permissions');
     const end=lines.indexOf(permissions?.label||history?.innerText);
     return {type:'detail',title,badge:lines[0],description,notes:end>1?lines.slice(2,end).filter(s=>s!==description):[],
       toggle:control(toggle,'toggle'),checked:toggle?.ariaChecked==='true',permissions,
       history:control(history,'history'),expanded:history?.ariaExpanded==='true',
       runs:history?.nextElementSibling?.innerText||'',
       records:history?.nextElementSibling?all('span[aria-hidden=true].rounded-full',history.nextElementSibling)
         .map(dot=>({color:getComputedStyle(dot).backgroundColor,label:dot.nextElementSibling?.innerText.replace(/\n/g,' '),
             time:dot.parentElement.lastElementChild.innerText})):[],
       actions:[action('edit','edit'),action('run_now','run'),action('delete','delete')].filter(Boolean)}
   }

   if(arg.permission){
     const headings=all('h2',dlg).slice(1).map(n=>n.innerText.trim());
     if(!headings.length||headings[0]!==arg.permission)return null;
     const cells=all('[data-slot=list-cell]',dlg);
     const back=all('button[aria-label="返回"],button[aria-label="Back"]',dlg)[0];
     const entries=cells.map(el=>{
       if(el.matches('[role=button]'))return control(el,'connector');
       const trigger=el.querySelector('button[aria-haspopup=menu]');
       if(!trigger)return {label:el.innerText};
       return {...control(trigger,'options'),title:el.ariaLabel||el.innerText.split('\n')[0],
         options:top&&top.getAttribute('aria-labelledby')===trigger.id?
          all('[role=menuitem],[role=menuitemradio]',top).map(n=>control(n,'permission')):[]}
     });
     return {type:'permissions',title:headings[0],section:headings[1],entries,
        back:back&&control(back,'back',back.ariaLabel)}
   }
   if(arg.confirm){
     return {type:'confirm',title,body:dlg.innerText,actions:all('button',dlg)
       .filter(n=>/^(确认删除|删除|取消|Delete|Cancel|确认|Confirm)$/i.test(n.innerText.trim()))
       .map(n=>control(n,'confirm'))}
   }
   return null
 }
 const data=view();
 if(!arg.id)return data;
 if(!hit||!hit.isConnected||!data||data.type==='detail'&&
    (data.title!==arg.expected||data.description!==arg.date)||
    hit.closest('[inert],[aria-hidden=true]'))return null;
 if(arg.kind==='options')hit.dispatchEvent(new PointerEvent('pointerdown',{button:0,bubbles:true,pointerType:'mouse'}));
 else hit.click();
 return true
})"""


class ScheduleRequest(BaseModel):
    token: str = Field(min_length=24,max_length=64)
    account: str = Field(min_length=1,max_length=256)
    title: str = Field(default='',max_length=1024)
    message: str = Field(default='',pattern=r'^[a-zA-Z0-9_-]{0,200}$')
    session: str = Field(default='',max_length=64)
    action: str = Field(default='',max_length=64)
    revision: int = Field(default=0,ge=0)


def schedule_controls(view):
    if isinstance(view,dict):
        if view.get('id') and view.get('kind') and not view.get('disabled'):
            yield {k:view[k] for k in ('id','kind','label')}
        for value in view.values():
            yield from schedule_controls(value)
    elif isinstance(view,list):
        for item in view:
            yield from schedule_controls(item)


class SchedulePanel:
    """One private view for explicit interactions. Modals hide chat from the
    accessibility tree, so never put them on the passive delivery page."""
    def __init__(self,api,listener):
        self.api=api
        self.listener=listener
        self.id=secrets.token_urlsafe(24)
        self.jobs=queue.Queue(maxsize=1)
        self.stop=threading.Event()
        self.revision=0
        self.view={}
        self.context={}

    def active(self):
        w=self.listener
        return (not self.stop.is_set() and not w.closed.is_set() and not w.moved and
                time.monotonic()-w.verified_at<12 and self.api.engine.current_acc_id==w.account and
                (self.api.store.get_account(w.account) or {'enabled':False}).get('enabled',True))

    def surface(self,**fields):
        arg=json.dumps({**self.context,**fields})
        return self.api.engine.page.js(SCHEDULE_SURFACE+'('+arg+')',timeout=3)

    def wait(self,read,seconds=6):
        until=time.monotonic()+seconds
        while self.active() and time.monotonic()<until:
            result=read()
            if result:return result
            self.stop.wait(.16)
        raise ValueError()

    def show(self,view):
        if self.view!=view:
            self.revision+=1
            self.view=view
        return dict(session=self.id,revision=self.revision,view=view)

    def open(self,req):
        engine=self.api.engine
        acc=self.api.ACCOUNT_POOL.acquire(account_id=req.account,record_use=False,timeout=4)
        try:
            if acc['id']!=req.account or not acc.get('enabled',True):raise ValueError()
            self.api._bind_account_proxy(acc)
            engine.start()
            engine.ensure_page(acc['cookies'],acc.get('cookies_exp'),account_id=req.account)
        finally:
            self.api.ACCOUNT_POOL.release(acc['id'])
        if not self.active():raise ValueError()
        if req.message:
            path='/'
            if self.listener.thread:
                if not re.fullmatch('[a-zA-Z0-9_-]{1,160}',self.listener.thread):raise ValueError()
                path='/thread/'+self.listener.thread
            engine.page.send('Page.navigate',{'url':'https://muse.ai'+path})
            self.wait(lambda:engine.page.js('location.pathname==='+json.dumps(path),timeout=2),12)
        if not engine._wait_ws_ready(engine.page,timeout=12):raise ValueError()
        self.context=dict(title=req.title,message=req.message)
        entry=self.wait(lambda:(self.surface() or {}).get('entry'),8)
        return self.click(entry)

    def click(self,control):
        page=self.api.engine.page
        current=self.view
        kind=control['kind']
        if not self.active() or self.surface(**control,expected=current.get('title'),
                date=current.get('description')) is not True:raise ValueError()
        self.revision+=1
        if kind=='edit':
            draft=self.wait(lambda:page.js("document.querySelector('textarea')?.value||''",timeout=2))
            return self.show(dict(type='edit',draft=draft))
        if kind=='permissions':
            self.context['permission']=current['title']
            self.context['root']=current['title']
        if kind=='connector':self.context['permission']=control['label'].split('\n')[0]
        if kind=='back':self.context['permission']=self.context['root']
        if kind in ('delete','run'):self.context['confirm']=True
        def read():
            view=self.surface()
            if not isinstance(view,dict) or not view.get('type'):return
            if kind=='open' and view['type']!='detail':return
            if kind=='all' and view['type']!='list':return
            if kind in ('permissions','connector','back') and (view['type']!='permissions' or not view['entries']):return
            if kind in ('toggle','history','options','permission') and view==current:return
            return view
        self.stop.wait(.3)
        if kind in ('run','delete','confirm','back'):
            # Closing a surface is not proof of a successful write.
            result=read()
            if result is None:return self.show(dict(type='closed'))
            return self.show(result)
        return self.show(self.wait(read))

    def handle(self,req):
        if not req.session:return self.open(req)
        if not self.active() or req.session!=self.id:raise ValueError()
        if not req.action:
            view=self.surface()
            if not isinstance(view,dict) or not view.get('type'):return self.show(dict(type='closed'))
            return self.show(view)
        if req.revision!=self.revision:raise ValueError()
        item=next((v for v in schedule_controls(self.view) if v['id']==req.action),None)
        if not item:raise ValueError()
        return self.click(item)

    def run(self):
        try:
            idle=time.monotonic()
            while not self.stop.is_set() and not self.listener.closed.is_set() and time.monotonic()-idle<90:
                try:req,reply=self.jobs.get(timeout=.5)
                except queue.Empty:continue
                try:result=self.handle(req)
                except Exception:
                    reply.put(None)
                    return
                reply.put(result)
                if result['view']['type'] in ('edit','closed'):return
                idle=time.monotonic()
        finally:
            self.stop.set()
            try:self.api.engine.close_current_page()
            finally:self.api._clear_account_proxy()


def install_schedules(api,inboxes):
    lock=threading.Lock()

    @api.app.post('/studio-chat/schedules',include_in_schema=False)
    def schedules(body:ScheduleRequest,_=Depends(api.auth)):
        with lock:
            w=inboxes.get(body.token)
            if (not w or w.account!=body.account or w.closed.is_set() or w.moved or
                    time.monotonic()-w.verified_at>=12):
                raise HTTPException(409,'请重新连接此任务所属的 Muse 账号。')
            panel=getattr(w,'schedule_panel',None)
            if not body.session:
                if body.action:raise HTTPException(400,'请先打开任务。')
                if body.message:
                    cards=((w.snapshot or {}).get('layout') or {}).get('cards') or []
                    if not any(c and c.get('kind')=='schedule' and c.get('message')==body.message
                               and c.get('title')==body.title for c in cards):
                        raise HTTPException(409,'请在原会话中重新打开定时任务。')
                elif w.cursor is not None:
                    rail=w.update.get('schedules') or {}
                    count=sum(r.get('title')==body.title for r in rail.get('rows',[]))
                    if not (count==1 if body.title else rail.get('more')):
                        raise HTTPException(409,'请从「查看所有预定任务」核对目标任务。')
                else:raise HTTPException(409,'请从当前连接的账号打开任务。')
                if panel:panel.stop.set()
                panel=w.schedule_panel=SchedulePanel(api,w)
                threading.Thread(target=panel.run,daemon=True).start()
            elif not panel or body.session!=panel.id or panel.stop.is_set():
                raise HTTPException(409,'任务面板已关闭，请重新打开。')
            if body.action=='close':
                panel.stop.set()
                return {'closed':True}
            reply=queue.Queue()
            try:panel.jobs.put_nowait((body,reply))
            except queue.Full:raise HTTPException(409,'正在核对 Muse 任务。')
        try:result=reply.get(timeout=36)
        except queue.Empty:
            panel.stop.set()
            result=None
        if not result or w.closed.is_set() or w.moved or panel is not w.schedule_panel:
            raise HTTPException(409,'暂未能确认操作结果，请重新打开并核对 Muse 任务状态。')
        return result
