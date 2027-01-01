"""Reconcile changing Muse bubbles before the upstream SSE pacer splits them."""
from functools import wraps
from types import FunctionType, MethodType
from collections import deque
import json
import secrets
import base64
import hashlib
import tempfile
import re
from pathlib import Path
import threading
import queue
from contextvars import ContextVar
import time
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from reply_widgets import SCHEDULE_CARD, SCHEDULE_RAIL, install_schedules
from reply_widgets import collect, Monitor, TURN_USERS, USER_SELECTORS, CHOICE_GROUP
from delivery import FILE_GROUPS, USER_GAPS, Receipt, message_key, read_receipts

# Work only on the text of the assistant bubble. Do not mutate the live page,
# scrape suggestions outside it, or trim literal code/numbered lists.
CLEAN = r"""
function bodyText(b) {
  if (b.closest('aside,nav,form,dialog,[role=dialog],[hidden],[aria-hidden=true],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]'))return '';
  if (b.closest('[data-testid="hatch-chat-attachment-presentation-file"]'))return '';
  if (b.closest('[class~="group/msg"]')?.querySelector('div.hatch-chat-groupable-bubble[class*=chat-user-bubble]'))return '';
  if (b.matches('div[role=button][aria-label]')&&b.querySelector('img'))return '';
  let text = (b.innerText || '').trim();
  const controls = b.querySelectorAll('button,[role="button"],[role=radio],[data-testid*="suggestion"],[data-testid*="quick-reply"]');
  for (const c of Array.from(controls).reverse()) {
    if (!c.getClientRects().length || c.closest('pre,code')) continue;
    const label = (c.innerText || '').trim();
    if (!label) continue;
    if (text.endsWith(label)) text = text.slice(0,-label.length).trimEnd();
    else if (text.startsWith(label)) text = text.slice(label.length).trimStart();
  }
  return text;
}
var nonEmpty = bs.map(bodyText).filter(Boolean);
var txt = nonEmpty.length ? nonEmpty[nonEmpty.length-1] : '';
const mountedSends=[...document.querySelectorAll('.hatch-chat-groupable-bubble[class*=chat-user-bubble],.hatch-chat-groupable-bubble[class*=hatch-user-bubble-bg],[data-message-author-role=user]'),...__FILES__]
 .filter(e=>!e.closest('aside,nav,dialog,[role=dialog],form,[hidden],[aria-hidden=true],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]'))
 .filter(e=>e.getClientRects().length);
const lastUser=[...mountedSends,...__USER_GAPS__(mountedSends)]
 .sort((a,b)=>a===b?0:(a.compareDocumentPosition(b)&4)?-1:1).at(-1);
// A previous assistant bubble can remain mounted until the new reply starts.
if(lastUser&&!bs.some(b=>(lastUser.compareDocumentPosition(b)&4)&&bodyText(b)))txt='';
if(lastUser && (!bs.length || !(lastUser.compareDocumentPosition(bs.at(-1))&4) || !bodyText(bs.at(-1)))){
  const widgets=document.querySelectorAll('[data-testid="hatch-chat-attachment-presentation-file"],[data-testid="hatch-chat-attachment-presentation-audio"],div[class*=hatch-agent-bubble-bg] button[aria-disabled],div[class*=hatch-agent-bubble-bg][role=button] img');
  if([...widgets].some(w=>(lastUser.compareDocumentPosition(w)&4)&&!lastUser.contains(w)&&
     !w.closest('aside,nav,dialog,[role=dialog],form,[data-testid^=hatch-status-panel]')&&
     !w.closest('[class~="group/msg"]')?.querySelector('[class*=chat-user-bubble]'))){
    txt='\u2063'; nonEmpty.push(txt);
  }
}
"""


def clean_probe(js):
    before, start, rest = js.partition('var nonEmpty=')
    _, end, after = rest.partition('var stop=')
    return before + CLEAN.replace("__FILES__",FILE_GROUPS).replace("__USER_GAPS__",USER_GAPS) + end + after if start and end else js


class Widgets(str):
    def __new__(cls, items):
        value = super().__new__(cls, '')
        value.items = items
        return value


# Match the complete user sequence for this worker, including the original
# request before any follow-ups. Never collect avatar, sidebar or upload videos.
CHAT_VIDEO = r"""((keys,all=false,thread='')=>{
 if(thread&&(location.origin!=='https://muse.ai'||location.pathname!=='/thread/'+thread))return null;
 const user='.hatch-chat-groupable-bubble[class*=chat-user-bubble],.hatch-chat-groupable-bubble[class*=hatch-user-bubble-bg],[data-message-author-role=user]';
 const outside='aside,nav,form,dialog,[role=dialog],[hidden],[aria-hidden=true],[class*="group/status-avatar"],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]';
 const users=__USERS__(keys);
 if(!users)return null;
 const cards=document.querySelectorAll('[data-testid^="hatch-chat-attachment-presentation-video"],[data-hatch-video-wrapper],[class*=hatch-agent-bubble-bg] video,[data-message-author-role=assistant] video');
 const found=[];
 for(const e of cards){
   if(!(users[0].compareDocumentPosition(e)&4)||users.some(u=>u.contains(e))||e.closest(outside+','+user))continue;
   const group=e.closest('[class~="group/msg"]');
   // Both uploaded references and assistant results can be grouped. Require
   // an explicit assistant wrapper before accepting a grouped video.
   if(group&&(group.querySelector(user)||!e.closest('[data-message-author-role=assistant],[class*=hatch-agent-bubble-bg]')))continue;
   const video=e.matches('video')?e:e.querySelector('video');
   const cover=e.querySelector('img');
   const src=video?.currentSrc||video?.src||video?.querySelector('source')?.src||'',poster=cover?.currentSrc||cover?.src||'';
   if((src||poster)&&!found.some(c=>src&&c.src?c.src===src:poster&&c.poster===poster))found.push({src,poster})
 }
 return all?found:found.at(-1)||null
})""".replace('__USERS__',TURN_USERS)


def chat_card(turn):
    try:
        keys=[turn.key,*turn.posted]
        card=turn.engine.page.js(CHAT_VIDEO+'('+json.dumps(keys)+')',timeout=2)
        if isinstance(card,dict) and (card.get('src') or card.get('poster')):
            return card
    except Exception:
        pass


def chat_cards(turn):
    try:
        keys=[turn.key,*turn.posted]
        thread=getattr(turn,'thread_id','')
        cards=turn.engine.page.js(CHAT_VIDEO+'('+json.dumps(keys)+',true,'+json.dumps(thread)+')',timeout=2)
        if isinstance(cards,list):
            return [c for c in cards if isinstance(c,dict) and (c.get('src') or c.get('poster'))]
    except Exception:
        pass
    return []


def take_video(engine, card, stopped, excluded=()):
    """Materialize just the matched output while the owning Muse page is alive."""
    from engine import _mp4_duration, _webm_duration
    viewer=False
    created=None
    try:
        src=card.get('src')
        if not src and not stopped():
            viewer=True
            src=(engine._open_video_viewer(card['poster'],timeout=10) or {}).get('src')
        if not src or stopped():
            return
        data,mime,url=engine.extract_bytes(src,expect='video',retries=1)
        if not data or stopped() or (excluded and hashlib.sha256(data).hexdigest() in excluded):
            return
        ext=engine._pick_ext(mime,url,'video')
        if ext not in ('.mp4','.mov','.webm'):
            return
        seconds=(_webm_duration if ext=='.webm' else _mp4_duration)(data)
        if not seconds or not 0<seconds<86400:
            return
        name=secrets.token_hex(16)+ext
        path=Path(engine.cfg.media_dir)/name
        with path.open('xb') as handle:
            created=path
            if handle.write(data)!=len(data):
                raise OSError('incomplete video write')
        return dict(url='/v1/media/'+name,filename=name,bytes=len(data))
    except Exception:
        # Remove only the file opened by this call, including partial writes
        # and failed buffer flushes. An exclusive-open collision owns nothing.
        if created is not None:
            try:created.unlink(missing_ok=True)
            except OSError:pass
    finally:
        if viewer:
            engine._close_viewer()


class Activity(str):
    def __new__(cls, engine, step='', **fields):
        value=super().__new__(cls, '')
        value.info={'step':step,'account':str(getattr(engine,'current_acc_id',None) or ''),**fields}
        return value


