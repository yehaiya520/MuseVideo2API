"""Reconcile changing Muse bubbles before the upstream SSE pacer splits them."""
from functools import wraps
from types import MethodType
from collections import deque
import json
import secrets
import threading
import time
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from reply_widgets import collect, Monitor

# Work only on the text of the assistant bubble. Do not mutate the live page,
# scrape suggestions outside it, or trim literal code/numbered lists.
CLEAN = r"""
function bodyText(b) {
  if (b.matches('div[role=button][aria-label]')&&b.querySelector('img'))return '';
  let text = (b.innerText || '').trim();
  const controls = b.querySelectorAll('button,[role="button"],[data-testid*="suggestion"],[data-testid*="quick-reply"]');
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
const lastUser=[...document.querySelectorAll('div.hatch-chat-groupable-bubble[class*=chat-user-bubble]')].pop();
if(lastUser && (!bs.length || !(lastUser.compareDocumentPosition(bs.at(-1))&4) || !bodyText(bs.at(-1)))){
  const widgets=document.querySelectorAll('[data-testid="hatch-chat-attachment-presentation-file"],[data-testid="hatch-chat-attachment-presentation-audio"],div[class*=hatch-agent-bubble-bg] button[aria-disabled],div[class*=hatch-agent-bubble-bg][role=button] img');
  if([...widgets].some(w=>(lastUser.compareDocumentPosition(w)&4)&&!lastUser.contains(w))){
    txt='\u2063'; nonEmpty.push(txt);
  }
}
"""


def clean_probe(js):
    before, start, rest = js.partition('var nonEmpty=')
    _, end, after = rest.partition('var stop=')
    return before + CLEAN + end + after if start and end else js


class Widgets(str):
    def __new__(cls, items):
        value = super().__new__(cls, '')
        value.items = items
        return value


class Activity(str):
    def __new__(cls, engine, step='', **fields):
        value=super().__new__(cls, '')
        value.info={'step':step,'account':str(getattr(engine,'current_acc_id',None) or '')[-8:],**fields}
        return value


class FollowUp(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=6000)


class Channel:
    """Only the worker owning this page sends input. HTTP handlers only enqueue."""
    def __init__(self, stop):
        self.key=secrets.token_urlsafe(24)
        self.stop=stop
        self.ids=set()
        self.queue=deque()
        self.lock=threading.Lock()
        self.closed=False
        self.announced=False

    def accept(self, message):
        with self.lock:
            if self.closed or self.stop.is_set():
                raise HTTPException(409,'这轮对话已经结束。')
            if message.id in self.ids:
                return
            if not message.text.strip() or len(self.ids)>=40:
                raise HTTPException(422,'本轮无法继续追加，请在下一轮发送。')
            self.ids.add(message.id)
            self.queue.append(message)

    def deliver(self, turn, confirmed=None):
        if not self.queue or self.stop.is_set():
            return
        msg=self.queue.popleft()
        ack={'id':msg.id,'state':'unknown'}
        try:
            if turn.monitor.open:
                turn.monitor.finish(False)
                turn.monitor.open=False
                time.sleep(.12)
            page=turn.engine.page
            ready=page.js("""!!document.querySelector('textarea:not(:disabled)') &&
               !document.querySelector('textarea').value && !document.querySelector('[role=dialog]')""")
            if ready is not True or self.stop.is_set():
                ack['state']='rejected'
                return ack
            previous=turn.engine._user_count()
            turn.engine._send(msg.text)
            for _ in range(15):
                if self.stop.is_set():
                    break
                actual=page.js("""(()=>{const list=document.querySelectorAll('div.hatch-chat-groupable-bubble[class*=chat-user-bubble]');
                  const last=list[list.length-1];return [list.length,last?.innerText.trim()||'']})()""")
                if isinstance(actual,list) and actual[0]>previous and ''.join(msg.text.split()) in ''.join(actual[1].split()):
                    ack['state']='sent'
                    if confirmed is not None:
                        confirmed[msg.id]=msg.text
                    # A brief follow-up may have no words in common with the
                    # original job title. Retain both for this turn only.
                    if isinstance(getattr(turn.monitor,'supplements',None),list):
                        turn.monitor.supplements.append(msg.text[-500:])
                        turn.monitor.supplements=turn.monitor.supplements[-4:]
                    turn.monitor.next=0
                    break
                time.sleep(.12)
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
        if getattr(timing,'carried',None):
            self.snapshot['carried']=list(timing.carried)
        channels[self.channel.key]=self.channel
        active[timing.task_id]=self

    def show_reply(self, text):
        if text and text!=self.snapshot.get('reply'):
            self.snapshot={**self.snapshot,'reply':text}

    def tick(self, allow_delivery=True):
        ack=self.channel.deliver(self,getattr(self.timing,'confirmed',None)) if allow_delivery else None
        if ack:
            self.snapshot={**self.snapshot,'acks':[*self.snapshot['acks'],ack]}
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
            final=self.monitor.sample(final=True) or {}
            pending=[{'id':msg.id,'state':'rejected'} for msg in self.channel.queue]
            data={**self.snapshot,**final,'closed':True,'acks':self.snapshot['acks']+pending}
            data.pop('channel',None)
            self.timing.store.update_task(self.timing.task_id,mv_activity=data)
        finally:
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

    def __getattr__(self, key):
        return getattr(self.engine, key)

    def _poll_chat(self):
        ack=self.channel.deliver(self) if self.channel else None
        if ack and ack['state']!='rejected':
            self.hold_until=time.monotonic()+4
        self.observed, text, stop = self.engine._poll_chat()
        if self.hold_until>time.monotonic():
            stop=True
        if self.base is None:
            self.base = (self.observed,text)
        elif self.monitor:
            # Keep the original sender, deadline and retry policy. Wake its
            # generator on a status change even when the text is unchanged.
            announce=self.channel and not self.channel.announced
            if announce or ack or stop or self.serial or text and (self.observed,text)!=self.base:
                self.latest=self.monitor.sample() or {}
                if announce:
                    self.latest['channel']=self.channel.key
                    self.channel.announced=True
                if ack:
                    self.latest['ack']=ack
                if self.latest:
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


