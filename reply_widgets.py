"""Read rich replies from this app's isolated Muse chat before the turn closes."""
import base64
import json
from pathlib import Path
import time

# Only consider controls *after* the latest user bubble. Never follow links
# in message text. File downloads use the built-in Markdown editor only.
SCAN = r"""
const user = [...document.querySelectorAll('div.hatch-chat-groupable-bubble[class*=chat-user-bubble]')].pop();
if (!user) return [];
const parts = [...document.querySelectorAll('div.hatch-chat-groupable-bubble[class*=hatch-agent-bubble-bg], [data-testid="hatch-chat-attachment-presentation-audio"],[data-testid="hatch-chat-attachment-presentation-file"]')]
  .filter(e=>user.compareDocumentPosition(e)&4 && !user.contains(e) && !e.closest('form,[class*=chat-user-bubble]'));
"""
INSPECT = '(()=>{' + SCAN + r"""
const result=[];
for(const [index,el] of parts.entries()){
  if(el.matches('div[role=button][aria-label]')&&el.querySelector('img')&&/(空间|Space)$/i.test(el.innerText.trim())){
    result.push({kind:'space',index,name:el.ariaLabel.slice(0,120)})
  }else if(el.dataset.testid?.endsWith('presentation-file')){
    const card=el.querySelector('[data-testid^="hatch-chat-file-card-"]');
    if(!card)continue;
    const id=card.dataset.testid.split('-').pop();
    const name=new TextDecoder().decode(Uint8Array.from(id.match(/[a-f0-9]{2}/gi)||[],s=>parseInt(s,16))).split('/').pop();
    if(/\.(md|markdown)$/i.test(name))result.push({kind:'markdown',index,name});
  }else if(el.dataset.testid?.endsWith('presentation-audio')){
    result.push({kind:'audio',index});
  }else{
    const options=[...el.querySelectorAll('button,[role="button"],[data-testid*="quick-reply"],[data-testid*="suggestion"]')]
      .filter(b=>b.getClientRects().length&&!b.closest('pre,code,a')&&!b.disabled&&b.ariaDisabled!=='true')
      .map(b=>b.innerText.trim()).filter(t=>t&&t.length<=250);
    if(options.length)result.push({kind:'choices',options:[...new Set(options)].slice(0,12)});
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
  if(!card)return;
  card.click();
  try{
    const more=await waitFor(()=>[FILENAME,FILENAME.replace(/\.(md|markdown)$/i,'')].includes(byId('file-name')?.innerText.trim())&&byId('more-actions'));
    if(!more)return;
    more.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerType:'mouse',button:0,buttons:1}));
    more.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,pointerType:'mouse',button:0}));
    more.click();
    const download=await waitFor(()=>byId('download'));
    if(download){download.click();await sleep(400);return 'download'}
  }finally{byId('close')?.click()}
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


def fetch_item(engine, item, limit, stopped):
    if item['kind']=='space':
        try:
            result=engine.page.js(SPACE.replace('TITLE',json.dumps(item['name'])),await_promise=True,timeout=15)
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
    script = script.replace('FILENAME',json.dumps(item.get('name','')))
    if item['kind']=='audio':
        data = engine.page.js(script, await_promise=True, timeout=12)
        if not isinstance(data,str) or len(data)>limit*4//3+4:
            raise ValueError('audio unavailable')
        ext, mime = audio_type(base64.b64decode(data[:64],validate=True))
        return dict(kind='audio',name='Muse 语音.'+ext,mime=mime,data=data)
    folder = Path(engine.download_dir)
    before = set(folder.iterdir())
    if engine.page.js(script, await_promise=True, timeout=12)!='download':
        raise ValueError('editor unavailable')
    for _ in range(60):
        if stopped():
            break
        for f in set(folder.iterdir())-before:
            if f.suffix.lower() not in {'.md','.markdown'} or f.is_symlink() or not f.is_file():
                continue
            with f.open('rb') as src:
                data=src.read(min(limit,1024*1024)+1)
            if not data or len(data)>min(limit,1024*1024):
                raise ValueError('invalid document size')
            return dict(kind='markdown',name=f.name,text=data.decode('utf-8-sig'))
        time.sleep(.1)
    raise ValueError('download timeout')


def collect(engine, stop_event, prompt=''):
    def stopped():
        return stop_event is not None and stop_event.is_set()
    if stopped() or not engine.page:
        return []
    try:
        # Attachment cards may mount after the final text and Stop disappear.
        want_file=any(k in prompt[-650:].lower() for k in ('附件','文件','.md','markdown','语音','音频','audio','voice','空间','space','按钮','选项'))
        deadline=time.monotonic()+(4 if want_file else 1)
        while True:
            items=engine.page.js(INSPECT,timeout=4)
            if stopped() or not isinstance(items,list):
                return []
            if time.monotonic()>=deadline or any(i.get('kind') in ('audio','markdown','choices','space') for i in items):
                break
            time.sleep(.18)
    except Exception:
        return []
    result=[]
    limit=20*1024*1024
    count=0
    indices={'audio':0,'markdown':0,'space':0}
    for item in items if isinstance(items,list) else []:
        if stopped():
            return []
        if not isinstance(item,dict):
            continue
        kind=item.get('kind')
        if kind in ('choices','format'):
            result.append(item)
        elif kind in indices:
            count+=1
            if count==1:
                time.sleep(1)
                if stopped():
                    return []
            item['index']=indices[kind]
            indices[kind]+=1
            try:
                if count>6 or limit<=0:
                    raise ValueError('turn limit')
                part=fetch_item(engine,item,limit,stopped)
                limit-=sum(len(part.get(k,''))*3//4 for k in ('data','cover','icon','preview'))+len(part.get('text','').encode())
                result.append(part)
            except Exception:
                label={'audio':'语音','markdown':'Markdown 文件','space':'空间'}[kind]
                result.append(dict(kind='notice',text=label+'未能取回，请在 Muse 查看原件。'))
    return result


# Read the worker's currently visible status. Match a new task by time and
# prompt before opening details, never import a neighbouring account's history.
STATUS = r"""((prompt,started,open,title,seen,canOpen)=>{
 const surface=document.querySelector('[data-testid=hatch-status-panel-sliding-surface]');
 const avatar=surface?.querySelector('[class*="group/status-avatar"]')||document.querySelector('[class*="group/status-avatar"]');
 const lines=(avatar?.innerText||'').split('\n').map(s=>s.trim()).filter(Boolean);
 let status=lines.at(-1)||'';
 if(/^(Muse|已连接|Connected|Connecting|连接中)$/i.test(status)||status.length>42)status='';
 const out={status};
 const dialog=document.querySelector('[role=dialog],dialog[open]');
 if(open){
   if(!dialog)return out;
   const compact=s=>s.replace(/\s+/g,'');
   if(!title||!compact(dialog.innerText).includes(compact(title)))return out;
   const buttons=[...dialog.querySelectorAll('button.items-start')].filter(b=>b.innerText.trim()&&b.getClientRects().length);
   if(!buttons.length)return out;
   const steps=[],rows=[];
   for(const b of buttons.slice(0,65)){
     const label=b.innerText.trim().slice(0,340);
     if(!label)continue;
     const group=b.parentElement?.previousElementSibling?.innerText?.trim()||'';
     if(/^(子智能体|Subagent)\s*\d+$/i.test(group)&&steps.at(-1)!==group)steps.push(group);
     rows.push({b,label,index:steps.length});
     steps.push(label)
   }
   out.steps=steps;
   // Read only the visible right pane of this matched task. Never click
   // links, tool controls, or buttons in the content pane.
   const first=rows[0].b,rect=first.getBoundingClientRect();
   let pane;
   for(let n=first.parentElement;n&&n!==dialog;n=n.parentElement){
     pane=[...n.children].find(el=>{
       const box=el.getBoundingClientRect();
       return box.left>=rect.right-1&&box.width>100&&el.innerText?.trim()
     });
     if(pane)break
   }
   if(pane){
     const lines=pane.innerText.trim().split('\n'),heading=lines.shift().trim();
     const candidates=rows.filter(({label})=>compact(label)===compact(heading));
     const selected=candidates.length===1?candidates[0]:candidates.find(({b})=>
       b.matches('[aria-selected=true],[aria-pressed=true],[data-state=active]')||b.dataset.mvSelected===String(started));
     let body=lines.join('\n').trim().slice(0,8000);
     if(selected&&body){
       const {index,label}=selected;
       // Preserve visible inline formatting without copying markup or links.
       let cursor=0;
       for(const el of [...pane.querySelectorAll('code,strong')].slice(0,80)){
         if(!el.getClientRects().length||el.closest('h1,h2,h3,h4,pre'))continue;
         const text=el.innerText.trim();
         if(!text||/[\x60\n]/.test(text))continue;
         const pos=body.indexOf(text,cursor);
         if(pos<0)continue;
         const mark=el.tagName==='CODE'?'\x60':'**';
         body=body.slice(0,pos)+mark+text+mark+body.slice(pos+text.length);
         cursor=pos+text.length+mark.length*2
       }
       out.detail={index,label,body};seen[index]=label
     }
     const next=rows.find(({b,label,index})=>b.getBoundingClientRect().left<pane.getBoundingClientRect().left&&
        !b.disabled&&!b.querySelector('a,input')&&!/^(已开始|已完成|正在生成…|Started|Completed|Generating\.*)$/i.test(label)&&
        seen[index]!==label&&b.dataset.mvTried!==started+label);
     if(next){
       for(const {b} of rows)delete b.dataset.mvSelected;
       next.b.dataset.mvSelected=String(started);next.b.dataset.mvTried=started+next.label;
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
    if(!match)continue;
    out.title=parts[0].slice(0,120);out.description=parts.slice(1,-1).join(' ').slice(0,220);
    b.click();out.open=true;
    break
 }
 return out
})"""


class Monitor:
    def __init__(self, engine, prompt):
        self.engine=engine
        self.prompt=prompt[-500:].split('当前要求（优先）：')[-1]
        self.supplements=[]
        self.started=int(time.time()*1000)
        self.next=0
        self.open=False
        self.last={}
        self.details={}
        self.history=[]
        self.revisit=0
        self.last_change=0

    def sample(self, final=False):
        now=time.monotonic()
        if now<self.next and not final:
            return
        self.next=now+1.15
        try:
            page=self.engine.page
            if not page:
                return
            query='\n'.join([self.prompt,*self.supplements])
            args=json.dumps([query,self.started,self.open,self.last.get('title',''),
                             {i:v['label'] for i,v in self.details.items()},not final and now>=self.revisit])
            info=page.js(STATUS+'(...'+args+')',timeout=3)
            if not isinstance(info,dict):
                return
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
                    self.last.pop('steps',None)
                    self.last.pop('details',None)
                self.open=True
                self.last_change=now
                self.next=now+.45
            detail=info.pop('detail',None)
            if detail and detail.get('body'):
                self.details[detail['index']]=detail
                info['details']=list(self.details.values())
            reset=info.pop('reset',False)
            fresh={k:v for k,v in info.items() if v and self.last.get(k)!=v}
            if reset:
                fresh.update(steps=[],details=[],description=info.get('description',''))
            self.last.update(fresh)
            if self.open and not final:
                if 'steps' in fresh or 'details' in fresh:
                    self.last_change=now
                elif now-self.last_change>2.5:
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