class Upload(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    data: str = Field(min_length=1, max_length=56_000_000, repr=False)


class NativeTurn(BaseModel):
    schedule_account: str = Field(default="",max_length=256)
    temporary_account: str = Field(default="",max_length=256)
    previous_account: str = Field(default='',max_length=256)
    delivery_id: str = Field(default='',pattern=r'^(?:[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})?$')
    previous_thread: str = Field(default='',max_length=160,pattern=r'^[a-zA-Z0-9_-]*$')
    previous_send: str = Field(default='',max_length=65536)
    previous_proof: str = Field(default='',pattern=r'^(?:[0-9a-f]{64})?$')
    detached: bool = False
    choice_reply: bool = False
    timeout: int | None = Field(default=None,ge=1,le=600)
    messages: list[dict] = Field(min_length=1, max_length=64)
    files: list[Upload] = Field(default_factory=list, max_length=10, repr=False)


class FileTurn(NativeTurn):
    files: list[Upload] = Field(min_length=1, max_length=10, repr=False)


class ContextPrompt(str):
    # The compatibility endpoint calls strip(). Preserve the account binding up
    # to the scheduler, which is the first place the next owner is known.
    def strip(self, chars=None):
        return self if chars is None else super().strip(chars)


class NativePrompt(ContextPrompt):
    """Carry originals through the engine's text-only prompt slot, per request."""
    def __new__(cls, text, files):
        value=super().__new__(cls,text)
        value.files=files
        return value

    def strip(self, chars=None):
        # The upstream compatibility endpoint normalizes req.prompt with strip().
        return self if chars is None else super().strip(chars)

    def __bool__(self):
        return bool(self.files) or len(self)>0


class AttachmentError(Exception):
    pass


def stage_files(files, directory):
    # No paths, remote URLs, conversions or document extraction. Use one
    # directory per file to preserve names and the order of duplicate names.
    paths=[]
    total=0
    for index,item in enumerate(files):
        name=item.name
        if (re.search(r'[\\/:*?"<>|\x00-\x1f]|[. ]$',name) or
                re.match(r'^(CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³]) *(?:\.|$)',name,re.I)):
            raise ValueError('文件名无效')
        header,sep,body=item.data.partition(',')
        if not sep or not re.fullmatch(r'data:[\w.+/-]*;base64',header,re.I):
            raise ValueError('请重新选择本地文件')
        data=base64.b64decode(body,validate=True)
        total+=len(data)
        if not 0<len(data)<=40*1048576 or total>100*1048576:
            raise ValueError('附件过大或为空')
        path=Path(directory)/str(index)/name
        path.parent.mkdir()
        path.write_bytes(data)
        paths.append((str(path),hashlib.sha256(data).hexdigest()))
    return paths,total


class ComposerAlert(AttachmentError):
    """Verbatim rejection shown by the native composer."""


# The placeholder now lives in the text row. The attachment tray is its
# sibling. Anchor to the same textarea as Send, never to the whole document.
_COMPOSER = r"""
const ta=document.querySelector('textarea');
const outside='aside,nav,dialog,[role=dialog],[hidden],[inert],[aria-hidden=true],[class*=chat-user-bubble],[class~="group/msg"],.hatch-chat-groupable-bubble,[data-testid^=hatch-status-panel]';
const roots=[];
if(ta&&!ta.closest(outside)){
    for(let el=ta.parentElement;el&&roots.length<6;el=el.parentElement){
        if(el.matches('main,body,html,[role=main]')||el.querySelectorAll('textarea').length>1)break;
        roots.push(el);
        if(el.matches('form'))break;
    }
}
function nearest(selector,match){
    for(const root of roots){
        const hits=Array.from(root.querySelectorAll(selector)).filter(el=>!el.closest(outside)&&match(el));
        if(hits.length)return hits;
    }
    return [];
}
function uploadInput(){
    for(const root of roots){
        const file=Array.from(root.querySelectorAll('input[type=file]')).find(f=>!f.parentElement.closest(outside));
        if(file)return file;
    }
    return null;
}
function chips(){
    return nearest('button[aria-label],[role=button][aria-label]',b=>
        /^(?:remove\s+attachment|移除附件|删除附件)/i.test(b.getAttribute('aria-label').trim()));
}
"""
_COMPOSER_COUNT = "(()=>{"+_COMPOSER+"return chips().length})()"
_COMPOSER_ALERT = "(()=>{"+_COMPOSER+r"""
const rx=/too\s+large\s+to\s+attach|too\s+large\s*\(\d+\s*MP\)|failed\s+to\s+(?:attach|upload)|(?:file|video)\s+size\s+is\s+limited|couldn['’]t\s+(?:upload|attach)|unsupported\s+file\s+type|upload\s+failed|图片过大|文件过大|无法附加|无法上传|上传失败|不支持的文件类型|(?:文件|视频)大小超出/i;
const visible=el=>el.getClientRects().length&&getComputedStyle(el).visibility!=='hidden';
const text=el=>(el.innerText||'').trim();
const alert=nearest('[role=alert]',el=>visible(el)&&text(el))[0];
if(alert)return text(alert);
const notices=Array.from(document.querySelectorAll('[role=alert],[role=status]'));
const toast=notices.find(el=>!el.closest(outside)&&visible(el)&&rx.test(text(el)));
if(toast)return text(toast);
for(const root of roots){
    const match=Array.from(root.querySelectorAll('p,span,div')).reverse().find(el=>
        !el.contains(ta)&&!el.closest(outside)&&!el.querySelector('button[aria-label]')&&visible(el)&&rx.test(text(el)));
    if(match)return text(match);
}
return '';
})()"""


def install_composer(engine):
    engine._ATTACHED_COUNT_JS=_COMPOSER_COUNT
    engine._FILE_INPUT_JS="(()=>{"+_COMPOSER+"return uploadInput()})()"
    engine._COMPOSER_ALERT_JS=_COMPOSER_ALERT

    def clear(self):
        # Never click a history, document or scheduled task's Delete action.
        try:
            removed=self.page.js("(()=>{"+_COMPOSER+"""
                const file=uploadInput();
                const buttons=chips();
                buttons.forEach(b=>b.click());
                if(file)file.value='';
                return buttons.length;
            })()""")
            if removed:time.sleep(.3)
        except Exception:
            pass
    engine._clear_attachments=MethodType(clear,engine)


def preflight_wait(engine, label):
    relay=_chat_relay.get()
    if relay and relay.progress:
        relay.progress(Activity(engine,label,waiting=True))
        return True
    return False


def mount_files(engine, paths, stopped):
    """Mount originals in the active composer, never submit a partial set."""
    count=lambda:engine.page.js(engine._ATTACHED_COUNT_JS)
    expected=count()
    if type(expected) is not int:
        raise AttachmentError('未能读取输入框附件。')
    if expected+len(paths)>10:
        raise AttachmentError('连同原素材最多 10 个附件。')
    # Muse processes one multi-selection differently from successive changes
    # (including its own size checks). Do not reorder, convert or retry files.
    files=[path for path,_ in paths]
    multi=len(files)>1 and engine.page.js("(()=>{"+_COMPOSER+"return !!uploadInput()?.multiple})()") is True
    batches=[files] if multi else [[path] for path in files]
    for index,batch in enumerate(batches,1):
        if stopped():
            raise AttachmentError('已停止上传。')
        if count()!=expected:
            raise AttachmentError('输入框附件发生变化。')
        try:
            engine._set_input_files(batch)
        except Exception as exc:
            alert=engine._read_composer_alert()
            if alert:raise ComposerAlert(alert) from exc
            raise AttachmentError('未能添加附件。' if multi else f'未能添加第 {index} 个附件。') from exc
        baseline=expected
        expected+=len(batch)
        reminder=time.monotonic()+25
        while True:
            if stopped():
                raise AttachmentError('已停止上传。')
            alert=engine._read_composer_alert()
            if alert:
                raise ComposerAlert(alert)
            actual=count()
            if type(actual) is int and actual==expected:
                break
            if type(actual) is not int or not baseline<=actual<expected:
                raise AttachmentError('输入框附件发生变化。')
            if time.monotonic()>=reminder:
                label=f'正在等待附件显示（{actual}/{expected}）'
                if not preflight_wait(engine,label):
                    raise AttachmentError(label+'，尚未提交。')
                reminder=time.monotonic()+25
            time.sleep(.2)
    return expected


def send_files(engine, text, paths, stopped, binding=None):
    # No Enter fallback. Check text, chips and button in the same browser
    # tick, so a concurrent render cannot turn this into a text-only send.
    if engine.page.js(engine._ATTACHED_COUNT_JS)!=0:
        raise AttachmentError('请先核对原对话中的附件。')
    if engine.page.js("(()=>{const t=document.querySelector('textarea');return !!t&&!t.value&&!t.disabled})()") is not True:
        raise AttachmentError('输入框尚未就绪或已有草稿。')
    # An ambiguous click must never trigger another submit or clear a new draft.
    clicked=False
    value=json.dumps(text.replace('\r\n','\n').replace('\r','\n'))
    try:
        expected=mount_files(engine,paths,stopped)
        if text:
            ready=engine.page.js("""(t=>{const a=document.querySelector('textarea');
              if(!a||a.value||a.disabled)return false;
              a.focus();Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(a,t);
              a.dispatchEvent(new Event('input',{bubbles:true}));
              a.dispatchEvent(new Event('change',{bubbles:true}));return true})("""+value+')')
            if ready is not True:
                raise AttachmentError('输入框已变化。')
        guard=''
        if binding:
            check,last=binding
            guard="if(JSON.stringify("+check+")!==JSON.stringify("+json.dumps(last)+"))return 'thread';"
        submit="""(()=>{const a=document.querySelector('textarea');
            const alert="""+engine._COMPOSER_ALERT_JS+""";
            if(alert)return {alert};
            if(!a||a.value!=="""+value+"||"+engine._ATTACHED_COUNT_JS+"!=="+str(expected)+""")return 'changed';
            const b="""+engine._SEND_BUTTON_JS+""";
            if(!b||a.disabled||"""+engine._SEND_DISABLED_JS+""")return 'pending';
            """+guard+"""
            b.click();return 'clicked';
        })()"""
        reminder=time.monotonic()+35
        while not stopped():
            time.sleep(.25)
            if stopped():break
            clicked=True
            try:
                state=engine.page.js(submit)
            except Exception as exc:
                raise RuntimeError('未能确认发送结果，请核对原对话。') from exc
            if state=='clicked':
                return
            if isinstance(state,dict) and state.get('alert'):
                clicked=False
                raise ComposerAlert(state['alert'])
            if state=='thread':
                clicked=False
                raise AttachmentError('原 Muse 会话在上传期间发生变化，请先核对。')
            if state=='changed':
                clicked=False
                raise AttachmentError('输入内容或附件数量发生变化。')
            if state!='pending':
                # The browser may have clicked before losing its response.
                raise RuntimeError('未能确认发送结果，请核对原对话。')
            clicked=False
            if time.monotonic()>=reminder:
                if not preflight_wait(engine,'正在等待附件上传和发送按钮就绪'):
                    raise AttachmentError('发送按钮尚未就绪。')
                reminder=time.monotonic()+35
        raise AttachmentError('已停止上传。')
    finally:
        if not clicked:
            try:
                engine.page.js("""(t=>{const a=document.querySelector('textarea');if(a&&a.value===t){
                  Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(a,'');
                  a.dispatchEvent(new Event('input',{bubbles:true}))}})("""+value+')')
                engine._clear_attachments()
            except Exception:
                pass


class FollowUp(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    text: str = Field(max_length=6000)
    files: list[Upload] = Field(default_factory=list, max_length=10)
    question: str | None = Field(default=None, max_length=80)


def ordered_receipts(page, keys):
    """Never let an already acknowledged duplicate stand in for an earlier message."""
    results=read_receipts(page,keys)
    if not results or len(results)!=len(keys) or results[-1].get('later') or not all(r.get('current') for r in results):
        return []
    return results


class Channel:
    """Only the worker owning this page sends input. HTTP handlers only enqueue."""
    def __init__(self, stop):
        self.key=secrets.token_urlsafe(24)
        self.stop=stop
        self.cancelled=False
        self.native_live=False
        self.ids=set()
        self.queue=deque()
        self.lock=threading.Lock()
        self.closed=False
        self.announced=False
        self.pending={}
        self.next_check=0
        self.question=None
        self.answered=None
        self.last_posted_key=None
        self.posted_keys={}
        self.uploads={}
        self.total_bytes=0
        self.hashes=set()

    def cleanup(self):
        for temp,paths in self.uploads.values():
            temp.cleanup()
        self.uploads.clear()

    def accept(self, message):
        with self.lock:
            if self.closed or self.stop.is_set():
                raise HTTPException(409,'这轮对话已经结束。')
            if message.id in self.ids:
                return
            if (not message.text.strip() and not message.files) or len(self.ids)>=40:
                raise HTTPException(422,'本轮无法继续追加，请在下一轮发送。')
            if message.files:
                if message.question is not None:
                    raise HTTPException(422,'选项请单独发送。')
                temp=tempfile.TemporaryDirectory(prefix='mv-follow-',ignore_cleanup_errors=True)
                try:
                    paths,size=stage_files(message.files,temp.name)
                    if self.total_bytes+size>100*1048576:
                        raise HTTPException(413,'本轮追加附件合计不能超过 100 MiB。')
                except (ValueError,OSError):
                    temp.cleanup()
                    raise HTTPException(422,'追加附件无效，请核对文件名、大小或格式。') from None
                except Exception:
                    temp.cleanup()
                    raise
                self.uploads[message.id]=(temp,paths)
                self.total_bytes+=size
                message=message.model_copy(update={'files':[]})
            if message.question is not None:
                if (not self.question or self.question['id']!=message.question or
                    self.answered==message.question or message.text not in self.question['options']):
                    raise HTTPException(409,'这道问题已回答或已更新。')
                self.answered=message.question
            self.ids.add(message.id)
            self.queue.append(message)

    def seal_if_empty(self):
        # The HTTP follow-up handler uses the same lock. Once the consumer
        # observes an empty queue, no later POST can be acknowledged and lost.
        with self.lock:
            if self.queue:return False
            self.closed=True
            return True

    def refresh(self, turn, confirmed=None, final=False):
        if not self.pending or (not final and time.monotonic()<self.next_check):
            return []
        self.next_check=time.monotonic()+.75
        # Match all submitted inputs, including identical ones no longer pending.
        keys=list(self.posted_keys.values())
        if getattr(turn,'key',None):
            keys.insert(0,turn.key)
        results=ordered_receipts(turn.engine.page,keys)
        updates=[]
        for mid,result in zip(self.posted_keys,results[-len(self.posted_keys):]):
            if mid not in self.pending:
                continue
            msg,prior=self.pending[mid]
            receipt=result.get('receipt')
            if not receipt and result.get('reply'):
                # Only a response before the next user bubble confirms this input.
                if confirmed is not None:
                    confirmed[msg.id]=msg.text
                self.pending.pop(msg.id)
                updates.append(dict(id=msg.id,state='sent'))
            elif receipt!=prior:
                self.pending[msg.id]=(msg,receipt)
                updates.append(dict(id=msg.id,state='posted',receipt=receipt))
        return updates

    def deliver(self, turn, confirmed=None):
        if not self.queue or self.stop.is_set():
            return
        msg=self.queue.popleft()
        if msg.question and (not self.question or self.question['id']!=msg.question):
            return {'id':msg.id,'state':'rejected'}
        ack={'id':msg.id,'state':'unknown'}
        try:
            if turn.monitor.open:
                turn.monitor.finish(False)
                turn.monitor.open=False
                time.sleep(.12)
            page=turn.engine.page
            # Muse clears text and removes the old upload chips in separate
            # renders. Wait for both before touching a new draft, even text-only.
            deadline=time.monotonic()+10
            while not self.stop.is_set():
                ready=page.js("""(()=>{const a=document.querySelector('textarea');
                    if(!a||a.disabled||a.value||document.querySelector('[role=dialog]'))return 'busy';
                    return ("""+turn.engine._ATTACHED_COUNT_JS+""")===0||'busy'})()""")
                if ready is True:
                    break
                if ready!='busy' or time.monotonic()>=deadline:
                    return dict(id=msg.id,state='rejected',detail='Muse 输入框暂未就绪，已保留补充内容。')
                self.stop.wait(.18)
            if self.stop.is_set():
                ack['state']='rejected'
                return ack
            previous=turn.engine._user_count()
            group_count='('+FILE_GROUPS+').length'
            groups=page.js(group_count) if not msg.text.strip() else None
            if msg.id in self.uploads:
                paths=self.uploads[msg.id][1]
                self.hashes.update(digest for _,digest in paths)
                send_files(turn.engine,msg.text,paths,self.stop.is_set)
            else:
                turn.engine._send(msg.text)
            for _ in range(15):
                if self.stop.is_set():
                    break
                actual=page.js("""(()=>{const list=document.querySelectorAll('div.hatch-chat-groupable-bubble[class*=chat-user-bubble]');
                  const last=list[list.length-1];return [list.length,last?.innerText.trim()||'']})()""")
                key=None
                if isinstance(groups,int) and page.js(group_count)>groups:
                    key={'attachment':groups}
                elif msg.text.strip() and isinstance(actual,list) and actual[0]>previous and ''.join(msg.text.split()) in ''.join(actual[1].split()):
                    key=message_key(msg.text)
                    if msg.id in self.uploads:
                        key={'caption':key}
                if key is not None:
                    ack['state']='posted'
                    self.last_posted_key=self.posted_keys[msg.id]=key
                    self.pending[msg.id]=(msg,None)
                    self.next_check=0
                    # A brief follow-up may have no words in common with the
                    # original job title. Retain both for this turn only.
                    if isinstance(getattr(turn.monitor,'supplements',None),list):
                        turn.monitor.supplements.append(msg.text[-500:])
                        turn.monitor.supplements=turn.monitor.supplements[-4:]
                    turn.monitor.next=0
                    break
                time.sleep(.12)
        except AttachmentError as exc:
            return dict(id=msg.id,state='rejected',detail=str(exc))
        except Exception:
            # Never re-send on an ambiguous delivery or move it to another account.
            pass
        return ack


class MediaTurn:
    """Expose the same composer while the owning generation worker awaits media."""
    def __init__(self, engine, timing, prompt, stop, channels, active):
        self.engine=engine
        self.monitor=Monitor(engine,prompt)
        self.timing=timing
        self.channels,self.active=channels,active
        self.channel=Channel(stop or threading.Event())
        self.snapshot={'channel':self.channel.key, 'acks':[], 'account':timing.route[-1]['account']}
        self.message_keys=[]
        self.sampled_before_viewer=False
        if getattr(timing,'carried',None):
            self.snapshot['carried']=list(timing.carried)
        if getattr(timing,'unsent',None):
            self.snapshot['unsent']=list(timing.unsent)
        channels[self.channel.key]=self.channel
        active[timing.task_id]=self

    def update_acks(self, ack=None, final=False):
        updates=self.channel.refresh(self,getattr(self.timing,'confirmed',None),final)
        if ack or updates:
            states={item['id']:item for item in self.snapshot['acks']}
            if ack:
                states[ack['id']]=ack
            states.update((item['id'],item) for item in updates)
            self.snapshot={**self.snapshot,'acks':list(states.values())}

    def show_question(self, question):
        with self.channel.lock:
            prev=self.channel.question
            if not question and not prev:
                return
            if prev and question and all(prev[k]==question[k] for k in ('text','options')):
                return
            current=dict(question,id=secrets.token_hex(12)) if question else None
            self.channel.question=current
            self.snapshot={**self.snapshot,'question':current}

    def show_reply(self, text):
        if text and text!=self.snapshot.get('reply'):
            self.snapshot={**self.snapshot,'reply':text}

    def tick(self, allow_delivery=True):
        ack=self.channel.deliver(self,getattr(self.timing,'confirmed',None)) if allow_delivery else None
        self.update_acks(ack)
        if not self.channel.stop.is_set():
            change=self.monitor.sample()
            if change:
                self.snapshot={**self.snapshot,**change}
        return ack

    def close(self):
        with self.channel.lock:
            self.channel.closed=True
            self.channels.pop(self.channel.key,None)
        try:
            # /live is polled. An entire intermediate owner can come and go
            # between two reads. Carry proof of non-delivery until the next
            # channel actually accepts that ID. Dequeued IDs may have been sent.
            waiting=[mid for mid in self.snapshot.get('unsent',()) if mid not in self.channel.ids]
            self.timing.unsent=waiting+[m.id for m in self.channel.queue if not m.question]
            self.update_acks(final=True)
            final={}
            if not self.sampled_before_viewer or self.monitor.open:
                final=self.monitor.finish_sample(self.channel.stop) or {}
            if self.message_keys and not self.channel.stop.is_set():
                assets=self.monitor.media.from_reply(self.engine,self.message_keys)
                if assets:final['assets']=assets
            pending=[{'id':msg.id,'state':'rejected'} for msg in self.channel.queue]
            data={**self.snapshot,**final,'closed':True,'acks':self.snapshot['acks']+pending}
            data.pop('channel',None)
            data.pop('question',None)
            self.timing.store.update_task(self.timing.task_id,mv_activity=data)
        finally:
            # A confirmed file must travel with its instruction on quota handoff.
            if hasattr(self.timing,'uploads'):
                # Final acknowledgments may arrive in a different order from
                # actual sends. Preserve the association of caption and file.
                self.timing.confirmed={k:self.timing.confirmed[k] for k in self.channel.posted_keys
                                       if k in self.timing.confirmed}
                for mid in self.timing.confirmed:
                    if mid in self.channel.uploads:
                        self.timing.uploads[mid]=self.channel.uploads.pop(mid)
            self.channel.cleanup()
            self.active.pop(self.timing.task_id,None)
            self.monitor.finish(self.channel.stop.is_set())


class Revision(str):
    """Append-only clients get just the novel suffix. The studio can also replace."""
    def __new__(cls, suffix, full):
        value = super().__new__(cls, suffix)
        value.full = full
        return value


def suffix(old, new):
    # When a prefix/button changes, look for the old trailing text inside the
    # new snapshot. Never replay the full bubble to an append-only consumer.
    for size in (64, 32, 16, 8):
        if len(old) < size:
            continue
        pos = new.rfind(old[-size:])
        if pos >= 0:
            return new[pos+size:]
    return ''


# Only current, terminal assistant responses. Never route by the user prompt.
_QUOTA = re.compile(
    r"^(?:(?:对不起|抱歉|很抱歉|很遗憾|不好意思|Sorry)[，,。!！\s]*)?"
    r"(?:(?:你|您|当前|此|该|本|这个|账号|账户|Muse)的?\s*){0,3}"
    r"(?P<reached>已(?:经)?(?:达(?:到)?|用完)了?)?"
    r"(?:本周|每周|近\s*7\s*天|今日|今天|每日|本月|每月|24\s*小时)?的?"
    r"(?:视频|图片|图像|绘图|媒体|文件|附件|上传|消息|对话|聊天|文本|生成|发送){0,3}"
    r"(?:数量|次数)?(?:额度|配额|限额|积分|上限)(?(reached)|(?:已(?:经)?)?(?:用完|耗尽|用尽|不足|达(?:到)?上限|已满))"
    r"|^(?:sorry[,! ]+)?(?:you(?:'ve| have)? (?:reached|hit|used up|exceeded) (?:your |the )?"
    r"(?:(?:weekly|daily|monthly|video|image|message|file|upload|generation|chat|usage) )*(?:quota|limit|credits?)"
    r"|(?:your )?(?:(?:weekly|daily|monthly|video|image|message|file|upload|generation|chat) )*"
    r"(?:quota|limit|credits?) (?:has been |is |are )?(?:exhausted|reached|exceeded|used up))",re.I)


def official_limit(text):
    # The browser can render a status, a separate upgrade card and a final
    # explanation in one assistant turn. Require a standalone system line.
    if re.search(r'举例|示例|引用以下|原文如下|使用说明|假设|比如|解释以下|解释一下|</?code>|\x60\x60\x60',text,re.I):
        return False
    return bool(re.search(
        r'(?m)^(?:Muse[：:]\s*)?(?:你|您)已达到每周视频生成数量上限。立即升级即可创建更多视频。(?:\s*$|\s+升级(?:\s|$))',
        text.strip()))


def quota_notice(text):
    text=text.strip().strip('*').strip()
    if len(text)>1200 and '立即升级即可创建更多视频' not in text:
        return False
    if official_limit(text):
        return True
    if re.fullmatch(r'(?:Muse[：:]\s*)?(?:video|image|chat|upload)_(?:daily|weekly)_budget_exhausted[。.]?', text, re.I):
        return True
    if len(text)>1200 or re.search(
            r'[?？「“”」"‘’\x60]|尚未|仅为示例|举例|假设|如果|并未|未达|还没|已经恢复|已恢复|'
            r'已生成|生成好了|已完成|已交付|仍在生成|正在生成|正在处理|继续生成|不影响|'
            r'\b(?:example|hypothetical|already generated|still generating|restored)\b',text,re.I):
        return False
    match=_QUOTA.match(text)
    return bool(match and re.match(r'^(?:$|[，。！、,.:：!\s*]|了|请|无法|不能)',text[match.end():]))


_chat_relay=ContextVar('mv_chat_relay',default=None)


class ChatRelay:
    """One worker owns the lease and the staged files for one logical turn."""
    def __init__(self, prompt):
        self.original=prompt
        self.progress=None
        self.inbox=None
        self.confirmed={}
        self.uploads={}
        self.resource=None
        self.unsent=[]
        self.sent=self.delivered=False

    def capture(self, channel):
        # Acknowledgements can arrive out of order. Use send order.
        ordered={k:self.confirmed[k] for k in channel.posted_keys if k in self.confirmed}
        self.confirmed={**{k:v for k,v in self.confirmed.items() if k not in ordered},**ordered}
        self.unsent=[m.id for m in channel.queue if not m.question]
        for key in ordered:
            if key in channel.uploads:
                self.uploads[key]=channel.uploads.pop(key)

    def prompt(self, account=None):
        if not self.confirmed:
            if account and getattr(self.original,'owner',None)==account:
                text=self.original.current
                # On the live question, only the chosen option belongs in the
                # composer. Retain the originals for a different owner.
                if getattr(self.original,'choice_reply',False):return text
                return NativePrompt(text,self.original.files) if isinstance(self.original,NativePrompt) else text
            return self.original
        paths=[pair for mid in self.confirmed if mid in self.uploads for pair in self.uploads[mid][1]]
        text=str(self.original)+'\n该会话中用户随后发送的消息（按原顺序）：\n'+'\n'.join(self.confirmed.values())
        if not paths and not isinstance(self.original,NativePrompt):
            return text
        prompt=NativePrompt(text,getattr(self.original,'files',[]))
        prompt.extra_paths=paths
        return prompt

    def cleanup(self):
        for temp,_ in self.uploads.values():
            temp.cleanup()


def bind_chat_routes(api):
    """Keep upstream codecs and FastAPI dependencies, with lease-owned accounting.

    These endpoints select a preferred account before returning a streaming
    response. The SSE iterator can finish on another thread after several
    handoffs. Only the worker knows which account was actually used.
    """
    class Selection:
        def pick_account(self, **kwargs):
            return api.store.pick_account(**kwargs, record_use=False)

        def mark(self, *args, **kwargs):
            # The worker records auth failures and successes under the lease.
            pass

    # Bind just these handlers to a separate globals mapping. Never replace
    # store.mark on the shared store (also used by generation and admin checks).
    selection=Selection()
    for name in ('chat_completions','responses_api','anthropic_messages'):
        original=getattr(api,name,None)
        if not original:
            continue
        scope=dict(original.__globals__,store=selection)
        bound=FunctionType(original.__code__,scope,name,original.__defaults__,original.__closure__)
        bound.__kwdefaults__=original.__kwdefaults__
        wraps(original)(bound)
        for route in api.app.routes:
            if getattr(route,'endpoint',None) is original:
                route.endpoint=route.dependant.call=bound
        setattr(api,name,bound)


# Observe Muse replies and reactions to the exact sends on the owned page.
# No text classification. Consecutive identical messages remain separate entries.
REPLY_SNAPSHOT = (r"""((keys,moodsOnly=false)=>{
 const users=__USERS__(keys);
 if(!users?.length)return null;
 const outside='aside,nav,dialog,[role=dialog],form,[hidden],[aria-hidden=true],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]';
 // Muse renders the assistant's mood next to the user's bubble. Never
 // consume emoji from the message text, the picker, or a neighbouring turn.
 const moods=users.map(u=>{
   const group=u.closest('[class~="group/msg"]');
   if(!group||!u.getClientRects().length)return '';
   for(const badge of group.querySelectorAll('[role="img"][aria-label]')){
     if(u.contains(badge)||badge.closest('[class~="group/msg"]')!==group||
        badge.closest(outside+',button,[role=button],[inert]')||!badge.getClientRects().length)continue;
     const label=badge.getAttribute('aria-label').trim(),emoji=badge.innerText?.trim();
     if(emoji&&emoji.length<=48&&label.endsWith(emoji)&&
        (/^(助手心情|助手心情符號|assistant(?:'s)? mood|Muse(?:'s)? mood)\s*[:：]/i.test(label)||
         badge.getAttribute('class')?.includes('hatch-agent-bubble-bg')&&badge.classList.contains('rounded-full'))&&
        /[\p{Extended_Pictographic}\p{Regional_Indicator}\u20e3]/u.test(emoji))return emoji
   }
   return ''
 });
 const thread=location.origin==='https://muse.ai'&&location.pathname.match(/^\/thread\/([a-zA-Z0-9_-]{1,160})$/);
 const binding=thread&&thread[1]!=='new'?{thread:thread[1],lastUser:
   keys.at(-1)?.attachment!=null&&users.at(-1).matches('[class~="group/msg"]')?null:users.at(-1).innerText}:{};
 const reactions=moods.some(Boolean)?moods:[];
 if(moodsOnly)return {...binding,moods:reactions};
 const user='[data-message-author-role=user],[class*=chat-user-bubble],[class*=hatch-user-bubble-bg]';
 const agent='.hatch-chat-groupable-bubble[class*=hatch-agent-bubble-bg],[data-message-author-role=assistant]';
 const owned=n=>(users[0].compareDocumentPosition(n)&4)&&!n.closest(outside+','+user)&&
   !users.some(u=>u.contains(n))&&!n.closest('[class~="group/msg"]')?.querySelector(user)&&n.getClientRects().length;
 __BODY__
 const bubbles=[...document.querySelectorAll(agent)].filter(n=>owned(n)&&!n.parentElement.closest(agent));
 // Offsets use UTF-16 on both ends. Align text nodes once, in DOM order,
 // so repeated words, emoji and nested emphasis keep their real positions.
 function marks(root,text){
   const offsets=[];
   for(let i=0;i<text.length;i++)if(!/\s/.test(text[i]))offsets.push(i);
   const flat=text.replace(/\s/g,''),bounds=new Map();
   const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
   let pos=0,leaf;
   while((leaf=walker.nextNode())){
     const parent=leaf.parentElement;
     if(parent.closest('button,[role=button],[role=radio],[hidden],[aria-hidden=true],style,script')||
        !parent.getClientRects().length||getComputedStyle(parent).visibility==='hidden')continue;
     const token=leaf.data.replace(/\s/g,'');
     if(!token)continue;
     const at=flat.indexOf(token,pos);
     if(at<0)continue;
     pos=at+token.length;
     for(let n=parent;n&&n!==root;n=n.parentElement){
       if(!bounds.has(n))bounds.set(n,[offsets[at],offsets[pos-1]+1]);
       else bounds.get(n)[1]=offsets[pos-1]+1
     }
   }
   const result=[],counters=new Map();
   for(const [n,[start,end]] of bounds){
     const tag=n.tagName.toLowerCase(),css=getComputedStyle(n);
     const emit=(type,arg)=>result.push(arg==null?[start,end,type]:[start,end,type,arg]);
     if(tag==='li'){
       const list=n.parentElement;
       let marker='•';
       if(list.tagName==='OL'){
         const number=n.hasAttribute('value')?n.value:counters.get(list)??(list.hasAttribute('start')?list.start:list.reversed?list.children.length:1);
         counters.set(list,number+(list.reversed?-1:1));marker=number+'.'
       }
       emit('item',marker)
     }
     if(/^h[1-6]$/.test(tag))emit('heading',Number(tag[1]));
     if(tag==='blockquote')emit('quote');
     if(tag==='pre')emit('pre');
     if(tag==='code'&&!n.closest('pre'))emit('code');
     if(tag==='a'&&n.hasAttribute('href')){
       try{
         const u=new URL(n.href);
         if(['https:','http:'].includes(u.protocol)&&!u.username&&!u.password&&u.href.length<=4096)emit('link',u.href)
       }catch{}
     }
     if(Number(css.fontWeight)>=500&&Number(css.fontWeight)!==Number(getComputedStyle(n.parentElement).fontWeight))
       emit('weight',Number(css.fontWeight));
     if(css.fontStyle==='italic'&&getComputedStyle(n.parentElement).fontStyle!=='italic')emit('em');
     if(css.textDecorationLine.includes('line-through'))emit('del');
     if(css.textDecorationLine.includes('underline')&&tag!=='a')emit('underline');
   }
   return result
 }
 __CHOICE__
 __SCHEDULE__
 const texts=[],styles=[],choices=[],controls=[],corners=[],linkCards=[],nodes=[],seen={image:[],video:[]};
 function entry(el,kind,index){
   nodes.push({el,kind,index})
 }
 users.slice(1).forEach((el,i)=>entry(el,'follow',i));
 for(const el of bubbles){
   const text=bodyText(el),group=choiceGroup(el);
   if(group){
     choices.push(texts.length);
     controls.push({target:texts.length,...group})
   }
   if(text||group){
     entry(el,'text',texts.length);
     texts.push(text);styles.push(marks(el,text));
     let card=scheduleCard(el);
     if(el.matches('a[href]')){
       try{
         const u=new URL(el.href);
         if(['https:','http:'].includes(u.protocol)&&!u.username&&!u.password&&u.href.length<=4096)
           card={kind:'site',href:u.href}
       }catch{}
     }else if(!card){
       // A platform action (e.g. plan upgrade) is not a quick reply.
       const actions=[...el.querySelectorAll('button[data-pel-click="text_with_button_click"]')].filter(owned);
       const labels=actions.map(x=>x.innerText.trim()).filter(Boolean);
       if(labels.length)card={kind:'action',labels,path:/^\/thread\/[a-zA-Z0-9_-]+$/.test(location.pathname)?location.pathname:'/'}
     }
     linkCards.push(card);
     const css=getComputedStyle(el);
     const compact=v=>/^(?:min\()?6px\b/.test(v);
     corners.push([compact(css.borderTopLeftRadius),compact(css.borderBottomLeftRadius)])
   }
   if(el.matches('[role=button]')&&el.querySelector('img')&&/(空间|Space)$/i.test(el.innerText.trim()))
     entry(el,'space',null)
 }
 const media='[data-testid^=hatch-chat-attachment-presentation-video],[data-hatch-video-wrapper],[class*=hatch-agent-bubble-bg] video,[data-message-author-role=assistant] video';
 const image='[data-testid^=hatch-chat-attachment-presentation-image] img,img[data-testid^=hatch-chat-attachment-presentation-image]';
 const cards='[data-testid^=hatch-chat-attachment-presentation-file],[data-testid^=hatch-chat-attachment-presentation-audio]';
 for(const el of document.querySelectorAll([media,image,cards].join(','))){
   if(!owned(el))continue;
   if(el.matches(cards)){entry(el,el.dataset.testid.includes('-audio')?'audio':'file',null);continue}
   const kind=el.matches(image)?'image':'video';
   if(kind==='video'&&el.parentElement.closest(media))continue;
   const player=kind==='image'||el.matches('video')?el:el.querySelector('video');
   const poster=el.querySelector('img');
   const src=player?.currentSrc||player?.src||player?.querySelector('source')?.src||'',cover=poster?.currentSrc||poster?.src||'';
   if(!src&&!cover)continue;
   const group=seen[kind];
   let i=group.findIndex(a=>src&&a.src?a.src===src:cover&&a.cover===cover);
   if(i<0){i=group.length;group.push({src,cover})}
   entry(el,kind,i)
 }
 nodes.sort((a,b)=>a.el===b.el?0:(a.el.compareDocumentPosition(b.el)&4)?-1:1);
 const order=nodes.map(n=>[n.kind,n.index]);
 const layout={styles,order,choices,controls,corners};
 // Native time separators belong to message groups, including unsolicited
 // updates that arrive long after the original assistant response.
 const stamps=[],visited=new Set();
 for(const [i,{el,kind}] of nodes.entries()){
   const row=el.closest('[data-message-id][data-message-role=assistant]');
   if(!row||visited.has(row)||kind==='follow')continue;
   visited.add(row);
   let prev=row.previousElementSibling;
   if(visited.size===1&&keys[0]?.side&&prev===users[0])prev=prev.previousElementSibling;
   if(!prev||prev.hasAttribute('data-message-id'))continue;
   const label=prev.innerText?.trim();
   if((visited.size>1||keys[0]?.side)&&label?.length<=48&&/\d{1,2}:\d{2}/.test(label)&&!prev.querySelector('button,a,img'))
     stamps.push([i,label])
 }
 if(stamps.length)layout.stamps=stamps;
 if(linkCards.some(Boolean))layout.cards=linkCards;
 const signature=selector=>[...document.querySelectorAll(selector)].filter(owned).map(n=>n.currentSrc||n.src||
    [n.dataset.testid,n.innerText,n.disabled,n.ariaDisabled,n.querySelector('[data-testid^="hatch-chat-file-card-"]')?.dataset.testid]);
 return {...binding,texts,layout,videoKeys:seen.video.map(v=>({src:v.src,poster:v.cover})),moods:reactions,images:signature('[data-testid^="hatch-chat-attachment-presentation-image"] img,img[data-testid^="hatch-chat-attachment-presentation-image"]'),
         widgets:signature('[data-testid^="hatch-chat-attachment-presentation-file"],[data-testid^="hatch-chat-attachment-presentation-audio"],[class*=hatch-agent-bubble-bg][role=button]:has(img)').concat(controls)};
})""".replace('__USERS__',TURN_USERS).replace('__CHOICE__',CHOICE_GROUP).replace('__SCHEDULE__',SCHEDULE_CARD).replace('__BODY__',CLEAN.split('var nonEmpty')[0]))


def reply_snapshot(page,keys,*,moods_only=False):
    args=json.dumps(keys)+(',true' if moods_only else '')
    result=page.js(REPLY_SNAPSHOT+'('+args+')',timeout=2 if moods_only else 4)
    if isinstance(result,dict):
        latest=result.pop('lastUser',None)
        if latest and result.get('thread'):
            result['proof']=thread_proof(result['thread'],latest)
    field='moods' if moods_only else 'texts'
    return result if isinstance(result,dict) and isinstance(result.get(field),list) else None


def message_moods(snapshot,posted_ids):
    # Transport IDs, not text, distinguish repeated and rejected follow-ups.
    ids=['',*posted_ids]
    return [dict(id=mid,text=emoji) for mid,emoji in zip(ids,snapshot.get('moods',[]))
            if isinstance(emoji,str) and emoji]


class InboxRequest(BaseModel):
    token: str = Field(min_length=24,max_length=64)
    revision: int = Field(ge=0)
    client: str = Field(default='',pattern=r'^[a-zA-Z0-9_-]{0,64}$')
    close: bool = False


class TurnVideos:
    """Track only this turn's verified cards, across live, final and passive reads."""
    def __init__(self, delivered=()):
        self.delivered=list(delivered or ())
        self.retry_at={}

    def index(self,card):
        src,poster=card.get('src'),card.get('poster')
        for i,old in enumerate(self.delivered):
            if src and old.get('src'):
                if src==old['src']:return i
            elif poster and poster==old.get('poster'):return i
        return -1

    def layout(self,snapshot,posted_ids=()):
        # The browser groups files in download order. Map visible positions
        # to those groups without returning private stream URLs to the client.
        layout=(snapshot or {}).get('layout')
        if not layout:return layout
        slots=[self.index(card) for card in snapshot.get('videoKeys',())]
        ids=list(posted_ids)
        order=[]
        for kind,i in layout['order']:
            if kind=='follow':
                if not isinstance(i,int) or not 0<=i<len(ids):continue
                i=ids[i]
            elif kind=='video' and isinstance(i,int) and 0<=i<len(slots):
                i=slots[i]
            order.append([kind,i])
        return dict(layout,order=order)

    def collect(self, turn, cards, stopped):
        for card in cards:
            if stopped():return
            src,poster=card.get('src'),card.get('poster')
            if self.index(card)>=0:
                continue
            key=(src,poster)
            if time.monotonic()<self.retry_at.get(key,0):continue
            if not src and turn.monitor.open:
                # The status dialog blocks clicks on poster-only cards. Close
                # just our task inspection, never touch the composer's Stop.
                turn.monitor.finish(False)
                turn.monitor.revisit=time.monotonic()+3
            video=take_video(turn.engine,card,stopped,turn.channel.hashes)
            if not video:
                # A half-mounted card must not hold up a different ready clip.
                self.retry_at[key]=time.monotonic()+8
                continue
            self.retry_at.pop(key,None)
            self.delivered.append(card)
            yield video


class LateReceipt(BaseModel):
    account: str = Field(min_length=1,max_length=256)
    delivery_id: str = Field(pattern=r'^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$')


class RecoveryRequest(LateReceipt):
    thread: str = Field(default='',pattern=r'^[a-zA-Z0-9_-]{0,160}$')


def receipt_path(media, request):
    # Never use a filename or account string supplied by a client as a path.
    key=hashlib.sha256(json.dumps([request.account,request.delivery_id]).encode()).hexdigest()
    return Path(media).resolve().parent/'studio-deliveries'/(key+'.json')


def remember_delivery(media,request,videos,thread='',**fields):
    # Only local file references and verified assistant results belong here.
    # Do not persist user prompts, page credentials or remote media URLs.
    path=receipt_path(media,request)
    path.parent.mkdir(exist_ok=True)
    if path.parent.resolve()!=path.parent:raise OSError('无效的接收目录')
    tmp=path.with_suffix('.'+secrets.token_hex(8)+'.tmp')
    try:
        with tmp.open('x',encoding='utf8') as file:
            json.dump(dict(videos=videos,thread=thread,**fields),file,ensure_ascii=False,separators=(",",":"))
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read_delivery(media,request):
    path=receipt_path(media,request)
    try:
        if path.resolve()!=path or path.stat().st_size>32*1024*1024:return {}
        data=json.loads(path.read_text(encoding='utf8'))
        for video in data['videos']:
            name=video['filename']
            if not re.fullmatch(r'[0-9a-f]{32}\.(mp4|webm|mov)',name) or video['url']!='/v1/media/'+name:return {}
            clip=Path(media).resolve()/name
            if clip.resolve()!=clip or not clip.is_file() or clip.stat().st_size!=video['bytes']:return {}
        return data
    except (OSError,ValueError,TypeError,KeyError):
        return {}


def markdown_refs(snapshot,account,thread):
    """Recoverable file references only, never copy raw widget payloads."""
    if not thread or (snapshot or {}).get('thread')!=thread:return []
    result=[]
    for item in snapshot.get('widgets') or []:
        if not isinstance(item,list) or len(item)!=5 or not str(item[0]).startswith('hatch-chat-attachment-presentation-file'):
            continue
        card=item[4]
        if not isinstance(card,str) or not re.fullmatch(r'hatch-chat-file-card-(?:[a-fA-F0-9]{2}){1,2048}',card):
            continue
        try:
            name=bytes.fromhex(card.rsplit('-',1)[1]).decode('utf8').split('/')[-1]
        except UnicodeDecodeError:
            continue
        if re.search(r'\.(?:md|markdown)$',name,re.I):
            result.append(dict(kind='markdown',name=name,origin=dict(account=account,thread=thread,card=card)))
    return result


class Inbox:
    """A finished turn can still receive messages. Keep its page on its owner
    thread, without holding a generation slot or an account lease."""
    def __init__(self,turn,snapshot,delivered):
        self.account=turn.engine.current_acc_id
        self.token=secrets.token_urlsafe(24)
        # Keep no encoded uploads, scheduler or request objects.
        from types import SimpleNamespace
        self.turn=SimpleNamespace(key=turn.key,posted=list(turn.posted),engine=turn.engine,
            channel=SimpleNamespace(hashes=set(turn.channel.hashes)),monitor=turn.monitor)
        self.keys=[turn.key,*turn.posted]
        self.snapshot=snapshot
        self.expected_proof=(snapshot or {}).get('proof')
        self.restored=False
        self.cursor=None
        self.moved=''
        self.verified_at=time.monotonic()
        self.delivery=None
        self.detached=False
        self.files=[]
        self.thread=(snapshot or {}).get('thread') or getattr(turn,'thread_id','')
        self.posted_ids=list(getattr(turn.channel,'posted_keys',{}))
        self.pending={mid:index for index,mid in enumerate(self.posted_ids,1)
                      if mid in turn.channel.pending and index<len(self.keys)}
        self.receipts={}
        self.videos=delivered if isinstance(delivered,TurnVideos) else TurnVideos(delivered)
        self.layout=self.videos.layout(snapshot,self.posted_ids)
        self.update={}
        self.revision=0
        self.changed_at={}
        self.next_task=0
        self.next_schedules=0
        self.active=time.monotonic()
        self.closed=threading.Event()
        self.lock=threading.Lock()
        self.readers={}

    def read(self,request):
        # A tab can change accounts without closing another tab's shared
        # native reader. Use the same liveness lease as listen(), never a
        # deadline for a reply. Old clients share the unnamed lease.
        with self.lock:
            self.active=time.monotonic()
            self.readers={k:v for k,v in self.readers.items() if self.active-v<=240}
            if request.close:
                self.readers.pop(request.client,None)
                if not self.readers:self.closed.set()
            elif not self.closed.is_set():
                self.readers[request.client]=self.active
            return dict(account=self.account,thread=self.thread,online=not self.closed.is_set() and time.monotonic()-self.verified_at<12,
                        **({'moved':self.moved} if self.moved else {}),
                        revision=self.revision,closed=self.closed.is_set(),
                        changes={k:v for k,v in self.update.items() if self.changed_at[k]>request.revision})

    def checkpoint(self):
        # Persist only the assistant-facing fields, never raw DOM/video URLs.
        if not self.delivery or not self.thread:return
        snap=self.snapshot or {}
        fields={}
        if snap.get('texts') and self.layout:
            fields.update(bubbles=snap['texts'],layout=self.layout)
        if snap.get('proof'):fields['proof']=snap['proof']
        documents=markdown_refs(snap,self.account,self.thread)
        if documents:fields['documents']=documents
        task=self.turn.monitor.last
        if task.get('task_state') and task.get('title'):
            fields['task']={k:task[k] for k in ('title','task_state','description','steps','schedule') if k in task}
            # A verified receipt can restore a late final step and its text
            # even when there is no separate attachment on that step.
            if task.get('details'):fields['task']['details']=task['details']
        try:
            remember_delivery(self.turn.engine.cfg.media_dir,self.delivery,self.files,self.thread,**fields)
        except OSError:
            pass  # A full disk must not interrupt the live reader.

    def sample(self):
        turn=self.turn
        snapshot=reply_snapshot(turn.engine.page,self.keys)
        if (snapshot is None or self.thread and snapshot.get('thread')!=self.thread or
                self.expected_proof and snapshot.get('proof')!=self.expected_proof):return
        self.verified_at=time.monotonic()
        previous=self.snapshot or {}
        change={}
        if self.pending:
            # Check receipts against the complete sequence, including duplicate
            # follow-ups, before marking a delayed reply as delivered.
            results=ordered_receipts(turn.engine.page,self.keys)
            if results:
                for mid,index in list(self.pending.items()):
                    reply=results[index]
                    receipt=reply.get('receipt')
                    if reply.get('reply') and not receipt:
                        self.receipts[mid]=dict(id=mid,state='sent')
                        self.pending.pop(mid)
                    elif receipt and receipt.get('state') in ('failed','unconfirmed'):
                        self.receipts[mid]=dict(id=mid,state='unknown',receipt=receipt)
                if self.receipts and list(self.receipts.values())!=self.update.get('acks'):
                    change['acks']=list(self.receipts.values())
        if not self.thread and snapshot.get('thread'):
            self.thread=change['thread']=snapshot['thread']
        if snapshot.get('moods',[])!=previous.get('moods',[]):
            change['moods']=message_moods(snapshot,self.posted_ids)
        if snapshot['texts'] and snapshot['texts']!=previous.get('texts'):
            change['bubbles']=snapshot['texts']
            if snapshot.get('proof'):
                change.update(thread=self.thread,proof=snapshot['proof'])
        # Make text, formatting and interactive choices available before
        # waiting on a separate image viewer, file download or movie.
        text_changed='bubbles' in change
        if text_changed and (snapshot.get('images') or snapshot.get('widgets') or snapshot.get('videoKeys')):
            self.publish(dict(change,layout=self.videos.layout(snapshot,self.posted_ids)))
            change={}
        if snapshot.get('images') and snapshot['images']!=previous.get('images'):
            images=turn.monitor.media.from_reply(turn.engine,self.keys,library_thread=self.thread)
            media=turn.monitor.media
            if images and images!=self.update.get('assets'):change['assets']=images
            if media.reply_pending!=self.update.get('image_pending',False) or images and 'assets' in change:
                change['image_pending']=media.reply_pending
            if images:
                change['library_pending']=media.library_pending
            if not images or media.reply_pending or media.library_pending or media.reply_sources!=snapshot['images']:
                snapshot['images']=previous.get('images')
        if snapshot.get('widgets') and snapshot['widgets']!=previous.get('widgets'):
            items=collect(turn.engine,self.closed,'',self.keys)
            if items:change['widgets']=items
            else:snapshot['widgets']=previous.get('widgets')
        turn.thread_id=self.thread
        for video in self.videos.collect(turn,chat_cards(turn),self.closed.is_set):
            change.setdefault('videos',list(self.update.get('videos',[]))).append(video)
            self.files.append(video)
        layout=self.videos.layout(snapshot,self.posted_ids)
        if layout is not None and (layout!=self.layout or 'bubbles' in change):
            change['layout']=layout
            self.layout=layout
        now=time.monotonic()
        task=turn.monitor.last
        # Long finished tasks can still have unread detail panes. Continue on
        # the same matched task after the bounded foreground read yields.
        due=now>=self.next_task and (task.get('task_state') in ('进行中','In progress')
                                     or getattr(turn.monitor,'pending',False))
        if (change or due) and task.get('title'):
            self.next_task=now+6
            # A separate reply may finish the task after the chat stream ends.
            # Resume only the matched panel, never an arbitrary recent task.
            try:
                fields=('title','description','steps','details','history','task_state','generating','schedule')
                updates=turn.monitor.finish_sample(self.closed) or {}
                if any(k in updates for k in fields):
                    change['task']={k:task[k] for k in fields if k in task}
            finally:
                turn.monitor.finish(False)
        self.snapshot=snapshot
        if (change or text_changed) and self.delivery and not self.restored:
            self.checkpoint()
        self.publish(change)

    def publish(self,change):
        if change and not self.closed.is_set():
            with self.lock:
                self.update={**self.update,**change}
                self.revision+=1
                self.changed_at.update(dict.fromkeys(change,self.revision))

    def listen(self,api):
        interval=.05
        while not self.closed.wait(interval):
            # This is a client liveness lease, not a generation deadline.
            # A connected workbench renews it even with no new messages.
            idle=time.monotonic()-self.active>240
            # A lost tab does not cancel an observed in-progress task.
            if idle and not (self.delivery and self.turn.monitor.last.get('task_state') in ('进行中','In progress')):break
            acc=api.store.get_account(self.account)
            if not acc or not acc.get('enabled',True) or api.engine.current_acc_id!=self.account:break
            try:
                if (self.restored or self.thread) and not api.engine.page.js(RECEIVER_READY,timeout=2):
                    self.verified_at=min(self.verified_at,time.monotonic()-13)
                    interval=2
                else:
                    before=self.verified_at
                    self.sample()
                    if self.cursor is not None and self.verified_at!=before and time.monotonic()>=self.next_schedules:
                        self.next_schedules=time.monotonic()+2
                        schedules=api.engine.page.js(SCHEDULE_RAIL,timeout=2)
                        if isinstance(schedules,dict) and schedules!=self.update.get('schedules'):
                            self.publish(dict(schedules=schedules))
                    interval=6 if idle else (.65 if self.verified_at!=before else 1)
            except Exception:
                # A temporary page read failure must not end a live subscription.
                interval=min(15,max(1,interval*2))
            # Restored readers can reopen from a verified cursor. The original
            # page may be the only anchor for a file-only send or a pending
            # task. Keep retrying it through a long outage while subscribed.
            if (self.restored or idle) and time.monotonic()-self.verified_at>35 and interval>=1:break


def after_previous(key,binding):
    """Never accept the already visible previous message as a new send."""
    if not isinstance(binding,tuple):return key
    last=binding[1]
    mid=last.get('messageId') if isinstance(last,dict) else None
    if not mid:return key
    return dict(key if isinstance(key,dict) else {'text':key},previousId=mid)


def native_events(turn,prompt,stop):
    """Send once. Only the page's activity and user cancellation end the active
    phase. A quiet interval transfers the page to the passive reader."""
    turn._poll_chat()
    turn._send(prompt)
    turn.key=after_previous(turn.key,getattr(turn,'binding',None))
    steady=None
    previous=None
    reminder=time.monotonic()+60
    check_media=check_text=0
    snapshot=None
    structure=None
    posted=0
    binding=None
    turn.channel.native_live=True
    while not stop.wait(.12):
        if turn.channel.cancelled is True:return
        try:
            turn._poll_chat()
        except TimeoutError:
            # This send is already on the page. Retry observation only.
            if not turn.thread_id:raise
            yield Activity(turn.engine,'正在重新读取 Muse 原会话',waiting=True)
            stop.wait(1)
            steady=None
            continue
        now=time.monotonic()
        current=(turn.observed,turn.snapshot)
        # The global last assistant text can still belong to the handoff
        # while Muse mounts the upload or adds a transcript. For captionless
        # uploads publish only the snapshot scoped to the ordered sends.
        sends=[turn.key,*(turn.posted if isinstance(turn.posted,list) else ())]
        scoped=any(isinstance(k,dict) and ('attachment' in k or 'previousId' in k) for k in sends)
        # Once anchored, never feed a global tail back into Turn.update.
        # It may lag the DOM, omit formatting or refer to another bubble.
        if scoped or structure is not None or current==turn.base:
            turn.snapshot=''
        if current!=previous or turn.native_busy:
            steady=None
        changed=current!=previous
        previous=current
        if now>=reminder:
            turn.latest={**(turn.latest or {}),'waiting':True}
            reminder=now+60
        if turn.latest or changed or turn.delivery_stopped:
            yield None
        if turn.delivery_stopped:return
        # A reaction belongs to the user's message. It can arrive before
        # the reply and must never count as a completed text or media reply.
        waiting=not turn.native_busy and not (turn.out or turn.snapshot=='\u2063')
        if now>=check_text or changed or (isinstance(turn.posted,list) and len(turn.posted)!=posted):
            posted=len(turn.posted) if isinstance(turn.posted,list) else 0
            check_text=now+.5
            try:
                snapshot=reply_snapshot(turn.engine.page,sends)
            except Exception:
                snapshot=None
            if snapshot and turn.thread_id and snapshot.get('thread',turn.thread_id)!=turn.thread_id:
                snapshot=None
            if snapshot is not None:
                if snapshot.get('thread'):
                    turn.thread_id=snapshot['thread']
                    # Save the verified binding before the last stream packet.
                    # Follow-ups can change the proof on this same thread.
                    proof=snapshot.get('proof')
                    if binding is None or proof and binding!=(turn.thread_id,proof):
                        binding=(turn.thread_id,proof)
                        yield Activity(turn.engine,thread=turn.thread_id,**({'proof':proof} if proof else {}))
                # TURN_USERS has verified the entire sequence, including
                # edits/follow-ups. Do not wait for the global poll's last
                # text/count to agree or for the task to finish.
                texts=snapshot.get('texts')
                if texts and snapshot.get('layout'):
                    layout=turn.videos.layout(snapshot,turn.channel.posted_keys)
                    full='\n\n'.join(texts)
                    old=turn.out
                    turn.current=texts[-1]
                    turn.prefix=full[:len(full)-len(turn.current)]
                    turn.count=turn.observed
                    turn.out=full
                    if full!=old:
                        steady=None
                        yield Revision(full[len(old):] if full.startswith(old) else suffix(old,full),full)
                    if structure!=(texts,layout):
                        structure=(texts,layout)
                        yield Activity(turn.engine,bubbles=texts,layout=layout)
                moods=message_moods(snapshot,turn.channel.posted_keys)
                if moods!=turn.moods:
                    turn.moods=moods
                    yield Activity(turn.engine,moods=moods)
        # Media polling is independent of text snapshots. A new text
        # reply still gets the normal quiet interval before passive reads.
        if now>=check_media:
            check_media=now+(.5 if scoped else 1 if waiting else 1.5)
            cards=chat_cards(turn)
            if waiting and not turn.out:
                reply=any((snapshot or {}).get(k) for k in ('texts','images','widgets'))
                if (reply or cards) and turn.channel.seal_if_empty():return
            elif cards:
                for video in turn.videos.collect(turn,cards,stop.is_set):
                    yield Activity(turn.engine,'视频已取回',video=video)
        if turn.native_busy or waiting:continue
        if steady is None:steady=now
        if now-steady>=1.2 and turn.channel.seal_if_empty():return


def chat_scheduler(api, inboxes=None):
    from delivery import quota_memory, record_lease_use
    memory=quota_memory(api)

    def attempts(prompt,timeout,account_id,images,stop,passive,emit):
        relay=ChatRelay(prompt)
        if getattr(prompt,'listen',False):relay.progress=emit
        # The compatibility endpoint rotates a candidate before acquiring the
        # real lease. Preserve conversation affinity, never force a busy owner.
        account_id=getattr(prompt,'preferred_account',None) or account_id
        # No caption or history can explain a file-only reply on a different
        # account. Wait for the owner instead of sending unbound originals.
        pinned=getattr(prompt,'schedule_account','') or (prompt.owner if isinstance(prompt,NativePrompt) and
                getattr(prompt,'previous_thread','') and not prompt.current else None)
        token=_chat_relay.set(relay)
        tried=set()
        switches=0
        auth_retry=False
        last=None
        deadline=time.monotonic()+timeout
        try:
            limit=len(api.store.accounts)
            while len(tried)<limit and not stop.is_set():
                left=deadline-time.monotonic()
                if left<=0:
                    if not getattr(prompt,'listen',False):break
                    yield Activity(api.engine,'等待空闲账号',waiting=True,account='')
                    left=60
                    deadline=time.monotonic()+left
                resources=['chat']
                if isinstance(prompt,NativePrompt) or relay.uploads or images:
                    resources.append('upload')
                if relay.resource=='image':
                    resources.append('image')
                excluded=tried.copy()
                for resource in resources:
                    excluded.update(memory.blocked(resource))
                if relay.resource=='video':
                    excluded.update(a['id'] for a in api.store.accounts if api.store.is_video_cooling(a))
                if pinned and not any(a['id']==pinned and a.get('enabled',True) and a.get('cookies')
                                      and pinned not in excluded for a in api.store.accounts):
                    if last:break
                    yield Activity(api.engine,'原会话账号暂不可用',account=pinned,not_sent=True,closed=True)
                    raise api.MuseGenerationError('工作台未发送附件。原 Muse 会话账号暂不可用，请稍后重试。')
                if not any(a.get('enabled',True) and a.get('cookies') and a['id'] not in excluded
                           for a in api.store.accounts):
                    break
                first=not tried
                try:
                    manual=getattr(prompt,'temporary_account','')
                    target=manual if first and manual and manual not in excluded and any(
                        a['id']==manual and a.get('enabled',True) and a.get('cookies') for a in api.store.accounts) else None
                    acc=api.ACCOUNT_POOL.acquire(account_id=pinned or target,preferred_id=account_id if first else None,
                        rotate=not first,force_rotate=not first,record_use=False,
                        extra_exclude=excluded,timeout=min(left,1))
                except api.MuseGenerationError as exc:
                    if '等待空闲账号超时' in str(exc):
                        continue
                    raise
                aid=acc['id']
                # No browser or proxy is bound yet. Return a stale lease before
                # reporting an assignment or touching the previous owner's page.
                if (memory.cooling(aid,*resources) or
                        relay.resource=='video' and api.store.is_video_cooling(acc)):
                    api.ACCOUNT_POOL.release(aid)
                    continue
                try:
                    if aid in excluded or (pinned and aid!=pinned):
                        break
                    tried.add(aid)
                    selected=getattr(api,'_mv_manual',None)
                    if selected and selected.account==manual and aid!=manual:
                        selected.moved=aid
                    relay.sent=relay.delivered=False
                    relay.inbox=None
                    if stop.is_set():
                        return
                    yield Activity(api.engine,'正在接续任务' if switches else '正在准备工作区',
                        account=aid,assignment=dict(account=aid,attempt=len(tried),at=time.time(),quota=switches),
                        unsent=relay.unsent)
                    relay.unsent=[]
                    if stop.is_set():
                        return
                    acc=record_lease_use(api,acc)
                    api._bind_account_proxy(acc)
                    acc=api._renew_and_persist(aid,wake_vm=True,force=not first) or acc
                    if stop.is_set():
                        return
                    api.engine.start()
                    left=deadline-time.monotonic()
                    if left<=0:
                        if not getattr(prompt,'listen',False):break
                        yield Activity(api.engine,'正在准备工作区',waiting=True,account=aid)
                        left=60
                        deadline=time.monotonic()+left
                    files=[]
                    for piece in api.engine.chat_stream(acc['cookies'],relay.prompt(aid),acc.get('cookies_exp'),
                            left,account_id=aid,stop_event=stop,reference_images=images):
                        if stop.is_set():
                            if not getattr(prompt,'listen',False):return
                            if isinstance(piece,Activity) and piece.info.get('video'):
                                files.append(piece.info['video'])
                            continue
                        if isinstance(piece,Activity) and piece.info.get('video'):
                            files.append(piece.info['video'])
                            # A validated video on this exact page is fresher
                            # evidence than the account's estimated reset date.
                            relay.delivered=True
                            try:
                                api.store.record_video_success(aid)
                            except OSError:
                                # A bookkeeping failure must not hide the file.
                                api.log.warning('未能写入本轮视频额度记录')
                        elif isinstance(piece,Widgets):
                            relay.delivered=True
                        yield piece
                    if not stop.is_set():
                        api.store.mark(aid,True,'')
                        api._sync_cookies(aid)
                    if relay.inbox and inboxes is not None:
                        listener=relay.inbox
                        delivery_id=getattr(prompt,'delivery_id','')
                        if delivery_id and listener.account==aid and listener.thread:
                            listener.delivery=LateReceipt(account=aid,delivery_id=delivery_id)
                            listener.files=files
                            if files or listener.snapshot or listener.turn.monitor.last.get('task_state'):
                                listener.checkpoint()
                        with inbox_lock:
                            for other in inboxes.values():
                                # A different thread can still deliver a late file.
                                if other.account==aid and other.cursor is None and (not other.delivery or
                                        (other.thread and other.thread==listener.thread)):
                                    other.closed.set()
                            inboxes[listener.token]=listener
                        passive.append(listener)
                        if not stop.is_set():yield Activity(api.engine,closed=True,inbox=listener.token)
                    return
                except api.MuseQuotaExhaustedError as exc:
                    if stop.is_set() or relay.delivered:
                        return
                    last=exc
                    reason=str(exc)
                    if re.search(r'视频|video',reason,re.I) and not re.search('上传|upload',reason,re.I):
                        relay.resource='video'
                        api._record_generation_failure(acc,exc,kind='video')
                    else:
                        if re.search(r'上传|文件|附件|upload|file',reason,re.I):
                            kind='upload'
                        elif re.search(r'图片|图像|绘图|image',reason,re.I):
                            kind=relay.resource='image'
                        else:
                            kind='chat'
                        memory.record(kind,aid)
                    if pinned:break
                    switches+=1
                    yield Activity(api.engine,'额度不足，正在交接任务',account=aid,handoff=True)
                except api.MuseAuthError as exc:
                    api.store.mark(aid,False,str(exc))
                    if relay.sent or auth_retry:
                        raise api.MuseGenerationError(str(exc)) from exc
                    last=exc
                    auth_retry=True
                finally:
                    try:
                        if not passive:api.engine.close_current_page()
                    finally:
                        try: api._clear_account_proxy()
                        finally: api.ACCOUNT_POOL.release(aid)
            if not stop.is_set():
                if last:
                    raise api.MuseGenerationError(str(last)) from last
                raise api.MuseGenerationError('没有可用的对话账号，可能正在等待额度恢复或账号空闲。')
        finally:
            _chat_relay.reset(token)
            relay.cleanup()

    inbox_lock=getattr(api,'_mv_inbox_lock',None) or threading.Lock()
    def safe_chat_stream(cookies,prompt,expires,timeout,account_id,reference_images=None):
        # The Starlette iterator can move across threads. Keep browser operations
        # on one thread and release its lease when the reader disconnects.
        events=queue.Queue(maxsize=100)
        stop=threading.Event()
        disconnected=threading.Event()
        def emit(item):
            # User cancellation still needs a terminal event for a connected
            # reader. Only a disconnected reader can abandon the queue.
            while not disconnected.is_set():
                try:
                    events.put(item,timeout=.2)
                    return
                except queue.Full:
                    pass
        def worker():
            nonlocal prompt,reference_images
            passive=[]
            try:
                deadline=time.monotonic()+timeout
                while not stop.is_set():
                    left=deadline-time.monotonic()
                    if left<=0:
                        if not getattr(prompt,'listen',False):
                            raise api.MuseGenerationError('等待对话并发槽位超时')
                        emit(Activity(api.engine,'等待空闲工作区',waiting=True,account=''))
                        left=60
                        deadline=time.monotonic()+left
                    if api.GEN_LOCK.acquire(timeout=min(1,left)):
                        break
                else:
                    return
                try:
                    for part in attempts(prompt,deadline-time.monotonic(),account_id,reference_images,stop,passive,emit):
                        emit(part)
                finally:
                    api.GEN_LOCK.release()
            except Exception as exc:
                emit(exc)
            finally:
                # The passive reader must not pin base64 uploads for its lifetime.
                prompt=reference_images=None
                emit(None)
                if passive:
                    listener=passive[0]
                    try:
                        listener.listen(api)
                    finally:
                        listener.closed.set()
                        with inbox_lock:inboxes.pop(listener.token,None)
                        api.engine.close_current_page()
        threading.Thread(target=worker,daemon=True).start()
        try:
            while True:
                part=events.get()
                if part is None:
                    return
                if isinstance(part,Exception):
                    raise part
                yield part
        finally:
            disconnected.set()
            stop.set()
    return safe_chat_stream


def video_wait_ended(text, followed):
    """Only extend a text poll while a previously observed render is pending."""
    # A failed attempt followed by an explicit in-progress retry is not final.
    # A suggestion to retry later is not an active retry.
    last_retry=list(re.finditer(r'(?:正在|已开始|已经开始)(?:重新生成|重试生成|重试制作|重试拍摄)',text))
    tail=text[last_retry[-1].end():] if last_retry else text
    if re.search(r'integrity_check_failed|model_overloaded|失败|拒绝|取消|无法|额度|未能|不支持|(?:没(?:有)?|未)生成成功|'
                 r'没有可播放(?:的)?成片|failed|cancelled|quota',tail,re.I):
        return True
    # An unrelated follow-up (e.g. a poem) can contain punctuation too.
    if followed:
        return bool(re.search(r'请(?:你)?(?:确认|选择)|需要你(?:确认|选择)|是否(?:继续|重试|生成|取消)',tail))
    return bool(re.search(r'是否|[?？]',tail))


class Turn:
    def __init__(self, engine):
        self.engine = engine
        self.count = None
        self.current = ''
        self.prefix = ''
        self.out = ''
        self.monitor = None
        self.latest = None
        self.base = None
        self.serial = 0
        self.channel = None
        self.hold_until = 0
        self.receipt = Receipt()
        self.next_receipt = 0
        self.key = ''
        self.thread_id = ''
        self.delivery_stopped = False
        self.relay = _chat_relay.get()
        self.confirmed = self.relay.confirmed if self.relay else None
        self.posted = []
        self.expect_video = False
        self.native_mode=False
        self.videos=TurnVideos()
        self.moods=[]
        self.next_video = 0
        self.heartbeat = 0
        self.card = None
        self.binding = None


    def __getattr__(self, key):
        return getattr(self.engine, key)

    def detach_reader(self):
        if self.thread_id and getattr(self.relay.original,'delivery_id',''):
            self.relay.inbox=Inbox(self,None,self.videos)
            self.relay.inbox.detached=True

    def _send(self, prompt):
        if self.relay:
            self.relay.sent=True
        if not isinstance(prompt,NativePrompt):
            return self.engine._send(prompt)
        if not self.channel:
            raise AttachmentError('附件会话尚未建立。')
        temp=tempfile.TemporaryDirectory(prefix='mv-original-',ignore_cleanup_errors=True)
        try:
            paths,_=stage_files(prompt.files,temp.name)
        except (ValueError,OSError):
            temp.cleanup()
            raise AttachmentError('附件无效，请核对文件名、大小或格式。') from None
        paths.extend(getattr(prompt,"extra_paths",()))
        self.channel.uploads[None]=(temp,paths)
        self.channel.hashes.update(digest for _,digest in paths)
        text=str(prompt)
        self.key={'caption':message_key(text)} if text else {'attachment':self.page.js(FILE_GROUPS+'.length')}
        send_files(self.engine,text,paths,self.channel.stop.is_set,self.binding)

    def _poll_chat(self):
        now=time.monotonic()
        changed=False
        if self.base is not None and self.key and now>=self.next_receipt and not self.out:
            self.next_receipt=now+.65
            # A later, unrelated user message must not hide a negative receipt.
            results=read_receipts(self.engine.page,[self.key,*self.posted])
            if results and all(item.get('current') for item in results):
                first=results[0]
                if first.get('reply') or first.get('receipt') or not first.get('later'):
                    changed=self.receipt.update(None if first.get('reply') else first.get('receipt'),now)
        self.delivery_stopped=self.receipt.terminal(now)
        ack=self.channel.deliver(self) if self.channel and not self.receipt.value else None
        updates=self.channel.refresh(self,self.confirmed) if self.channel else []
        if ack and ack['state']!='rejected':
            self.hold_until=time.monotonic()+(15 if ack['id'] in self.channel.uploads else 4)
            if ack['state']=='posted':
                self.posted.append(self.channel.last_posted_key)
        if updates and not self.channel.pending:
            self.hold_until=min(self.hold_until,time.monotonic()+1)
        self.observed, text, stop = self.engine._poll_chat()
        self.native_busy=stop or self.hold_until>time.monotonic()
        if self.receipt.value and self.base is not None:
            self.observed,text=self.base
        if self.hold_until>time.monotonic():
            stop=True
        if self.base is None:
            self.base = (self.observed,text)
        elif self.monitor:
            # Keep the original sender, deadline and retry policy. Wake its
            # generator on a status change even when the text is unchanged.
            announce=self.channel and not self.channel.announced
            if announce or ack or updates or changed or self.delivery_stopped or stop or self.serial or text and (self.observed,text)!=self.base:
                self.latest=self.monitor.sample() or {}
                action=self.latest.get('status','')
                if re.search(r'生成.{0,16}视频|视频生成中|拍摄视频|generating (?:a )?video|'
                             r'^(?:正在)?制作.{0,20}视频(?:中|素材|完成)?[.… ]*$',action,re.I):
                    self.expect_video=True
                if re.search(r'正在生成.{0,24}视频|视频.{0,8}(?:正在生成|生成中|生成好了)|已开始生成.{0,30}视频',text) and (self.observed,text)!=self.base:
                    self.expect_video=True
                if not self.native_mode and self.expect_video and not self.delivery_stopped and not self.card:
                    if now>=self.next_video:
                        self.next_video=now+(3 if stop else 1)
                        self.card=chat_card(self)
                    # Keep the same channel alive during a text-only follow-up.
                    # Never start another generation as a recovery action.
                    if (not self.card and now<self.video_deadline and not quota_notice(self.out)
                            and not video_wait_ended(text,bool(self.posted))):
                        stop=True
                if announce:
                    self.latest['channel']=self.channel.key
                    self.channel.announced=True
                if changed or self.delivery_stopped:
                    self.latest['receipt']=self.receipt.value
                if self.delivery_stopped:
                    self.latest['closed']=True
                if ack or updates:
                    self.latest['acks']=([ack] if ack else [])+updates
                # The native text poll exits after 1500 unchanged snapshots
                # even with Stop visible. During an observed video job, wake
                # that iterator without emitting text or extending its deadline.
                wake=self.expect_video and stop and now<self.video_deadline and now>=self.heartbeat
                if self.latest or wake:
                    self.heartbeat=now+12
                    self.serial+=1
                    self.snapshot=text if (self.observed,text)!=self.base else ''
                    return self.observed, '\u2063'+str(self.serial), True
                if self.serial and (self.observed,text)==self.base and not self.out:
                    return self.observed,'',stop
        # Native polling skips equal snapshots even when the DOM count changes.
        if self.count is not None and text == self.current:
            self.count = max(self.count, self.observed)
        self.snapshot = text
        return self.observed, text, stop

    def update(self, count, text):
        if not text or (self.count is not None and count < self.count):
            return None
        if self.count is not None and count > self.count:
            # A genuine new bubble follows the old one. A duplicated bubble or
            # a cumulative replacement is still part of the current answer.
            if not (text == self.current or
                    (len(self.current) >= 16 and text.startswith(self.current))):
                self.prefix = self.out + '\n\n'
        self.count, self.current = count, text
        full = self.prefix + text
        old = self.out
        if full == old:
            return None
        self.out = full
        if full.startswith(old):
            return full[len(old):]
        return Revision(suffix(old, full), full)


# A handoff posts an envelope, not just the last instruction. Keep only a
# digest of the latest confirmed visible user bubble, never its private history.
def plain_user(text):
    return re.sub(r'^\s*(?:你|您|You)\s*[:：][ \t]*\n+','',text,flags=re.I)


def thread_proof(thread,text):
    body=plain_user(text).replace('\r\n','\n')
    return hashlib.sha256((thread+'\n'+body).encode()).hexdigest()


LAST_USER = (r"""(()=>{
 __SELECTORS__
 const users=[...document.querySelectorAll(user)].filter(e=>!e.closest(outside)&&e.getClientRects().length);
 const last=users.at(-1);
 const files=__FILES__.filter(e=>!e.closest(outside)&&e.getClientRects().length);
 const file=files.at(-1);
 const gap=__USER_GAPS__([...users,...files]).at(-1);
 if(gap&&(!last||(last.compareDocumentPosition(gap)&4))&&(!file||(file.compareDocumentPosition(gap)&4)))return null;
 const identify=(el,info)=>{
   const id=el.closest('[data-message-id]')?.dataset.messageId;
   if(id)info.messageId=id;
   return info
 };
 if(file&&file===last)return identify(file,{file:true,text:last.innerText});
 if(file&&(!last||(last.compareDocumentPosition(file)&4)))return identify(file,{file:true});
 return last?identify(last,{text:last.innerText}):null
})()""".replace('__SELECTORS__',USER_SELECTORS).replace('__FILES__',FILE_GROUPS).replace('__USER_GAPS__',USER_GAPS))


def matches_thread(last, thread, expected, proof):
    if not isinstance(last,dict):
        return False
    if not proof and not expected:
        return last.get('file') is True
    text=last.get('text')
    if not isinstance(text,str) or not text.strip():
        return False
    if proof:
        return thread_proof(thread,text)==proof
    # Legacy records. Only unwrap our own exact historical context envelope.
    # A quotation of the instruction somewhere in history is never a match.
    body=plain_user(text).replace('\r\n','\n')
    key=''.join(expected.split())
    if not key:return False
    if ''.join(body.split())==key:return True
    if body.startswith('历史对话（仅作上下文）\n'):
        _,sep,current=body.rpartition('\n\n当前要求（优先）：')
        return bool(sep and ''.join(current.split())==key)
    # Muse may prefix a caption with a voice transcript.
    parts=re.split(r'\n(?:[ \t]*\n)+',body)
    remaining=len(key)
    for part in reversed(parts):
        value=''.join(part.split())
        remaining-=len(value)
        if remaining<0 or not key.startswith(value,remaining):return False
        if not remaining:return True
    return False


class ThreadNotVerified(RuntimeError):
    pass


def restore_thread(engine, original, stop):
    """Require the exact account, route and last user message before sending."""
    thread=getattr(original,'previous_thread','')
    if not thread:return
    if getattr(original,'owner',None)!=engine.current_acc_id:
        if isinstance(original,NativePrompt) and not original.current:
            raise ThreadNotVerified('工作台未发送附件。原 Muse 会话账号已变更。')
        return
    if not re.fullmatch(r'[a-zA-Z0-9_-]{1,160}',thread) or thread=='new':
        raise ThreadNotVerified('工作台未发送消息。原 Muse 会话标识无效。')
    target='https://muse.ai/thread/'+thread
    page=engine.page
    check='location.origin+location.pathname==='+json.dumps(target)+' && !!document.querySelector("textarea") && '+LAST_USER
    # Keep the browser check and the click bound to the same route and bubble.
    # Never retry a submit. Navigation recovery is confined to this preflight.
    def read():
        try:
            return page.js(check,timeout=2)
        except Exception:
            return None  # Navigation replaces Chromium's execution context.

    def matches(last):
        return matches_thread(last,thread,original.previous_send,getattr(original,'previous_proof',''))

    def require_owner():
        if engine.current_acc_id!=original.owner or engine.page is not page:
            raise ThreadNotVerified('工作台未发送消息。原 Muse 会话账号或页面已变更。')

    def navigate():
        require_owner()
        try:
            response=page.send('Page.navigate',{'url':target},timeout=8)
            result=response.get('result',response) if isinstance(response,dict) else {}
            return isinstance(result,dict) and bool(result.get('errorText'))
        except Exception:
            # A navigation response can time out while the page is mounting.
            return True

    if stop.is_set():return
    failed=False
    if not matches(read()) and not stop.is_set():
        failed=navigate()
    reminder=time.monotonic()+25
    conflict=None
    while not stop.is_set():
        require_owner()
        now=time.monotonic()
        if now>=reminder:
            # An interactive turn has a stop control and a progress channel.
            # A background reader has its own retry loop and must release its slot.
            if not preflight_wait(engine,'正在等待原 Muse 会话就绪，尚未发送'):
                raise ThreadNotVerified('工作台未能核对原 Muse 会话，消息未发送。请检查原对话后重试。')
            reminder=now+25
            try:
                state=page.js(THREAD_STATE.replace('__TARGET__',json.dumps(target)),timeout=2)
            except Exception:
                state=None
            if stop.is_set():return
            if state=='login':
                raise ThreadNotVerified('工作台未发送消息。请先在 Muse 恢复原账号登录。')
            if state in ('failed','redirect') or (failed and state=='empty'):
                failed=navigate()
                conflict=None
                continue
        last=read()
        if isinstance(last,dict) and ('text' in last or last.get('file') is True):
            try:
                ready=engine._wait_ws_ready(page,timeout=2)
            except Exception:
                ready=False
            if ready and not stop.is_set() and last==read():
                require_owner()
                if matches(last):
                    return '('+check+')',last
                # A different, fully mounted message is evidence of a conflict.
                # Empty history, a missing composer and a busy socket are not.
                if conflict is None or last!=conflict[0]:
                    conflict=(last,now)
                elif now-conflict[1]>=3:
                    raise ThreadNotVerified('工作台未发送消息。Muse 原会话的最新用户消息已变化，请先核对。')
            else:
                conflict=None
        else:
            conflict=None
        stop.wait(.25)


THREAD_STATE="""(()=>{
    if(document.documentURI.startsWith('chrome-error:'))return 'failed';
    if(document.readyState!=='complete'||!navigator.onLine)return 'loading';
    if(location.origin==='https://muse.ai'&&/^\\/(login|sign-in)(\\/|$)/.test(location.pathname))return 'login';
    if(location.origin+location.pathname!==__TARGET__)return 'redirect';
    return document.querySelector('textarea')?'ready':'empty'
})()"""


RECEIVER_READY="""location.origin==='https://muse.ai' && navigator.onLine &&
    !!document.querySelector('textarea') && document.readyState==='complete' &&
    !document.querySelector('[data-hatch-shell-hydration-state]:not([data-hatch-shell-hydration-state="hydrated"])') &&
    ![...document.querySelectorAll('[class*="status-avatar"]')].some(n=>/Connecting|正在连接|重连/i.test(n.innerText))"""


class MainRequest(BaseModel):
    account: str = Field(min_length=1,max_length=256)
    cursor: str | None = Field(default=None,max_length=256)
    manual: bool = False


class ConnectRequest(LateReceipt):
    thread: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,160}$')
    proof: str = Field(pattern=r'^[a-f0-9]{64}$')
    keys: list[str] = Field(min_length=1,max_length=101)
    posted: list[str] = Field(default_factory=list,max_length=100)



# The newest native side chat is independent of the main chat. Only the first
# official row is eligible. Read the actual route *after* navigation and keep
# both its thread and last user message pinned for each sample.
LATEST_SIDE = r"""(()=>{
 if(location.origin!=='https://muse.ai'||!navigator.onLine||document.querySelector('[role=dialog]'))return null;
 const visible=n=>n?.getClientRects().length&&!n.closest('[hidden],[aria-hidden=true]');
 const panel=document.querySelector('[data-testid=hatch-side-chats-panel-content]');
 if(!visible(panel)){
   const open=document.querySelector('[data-testid=hatch-chat-switcher-trigger]');
   if(visible(open))open.click();
   return null
 }
 const first=[...panel.querySelectorAll('[data-testid=hatch-thread-row][data-slot=context-menu-trigger]')].find(visible);
 if(!first)return null;
 if(first.getAttribute('aria-current')!=='page'){first.click();return null}
 const thread=location.pathname.match(/^\/thread\/([a-zA-Z0-9_-]{1,160})$/)?.[1];
 if(!thread||thread==='new')return null;
 const messages=[...document.querySelectorAll('[data-message-id][data-message-role]')].filter(n=>visible(n)&&
   !n.closest('aside,nav,dialog,[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]'));
 const user=messages.findLast(n=>n.dataset.messageRole==='user');
 if(!user)return null;
 __CARD__
 const scheduled=messages.some(n=>n.dataset.messageRole==='assistant'&&(user.compareDocumentPosition(n)&4)&&scheduleCard(n));
 const prompt=user.querySelector('[class*=chat-user-bubble],[class*=hatch-user-bubble-bg]')?.innerText;
 return {thread,user:user.dataset.messageId,last:messages.at(-1).dataset.messageId,scheduled,prompt}
})()""".replace('__CARD__',SCHEDULE_CARD)


def observe_latest(api,parent,inboxes,lock):
    """Read-only companion. Never navigate a page that is receiving a turn."""
    from types import SimpleNamespace
    engine=api.engine
    previous=None
    child=None
    anchors={}
    def detach():
        nonlocal child
        if child:
            child.closed.set()
            with lock:inboxes.pop(child.token,None)
            child=None
    def connected():
        return not (parent.closed.is_set() or parent.moved or time.monotonic()-parent.active>240)
    while connected():
        try:
            acc=api.ACCOUNT_POOL.acquire(account_id=parent.account,record_use=False,timeout=3)
            try:
                if acc['id']!=parent.account or not acc.get('enabled',True):return
                api._bind_account_proxy(acc)
                engine.start()
                engine.ensure_page(acc['cookies'],acc.get('cookies_exp'),account_id=parent.account)
            finally:
                api.ACCOUNT_POOL.release(acc['id'])
            if engine.current_acc_id!=parent.account:return
            engine.page.send('Page.navigate',{'url':'https://muse.ai/'})
            if not engine._wait_ws_ready(engine.page,timeout=12):raise TimeoutError()
            candidate=None
            while connected() and not parent.closed.wait(.65):
                if engine.current_acc_id!=parent.account:return
                page=engine.page
                info=page.js(LATEST_SIDE,timeout=3)
                if not isinstance(info,dict) or not info.get('thread'):
                    candidate=None
                    continue
                key=(info['thread'],info['user'])
                if key!=candidate:
                    candidate=key
                    continue  # let the newly selected row finish mounting
                proof=thread_proof(key[0],info['prompt']) if info.get('prompt') else ''
                with lock:
                    bound=any(w.account==parent.account and w.thread==key[0] and w.delivery and
                              not w.closed.is_set() and (not proof or not w.expected_proof or w.expected_proof==proof)
                              for w in inboxes.values())
                if bound:
                    detach()
                    previous=key
                    continue
                if not child or child.closed.is_set() or previous!=key:
                    detach()
                    # Start ordinary chats at the high-water mark. For a native
                    # schedule restore its own latest turn, including the card.
                    if len(anchors)>128:anchors.pop(next(iter(anchors)))
                    anchor=anchors.setdefault(key,key[1] if info.get('scheduled') or previous and key!=previous else info['last'])
                    selector=dict(after=anchor,side=key[0],user=key[1])
                    turn=SimpleNamespace(key=selector,engine=engine,thread_id=key[0],posted=[],
                        channel=SimpleNamespace(hashes=set(),posted_keys={}),monitor=Monitor(engine,''))
                    child=Inbox(turn,None,[])
                    child.restored=True
                    previous=key
                    with lock:inboxes[child.token]=child
                    parent.publish(dict(side=dict(thread=key[0],anchor=anchor,token=child.token,proof=proof)))
                child.sample()
        except Exception:
            # Retry only this reader. Never resend a chat or schedule command.
            if not connected():return
        finally:
            detach()
            try:engine.close_current_page()
            finally:api._clear_account_proxy()
        parent.closed.wait(6)


def install_connections(api,inboxes):
    """Restore only the workbench's bound conversation. No generation or rotation."""
    from types import SimpleNamespace
    lock=api._mv_inbox_lock=threading.Lock()
    opening={}

    def open_page(req,ready):
        engine=api.engine
        listener=None
        try:
            acc=api.ACCOUNT_POOL.acquire(account_id=req.account,record_use=False,timeout=3)
            try:
                if acc['id']!=req.account or not acc.get('enabled',True):return
                api._bind_account_proxy(acc)
                engine.start()
                engine.ensure_page(acc['cookies'],acc.get('cookies_exp'),account_id=req.account)
            finally:
                api.ACCOUNT_POOL.release(acc['id'])
            stop=threading.Event()
            if engine.current_acc_id!=req.account:return
            main=isinstance(req,MainRequest)
            if main:
                page=engine.page
                page.send('Page.navigate',{'url':'https://muse.ai/'})
                deadline=time.monotonic()+20
                while time.monotonic()<deadline:
                    try:
                        if (page.js("location.pathname==='/'",timeout=2) and engine._wait_ws_ready(page,timeout=2)
                                and page.js(RECEIVER_READY,timeout=2)):break
                    except Exception:pass
                    stop.wait(.25)
                else:return
                cursor=req.cursor
                if cursor is None:
                    # Wait for history to mount before taking the high-water mark.
                    last=None
                    while time.monotonic()<deadline:
                        cursor=page.js("""[...document.querySelectorAll('[data-message-id]')].filter(
                            e=>!e.closest('aside,nav,dialog,[data-testid^=hatch-side-chats]')).at(-1)?.dataset.messageId||''""",timeout=2)
                        if cursor==last and (cursor or time.monotonic()+16>=deadline):break
                        last=cursor
                        stop.wait(.45)
                    if not isinstance(cursor,str):return
                keys=[{'after':cursor}]
                # Hydration makes the composer available before the saved
                # message is mounted. Do not discard the cursor or start over.
                while True:
                    if engine.current_acc_id!=req.account:return
                    snap=reply_snapshot(page,keys)
                    if snap is not None:break
                    if time.monotonic()>=deadline:return
                    stop.wait(.35)
            else:
                restore_thread(engine,SimpleNamespace(owner=req.account,previous_thread=req.thread,
                    previous_send='',previous_proof=req.proof),stop)
                keys=[{'caption':key} for key in req.keys]
                snap=reply_snapshot(engine.page,keys)
                if not snap or snap.get('thread')!=req.thread or snap.get('proof')!=req.proof:return
            turn=SimpleNamespace(engine=engine,key=keys[0],posted=keys[1:],thread_id='' if main else req.thread,
                channel=SimpleNamespace(hashes=set(),posted_keys=[] if main else req.posted,pending={}),monitor=Monitor(engine,''))
            listener=Inbox(turn,snap if main and req.cursor is None else None,[])
            if main:listener.cursor=cursor
            else:
                listener.expected_proof=req.proof
                listener.delivery=LateReceipt(account=req.account,delivery_id=req.delivery_id)
            listener.restored=True
            with lock:
                if existing(req):return
                inboxes[listener.token]=listener
                opening.pop(slot(req),None)
            ready.set()
            if main and hasattr(api,'store'):
                threading.Thread(target=observe_latest,args=(api,listener,inboxes,lock),daemon=True).start()
            listener.listen(api)
        except Exception:
            # A failed read must never start another send or expose browser data.
            pass
        finally:
            with lock:
                if listener:
                    listener.closed.set()
                    if getattr(api,'_mv_manual',None) is listener:api._mv_manual=None
                    inboxes.pop(listener.token,None)
                if opening.get(slot(req)) is ready:opening.pop(slot(req))
                ready.set()
            try:engine.close_current_page()
            finally:api._clear_account_proxy()

    def slot(req):
        return (req.account,'main',req.cursor) if isinstance(req,MainRequest) else (req.account,req.thread,req.delivery_id)

    def existing(req):
        if isinstance(req,MainRequest):
            return next((w for w in list(inboxes.values()) if not w.closed.is_set() and
                w.account==req.account and w.cursor is not None and (req.cursor is None or req.cursor==w.cursor)),None)
        return next((w for w in list(inboxes.values()) if not w.closed.is_set() and
            w.account==req.account and w.thread==req.thread and w.delivery and
            w.delivery.delivery_id==req.delivery_id and
            (w.snapshot or {}).get('proof',w.expected_proof)==req.proof),None)

    def obtain(body):
        with lock:
            listener=existing(body)
            if not listener:
                ready=opening.get(slot(body))
                if ready is None:
                    ready=opening[slot(body)]=threading.Event()
                    threading.Thread(target=open_page,args=(body,ready),daemon=True).start()
        if not listener:
            ready.wait(40)
            with lock:listener=existing(body)
        if not listener:raise HTTPException(409,'尚未连接原 Muse 会话。')
        if time.monotonic()-listener.verified_at>=12:
            raise HTTPException(409,'Muse 正在重新连接，请稍后再试。')
        return listener

    @api.app.post('/studio-chat/main',include_in_schema=False)
    def main(body:MainRequest,_=Depends(api.auth)):
        listener=obtain(body)
        if body.manual:
            with lock:
                listener.moved=''
                api._mv_manual=listener
        return dict(account=listener.account,inbox=listener.token,cursor=listener.cursor)

    @api.app.post('/studio-chat/connect',include_in_schema=False)
    def connect(body:ConnectRequest,_=Depends(api.auth)):
        if (body.thread=='new' or len(body.keys)!=len(body.posted)+1 or
                any(not k or len(k)>65536 for k in body.keys) or
                any(not re.fullmatch(r'[\w-]{1,80}',mid) for mid in body.posted)):
            raise HTTPException(400,'无法核对原会话。')
        listener=obtain(body)
        return dict(account=listener.account,thread=listener.thread,inbox=listener.token)


def install(api):
    engine = api.engine
    if getattr(engine, '_mv_replies', False):
        return
    from chat_documents import attach_markdown
    attach_markdown(api)
    install_composer(engine)
    original = type(engine)._chat_stream_turn
    channels={}
    inboxes={}
    install_connections(api,inboxes)
    install_schedules(api,inboxes)
    media={}

    @api.app.post('/studio-chat/recovered',include_in_schema=False)
    def recovered(body:RecoveryRequest,_=Depends(api.auth)):
        saved=read_delivery(api.CFG.media_dir,body)
        if body.thread and saved.get('thread')!=body.thread:saved={}
        # The client can miss the final SSE carrying the subscription token.
        # Require all three stable identifiers to rejoin a live reader.
        if body.thread:
            for listener in list(inboxes.values()):
                if (listener.delivery and listener.account==body.account and listener.thread==body.thread
                        and listener.delivery.delivery_id==body.delivery_id and not listener.closed.is_set()):
                    return dict(saved,thread=body.thread,inbox=listener.token)
        return saved

    @api.app.post('/studio-chat/inbox',include_in_schema=False)
    def read_inbox(body:InboxRequest,_=Depends(api.auth)):
        listener=inboxes.get(body.token)
        if not listener:return {'closed':True}
        return listener.read(body)

    api._mv_media_turn=lambda eng,timing,prompt,stop:MediaTurn(eng,timing,prompt,stop,channels,media)

    @api.app.get('/studio-chat/capabilities',include_in_schema=False)
    def capabilities(_=Depends(api.auth)):
        return {'original_files':True,'quota_handoff':True,'native_turn':True}

    @api.app.post('/studio-chat/files',include_in_schema=False)
    async def file_chat(body:FileTurn, _=Depends(api.auth)):
        return await native_turn(body)

    @api.app.post('/studio-chat/turn',include_in_schema=False)
    async def native_turn(body:NativeTurn, _=Depends(api.auth)):
        if any(m.get('role') not in ('user','assistant') or not isinstance(m.get('content'),str)
               for m in body.messages) or body.messages[-1]['role']!='user':
            raise HTTPException(422,'附件对话需要文字消息或空白说明。')
        req=api.ChatRequest(messages=body.messages,stream=True,timeout=body.timeout)
        current=caption=req.messages[-1].content
        if not caption.strip():current=caption=''
        if not caption and not body.files:
            raise HTTPException(422,'请提供消息或附件。')
        if caption and len(req.messages)>1:
            # Restore context on handoff or when answering an older question.
            # Separate historical context so old requests are never the final user turn.
            prior=api.build_chat_prompt(req.messages[:-1])
            if prior:
                caption='历史对话（仅作上下文）\n'+prior+'\n\n当前要求（优先）：'+caption
        # Reuse auth, scheduling, delivery, cancellation and SSE framing. Never
        # expose the tagged prompt or local paths on the public OpenAI API.
        prompt=NativePrompt(caption,body.files) if body.files else ContextPrompt(caption)
        prompt.listen=True
        prompt.delivery_id=body.delivery_id
        prompt.schedule_account=body.schedule_account
        prompt.temporary_account=body.temporary_account
        prompt.preferred_account=body.temporary_account or body.previous_account
        if body.previous_account and not body.detached:
            prompt.owner=body.previous_account
            prompt.previous_thread=body.previous_thread
            prompt.previous_send=body.previous_send
            prompt.previous_proof=body.previous_proof
            prompt.current=current
            prompt.choice_reply=bool(body.choice_reply and current and len(req.messages)>1)
        return await api.chat_completions(req.model_copy(update={'messages':[], 'prompt':prompt}))

    @api.app.get('/studio-task-media/{name}',include_in_schema=False)
    def task_media(name:str):
        from fastapi.responses import FileResponse
        from reply_widgets import TASK_NAME
        if not TASK_NAME.fullmatch(name):
            raise HTTPException(404)
        path=Path(api.CFG.media_dir)/'task-previews'/name
        if (path.parent.is_symlink() or getattr(path.parent,'is_junction',lambda:False)()
                or path.is_symlink() or not path.is_file()):
            raise HTTPException(404)
        return FileResponse(path,headers={'X-Content-Type-Options':'nosniff','Cache-Control':'private, max-age=3600'})

    @api.app.get('/studio-media/{task_id}/live',include_in_schema=False)
    def media_live(task_id:str, _=Depends(api.auth)):
        turn=media.get(task_id)
        return turn.snapshot if turn else {}

    # A legacy /continue silently ignores extra JSON fields. File sends use
    # a distinct route so a not-yet-restarted server fails closed.
    @api.app.post('/studio-chat/{key}/append-files',include_in_schema=False)
    @api.app.post('/studio-chat/{key}/continue',include_in_schema=False)
    def follow_up(key:str, message:FollowUp, _=Depends(api.auth)):
        channel=channels.get(key)
        if not channel:
            raise HTTPException(409,'这轮对话已经结束。')
        channel.accept(message)
        return {'queued':True}

    @api.app.post('/studio-chat/{key}/stop',include_in_schema=False)
    def cancel(key:str, _=Depends(api.auth)):
        channel=channels.get(key)
        if not channel:return {'requested':False}
        with channel.lock:
            if channel.closed:return {'requested':False}
            channel.cancelled=True
            channel.closed=True
            # The page owner clicks Stop, then transfers to a read-only inbox.
            # Media/legacy senders still use their original cancellation event.
            if not channel.native_live:channel.stop.set()
            return {'requested':True,'listening':channel.native_live}
    engine._POLL_CHAT_JS = clean_probe(engine._POLL_CHAT_JS)
    pace, chunk = api._pace_text, api._chat_chunk

    @wraps(original)
    def stream(self, prompt, timeout, stop_event):
        # One state per request. Compatibility APIs retain their own deadlines.
        turn = Turn(self)
        turn.key=message_key(prompt)
        turn.video_deadline=time.monotonic()+max(0,timeout-8)
        turn.monitor=Monitor(self,prompt)
        if stop_event is not None and self.page:
            turn.channel=Channel(stop_event)
            channels[turn.channel.key]=turn.channel
        started=False
        stop_clicked=False
        held=False
        try:
            native=bool(turn.relay and getattr(turn.relay.original,'listen',False) and turn.channel)
            turn.native_mode=native
            if native:
                turn.monitor.incremental=True
                if getattr(turn.relay.original,'previous_thread','') and turn.relay.original.owner==self.current_acc_id:
                    yield Activity(self,'正在核对原 Muse 会话')
                try:
                    turn.binding=restore_thread(self,turn.relay.original,stop_event)
                except ThreadNotVerified as exc:
                    yield Activity(self,'原会话未核实，未发送',not_sent=True,closed=True)
                    raise api.MuseGenerationError(str(exc)) from exc
                if stop_event.is_set():return
            if isinstance(prompt,NativePrompt):
                yield Activity(self,'正在上传原件')
            events=native_events(turn,prompt,stop_event) if native else original(turn,prompt,timeout,stop_event)
            for event in events:
                if native and isinstance(event,(Activity,Revision)):
                    yield event
                    continue
                if not started:
                    started=True
                    yield Activity(self,'正在等待 Muse 回复',carried=list(turn.confirmed or {}))
                if turn.latest:
                    yield Activity(self, **turn.latest)
                    turn.latest=None
                if turn.delivery_stopped:
                    if native:
                        # An unconfirmed receipt may still be followed by a reply.
                        # Retain the original page without sending anything again.
                        turn.relay.inbox=Inbox(turn,None,turn.videos)
                    return
                if turn.snapshot == '\u2063':
                    continue
                piece = turn.update(turn.observed, turn.snapshot)
                if piece is not None:
                    if not native and turn.relay and (quota_notice(turn.current) or (turn.prefix and quota_notice(turn.out))):
                        held=True
                    elif held:
                        held=False
                        yield Revision(turn.current,turn.out)
                    else:
                        yield piece
            if native and turn.channel.cancelled:
                # A fast stop can precede the first periodic DOM scan. Click
                # Stop first, then capture the confirmed conversation binding.
                turn.monitor.finish(True)
                stop_clicked=True
                if not turn.thread_id:
                    try:
                        last=reply_snapshot(self.page,[turn.key,*turn.posted],moods_only=True)
                        turn.thread_id=(last or {}).get('thread','')
                    except Exception:
                        pass
                turn.relay.inbox=Inbox(turn,None,turn.videos)
                delivery_id=getattr(turn.relay.original,'delivery_id','')
                if delivery_id and self.current_acc_id:
                    turn.relay.inbox.delivery=LateReceipt(account=self.current_acc_id,delivery_id=delivery_id)
                yield Activity(self,stopped=True,closed=True,thread=turn.thread_id)
                return
            if started and not (stop_event and stop_event.is_set()):
                if native:yield Activity(self,collecting=True)
                if turn.channel:
                    updates=turn.channel.refresh(turn,turn.confirmed,final=True)
                    if updates:
                        yield Activity(self,acks=updates)
                # Several replies can mount in a single browser poll. Reconcile
                # only the bubbles belonging to this exact sequence of sends.
                if turn.posted and self.page and not native:
                    parts=read_receipts(self.page,[turn.key,*turn.posted])
                    if parts and all(p.get('current') for p in parts) and not parts[-1].get('later'):
                        full='\n\n'.join(p['reply'] for p in parts if p.get('reply') and not p.get('receipt'))
                        norm=lambda s:''.join(s.split())
                        if full and norm(turn.current) in norm(full) and len(norm(full))>len(norm(turn.out)):
                            if turn.relay and quota_notice(full):
                                held=True
                            else:
                                yield Revision(suffix(turn.out,full),full)
                            turn.out=full
                latest=turn.monitor.finish_sample(stop_event)
                if latest:
                    yield Activity(self, **latest)
        except api.MuseGenerationError as exc:
            # A delayed stop indicator can outlive the actual delivery. Check
            # only this turn's result, without creating a second submission.
            if not started or not turn.expect_video or str(exc)!='等待助手回复超时':
                raise
            turn.card=chat_card(turn) or turn.card
            if not turn.card:
                raise
        except AttachmentError as exc:
            if isinstance(exc,ComposerAlert) and turn.relay and quota_notice(str(exc)) and not turn.out:
                if native:yield Activity(self,official_notice=str(exc))
                raise api.MuseQuotaExhaustedError(str(exc)) from exc
            if native:
                yield Activity(self,'附件未发送',not_sent=True,closed=True,
                               attachment_source='muse' if isinstance(exc,ComposerAlert) else 'local')
            raise api.MuseGenerationError(str(exc)) from exc
        finally:
            if turn.channel:
                with turn.channel.lock:
                    turn.channel.closed=True
                    channels.pop(turn.channel.key,None)
                if turn.relay:
                    turn.relay.capture(turn.channel)
                turn.channel.cleanup()
            # Losing an SSE connection is not a request to cancel Muse's work.
            if not stop_clicked:turn.monitor.finish(bool(turn.channel and turn.channel.cancelled))
        if not started or (stop_event and stop_event.is_set()):
            # Losing the reader after a confirmed send only changes how we
            # receive the answer. Never click Stop or send the prompt again.
            if native:turn.detach_reader()
            return
        limited=bool(turn.relay and (held or quota_notice(turn.out)))
        if not limited or native:
            images=turn.monitor.media.from_reply(self,[turn.key,*turn.posted],library_thread=turn.thread_id if native else None)
            yield Activity(self,'正在核对消息与附件',closed=not native,image_pending=turn.monitor.media.reply_pending,
                           **({'library_pending':True} if turn.monitor.media.library_pending else {}),
                           **({'assets':images} if images else {}))
        items = collect(self, stop_event, prompt, [turn.key,*turn.posted])
        stopped=lambda:stop_event is not None and stop_event.is_set()
        cards=chat_cards(turn) if native and not stopped() else []
        card=(None if native else chat_card(turn) or turn.card) if self.page and not stopped() else None
        snapshot=None
        if native and not stopped():
            try:
                snapshot=reply_snapshot(self.page,[turn.key,*turn.posted])
                if snapshot and turn.thread_id and snapshot.get('thread',turn.thread_id)!=turn.thread_id:
                    snapshot=None
            except Exception:
                pass
            if snapshot:
                # An attachment can mount between collection and this scan.
                # Only acknowledge signatures whose payload is already present.
                media=turn.monitor.media
                if not images or media.reply_pending or media.library_pending or not turn.thread_id or media.reply_sources!=snapshot.get('images'):snapshot['images']=[]
                if not any(w.get('kind')!='format' for w in items):snapshot['widgets']=[]
            if snapshot and snapshot['texts']:
                full='\n\n'.join(snapshot['texts'])
                if full!=turn.out:
                    yield Revision('',full)
                    turn.out=full
                # Apply quota policy only to a complete, current reply. A
                # trailing correction or quoted example must survive intact.
                limited=quota_notice(full)
        if limited and not stopped():
            system_limit=official_limit(turn.out)
            artifacts=any(w.get('kind') not in ('format','notice','choices') for w in items)
            choices=any(w.get('kind')=='choices' for w in items)
            if not cards and not card and not (native and (images or turn.videos.delivered)) and not artifacts and (system_limit or not choices):
                if native:
                    yield Activity(self,official_notice=turn.out,notice_bubbles=(snapshot or {}).get('texts',[]),
                                   notice_layout=turn.videos.layout(snapshot,turn.channel.posted_keys))
                reason=turn.out if native else '你已达到每周视频生成数量上限。立即升级即可创建更多视频。' if system_limit else turn.current
                raise api.MuseQuotaExhaustedError(reason)
            if held:yield Revision(turn.current,turn.out)
            if not native:yield Activity(self,'正在核对消息与附件',closed=True)
        if native and not stopped():
            if snapshot is not None:
                turn.moods=message_moods(snapshot,turn.channel.posted_keys)
            yield Activity(self,closed=True,bubbles=(snapshot or {}).get('texts',[]),moods=turn.moods,
                           thread=(snapshot or {}).get('thread') or turn.thread_id,
                           proof=(snapshot or {}).get('proof',''),
                           layout=turn.videos.layout(snapshot,turn.channel.posted_keys))
            for video in turn.videos.collect(turn,cards,stopped):
                yield Activity(self,'视频已取回',closed=True,video=video,layout=turn.videos.layout(snapshot,turn.channel.posted_keys))
        elif card:
            yield Activity(self,'正在取回视频',closed=True)
            video=take_video(self,card,stopped,turn.channel.hashes if turn.channel else ())
            if video:
                yield Activity(self,'视频已取回',closed=True,video=video)
            elif not stopped():
                yield Activity(self,'视频未取回',closed=True,missing_video=True)
        elif not native and turn.expect_video and not any(w['kind']=='choices' for w in items) and not stopped():
            yield Activity(self,'未收到视频文件',closed=True,missing_video=True)
        if native and stopped():
            turn.detach_reader()
        elif native:
            turn.relay.inbox=Inbox(turn,snapshot,turn.videos)
            if items:yield Widgets(items)
        elif items:
            final=turn.out
            for w in items:
                if w['kind']!='choices':
                    continue
                for label in reversed(w['options']):
                    if final==label or final.endswith('\n'+label):
                        final=final[:-len(label)].rstrip()
                blocks=final.split('\n\n')
                if len(blocks)>1 and blocks[-1]==blocks[-2]:
                    final='\n\n'.join(blocks[:-1])
            if final!=turn.out:
                yield Revision('',final)
            yield Widgets(items)

    @wraps(pace)
    def paced(text, *args, **kwargs):
        if isinstance(text, (Revision, Widgets, Activity)):
            yield text
        else:
            yield from pace(text, *args, **kwargs)

    @wraps(chunk)
    def packet(cid, created, model, delta, *args, **kwargs):
        part = delta.get('content')
        if isinstance(part, Revision):
            delta = dict(delta, content=str(part), mv_replace=part.full)
        elif isinstance(part, Widgets):
            delta = dict(delta, content='', mv_widgets=part.items)
        elif isinstance(part, Activity):
            delta = dict(delta, content='', mv_activity=part.info)
        return chunk(cid, created, model, delta, *args, **kwargs)

    engine._chat_stream_turn = MethodType(stream, engine)
    api._pace_text, api._chat_chunk = paced, packet
    api.safe_chat_stream=chat_scheduler(api,inboxes)
    bind_chat_routes(api)
    engine._mv_replies = True