def install(api):
    engine = api.engine
    if getattr(engine, '_mv_replies', False):
        return
    original = type(engine)._chat_stream_turn
    channels={}
    media={}
    api._mv_media_turn=lambda eng,timing,prompt,stop:MediaTurn(eng,timing,prompt,stop,channels,media)

    @api.app.get('/studio-media/{task_id}/live',include_in_schema=False)
    def media_live(task_id:str, _=Depends(api.auth)):
        turn=media.get(task_id)
        return turn.snapshot if turn else {}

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
        if channel:
            channel.stop.set()
        return {'requested':bool(channel)}
    engine._POLL_CHAT_JS = clean_probe(engine._POLL_CHAT_JS)
    pace, chunk = api._pace_text, api._chat_chunk

    @wraps(original)
    def stream(self, prompt, timeout, stop_event):
        # One state per request. Keep upstream send, stop and deadlines intact.
        turn = Turn(self)
        turn.monitor=Monitor(self,prompt)
        if stop_event is not None and self.page:
            turn.channel=Channel(stop_event)
            channels[turn.channel.key]=turn.channel
        started=False
        try:
            for _ in original(turn, prompt, timeout, stop_event):
                if not started:
                    started=True
                    yield Activity(self,'已提交至 Muse')
                if turn.latest:
                    yield Activity(self, **turn.latest)
                    turn.latest=None
                if turn.snapshot == '\u2063':
                    continue
                piece = turn.update(turn.observed, turn.snapshot)
                if piece is not None:
                    yield piece
            if started and not (stop_event and stop_event.is_set()):
                latest=turn.monitor.sample(final=True)
                if latest:
                    yield Activity(self, **latest)
        finally:
            if turn.channel:
                with turn.channel.lock:
                    turn.channel.closed=True
                    channels.pop(turn.channel.key,None)
            turn.monitor.finish(bool(stop_event and stop_event.is_set()))
        if not started or (stop_event and stop_event.is_set()):
            return
        yield Activity(self,'正在核对消息与附件',closed=True)
        items = collect(self, stop_event, prompt)
        if items:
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
    engine._mv_replies = True
