"""MuseVideo2API's chat and media delivery policy. No edits to the upstream checkout."""
from __future__ import annotations
import inspect
import json
import logging
import re
import time
import threading
from functools import wraps
from contextvars import ContextVar

log = logging.getLogger("musevideo.delivery")
# Only match definitive, first-party exhaustion messages in a new assistant reply.
WEEKLY = (r"(?:你|您)?已(?:经)?达(?:到)?(?:了)?(?:本周|每周|近\s*7\s*天)(?:的)?视频生成数量上限|"
          r"(?:近|最近|过去)\s*7\s*天的?视频生成(?:次数|额度|配额)\s*已(?:经)?(?:用完|耗尽|用尽)")
# Long conversations retain native user rows while the bubble inside is
# unmounted. They separate turns but are never evidence of a successful send.
USER_GAPS = r"""(mounted=>{
 const selector='[data-hatch-chat-column] [data-message-item][data-message-id][data-message-role=user]';
 const loaded=new Set(mounted.map(n=>n.closest(selector)));
 return [...document.querySelectorAll(selector)].filter(n=>!loaded.has(n)&&n.getClientRects().length&&
   !n.closest('aside,nav,form,dialog,[role=dialog],[hidden],[aria-hidden=true],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]'))
})"""
# Muse renders the receipt beside the user bubble, inside group/msg. Never
# scan a page tail: another user bubble may already have its own answer.
# Muse can mount an audio transcript (initially "[Voice note]") inside
# the same upload after posting it. Keep the file ordinal stable and use
# the actual user bubble when present, so it counts as exactly one send.
FILE_GROUPS = r"""[...document.querySelectorAll('[class~="group/msg"]')].flatMap(g=>{
 if(g.closest('form,aside,nav,dialog,[role=dialog],[hidden],[aria-hidden=true],[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats]'))return [];
 const text=g.querySelector('.hatch-chat-groupable-bubble[class*=chat-user-bubble],.hatch-chat-groupable-bubble[class*=hatch-user-bubble-bg],[data-message-author-role=user]');
 if(!text&&g.querySelector('[data-message-author-role=assistant],[class*=hatch-agent-bubble-bg]'))return [];
 // An unlabelled player wrapper alone cannot establish a user send.
 if(!text&&!g.matches('.ms-auto,.items-end')&&g.querySelector('[data-hatch-video-wrapper]'))return [];
 if(!g.querySelector('img,video,audio,[data-testid*=attachment],[data-testid*=file-card],[data-pel-click="chat_audio_overflow_open"]'))return [];
 return [text||g]
})"""
# Muse may prepend an audio transcript separated by two or more line
# breaks. Only compare complete paragraph boundaries, never substrings.
CAPTION_MATCH = r"""((body,key)=>{
 const parts=body.split(/\n(?:[ \t]*\n)+/);
 let remaining=key.length;
 for(let i=parts.length-1;i>=0;i--){
   const part=parts[i].replace(/[\s\u001c-\u001f\u0085]+/g,'');
   remaining-=part.length;
   if(remaining<0||!key.startsWith(part,remaining))return false;
   if(!remaining)return true;
 }
 return false
})"""
RECEIPTS = r"""(function(keys){
 const hidden='aside,nav,[role=complementary],[role=dialog],dialog,[data-testid^=hatch-status-panel],[data-testid^=hatch-side-chats],[aria-hidden=true],[hidden]';
 const visible=n=>n&&!n.closest(hidden)&&n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden';
 const user='.hatch-chat-groupable-bubble[class*=chat-user-bubble],.hatch-chat-groupable-bubble[class*=hatch-user-bubble-bg],[data-message-author-role=user]';
 const agent='.hatch-chat-groupable-bubble[class*=hatch-agent-bubble-bg],[data-message-author-role=assistant]';
 const nodes=[...document.querySelectorAll(user+','+agent)].filter(n=>visible(n)&&
   !(n.matches(agent)&&n.closest('[class~="group/msg"]')?.querySelector(user)));
 const groups=__FILE_GROUPS__;
 const mounted=[...nodes.filter(n=>n.matches(user)),...groups.filter(visible)];
 const gaps=__USER_GAPS__(mounted);
 const users=[...new Set([...mounted,...gaps])]
    .sort((a,b)=>a===b?0:(a.compareDocumentPosition(b)&4)?-1:1);
 const sending=/^(?:仍在发送中?|正在发送中?|发送中|still sending|sending)$/i;
 const uncertain=/^(?:未确认送达|尚未确认送达|送达未确认|delivery not confirmed|delivery unconfirmed)$/i;
 const failed=/^(?:未能送达|未送达|发送失败|消息发送失败|not delivered|failed to send|message not sent)$/i;
 function status(b){
   const group=b.closest('[class~="group/msg"]')||b;
   const labels=[...group.querySelectorAll('[role=status],[role=alert],[data-testid*=delivery],[aria-live]')];
   for(let n=b;n&&n!==group;n=n.parentElement){
     if(n.nextElementSibling)labels.push(n.nextElementSibling)
   }
   if(group===b&&b.nextElementSibling?.matches('[role=status],[role=alert],[data-testid*=delivery]'))labels.push(b.nextElementSibling);
   for(const n of labels){
     if(!visible(n)||n.closest(agent+',button,blockquote,pre,code')||n.matches(user)||n.querySelector(user+','+agent))continue;
     if(b.contains(n)&&!n.matches('[role=status],[role=alert],[data-testid*=delivery]'))continue;
     const text=(n.innerText||n.getAttribute('aria-label')||'').trim();
     const label=text.replace(/[.。…！!\s]*(?:点击重试|重试|retry|try again)?$/i,'');
     const state=uncertain.test(label)?'unconfirmed':sending.test(label)?'sending':failed.test(label)?'failed':'';
     if(state)return {state,text}
   }
   return null
 }
 let from=users.length;
 const results=[];
 for(let i=keys.length-1;i>=0;i--){
   const previousId=keys[i]?.previousId;
   const key=keys[i]?.text??keys[i];
   let index=from-1;
   for(;index>=0;index--){
     if(previousId&&users[index].closest('[data-message-id]')?.dataset.messageId===previousId){
       index=-1;break
     }
     if(gaps.includes(users[index]))continue;
     // Muse includes a screen-reader author line ("你：\n\n") in innerText.
     // Check the literal form too, since a user may type that same prefix.
     if(typeof key==='object'&&key){
       if('attachment' in key&&groups[key.attachment]===users[index])break;
       if(key.caption){
         // The audio transcript above the typed caption may change after posting.
         const body=(users[index].innerText||'').replace(/^\s*(?:你|您|You)\s*[:：][ \t]*\n+/i,'');
         if(__CAPTION__(body,key.caption))break
       }
       continue
     }
     const raw=users[index].innerText||'';
     const matches=text=>text.replace(/[\s\u001c-\u001f\u0085]+/g,'')===key;
     if(matches(raw)||matches(raw.replace(/^\s*(?:你|您|You)\s*[:：][ \t]*\n+/i,'')))break
   }
   if(index<0){results.unshift({current:false});continue}
   from=index;
   const b=users[index],next=users[index+1];
   const replies=nodes.filter(n=>n.matches(agent)&&!b.contains(n)&&!n.contains(b)&&
     (b.compareDocumentPosition(n)&4)&&(!next||(n.compareDocumentPosition(next)&4)));
   const reply=replies.filter(n=>!n.closest('[data-testid="hatch-chat-attachment-presentation-file"]')&&
     !replies.some(p=>p!==n&&p.contains(n))).map(n=>n.innerText.trim()).filter(Boolean).join('\n');
   const result={current:true,later:!!next,receipt:status(b),reply};
   // Only the last question owned by this request can accept an answer.
   const tail=replies.at(-1);
   if(!next&&tail&&!result.receipt){
     const controls=tail.querySelectorAll('button[aria-disabled],button[class*=dashed],[data-testid*="quick-reply"],[data-testid*="suggestion"],[role=radio]');
     const options=[...new Set([...controls].filter(c=>visible(c)&&!c.disabled&&
       !c.closest('pre,code,a,[data-pel-click="text_with_button_click"],[aria-disabled=true],[disabled],[inert],[aria-checked=true],[aria-pressed=true]'))
       .map(c=>c.innerText?.trim()).filter(t=>t&&t.length<=250))];
     if(options.length&&options.length<=12){
       let text=tail.innerText.trim();
       for(const option of options.slice().reverse())if(text.endsWith(option))text=text.slice(0,-option.length).trimEnd();
       result.question={text:text.slice(-12000),options}
     }
   }
   results.unshift(result)
 }
 return results
})""".replace("__USER_GAPS__",USER_GAPS).replace("__FILE_GROUPS__",FILE_GROUPS).replace("__CAPTION__",CAPTION_MATCH)


def message_key(text):
    # Match JS whitespace + Python-only Unicode separators, without losing
    # astral characters or accepting two messages with the same prefix.
    return re.sub(r'[\s\ufeff]+','',text)


def read_receipts(page, keys):
    if not page or not keys:
        return []
    try:
        result=page.js(RECEIPTS+'('+json.dumps(keys)+')',timeout=2)
        if isinstance(result,list) and len(result)==len(keys) and all(isinstance(v,dict) for v in result):
            return result
    except Exception:
        pass
    return []


class Receipt:
    """A local bubble proves only that the composer accepted the input."""
    def __init__(self):
        self.value=None
        self.since=0

    def update(self, value, now):
        if value==self.value:
            return False
        self.value,self.since=value,now
        return True

    def terminal(self, now):
        return bool(self.value and self.value['state'] in ('failed','unconfirmed') and now-self.since>=2)



PROBE = r"""(function(prefix){
 const side='aside,nav,[role="complementary"],[data-testid^="hatch-status-panel"],[data-testid^="hatch-side-chats"],[data-testid="hatch-thread-row"],[aria-hidden="true"],[hidden]';
 const visible=n=>!!n && !n.closest(side) && n.getClientRects().length>0 && getComputedStyle(n).visibility!=='hidden';
 const avatar=[...document.querySelectorAll('[class*="group/status-avatar"]')].find(n=>
   n.getClientRects().length&&getComputedStyle(n).visibility!=='hidden');
 const status=(avatar?.innerText||'').trim().split('\n').at(-1).trim();
 const warming=/^(?:正在预热|预热中|正在连接|连接中|正在重新连接|正在唤醒|唤醒中|warming up|connecting|reconnecting|waking up)[.… ]*$/i.test(status);
 const bubbles='.hatch-chat-groupable-bubble,[data-message-author-role]';
 const notices=[...document.querySelectorAll('[role=alert],[role=status],[aria-live=assertive],[data-testid*="toast"],[data-testid*="error"],[data-testid*="system-message"]')]
   .filter(n=>visible(n)&&!n.closest(bubbles+',[class~="group/msg"],dialog,[role=dialog],textarea,[contenteditable=true]')&&!n.querySelector(bubbles+',textarea'))
   .map(n=>(n.innerText||'').trim()).filter(t=>t&&t.length<=4096);
 const out={warming,notices,current:false,delivery:'',draft:false};
 if(prefix===null)return out;
 const parts=__RECEIPTS__(Array.isArray(prefix)?prefix:[prefix]);
 const turn=parts.at(-1);
 if(parts.length>1){
   // Keep individual replies across multiple sends, without pulling text
   // from adjacent, unrelated users or from a different worker.
   const replies=parts.filter(p=>p.current&&!p.receipt&&p.reply).map(p=>p.reply);
   turn.thread=replies.join('\n\n').slice(-12000);
 }
 if(!turn.current){
   const ta=document.querySelector('textarea');
   out.draft=!!(typeof prefix==='string' && prefix && ta && ta.value.replace(/\s+/g,'').startsWith(prefix));
 }
 return {...out,...turn,delivery:turn.receipt?.text||''};
})""".replace('__RECEIPTS__',RECEIPTS)
ANCHOR="document.body ? (document.body.innerText||'').slice(-1200) : ''"
_attempt=ContextVar("mv_request",default=None)

# Match only what Muse actually displayed, never infer a refusal from user input.
POLICY = re.compile(
    r"(?:违反|不符合|触发|违背|不满足|受限于).{0,24}(?:安全|政策|准则|规定|规范|审核|限制|敏感)|"
    r"(?:(?:被判定为|检测到|涉及|包含)(?:敏感内容|违规内容)|^内容违规|未通过.{0,8}(?:安全|审核)|(?:安全|审核|政策|策略).{0,12}(?:拦截|不允许|未通过|拒绝|无法生成|限制生成))|"
    r"(?:不能|无法|不允许|不可以)(?:为你|帮你|协助|帮助)?(?:生成|制作|创建|处理|完成)(?:这|该|此|含有|涉及|包含)|"
    r"\b(?:violat\w+|flagged|blocked|against|due to|doesn['’]t (?:meet|follow))\b.{0,55}\b(?:policy|policies|safety|guidelines|standards|filter)\b|"
    r"\b(?:content (?:was )?blocked|safety check failed|integrity_check_failed|(?:can['’]t|cannot) (?:help )?(?:generate|create) (?:this|that))\b",
    re.I)
SYSTEM_FAILURE = re.compile(
    r"敏感内容|内容违规|违规内容|无法发送|消息发送失败|发送消息失败|上传失败|无法上传|生成失败|出错了|出了点问题|"
    r"something went wrong|couldn['’]t send|failed to (?:upload|send|generate)", re.I)


def await_ready(engine, job, deadline, stop, clock=time.monotonic, sleep=time.sleep):
    """The composer can hydrate before Muse's workspace has finished waking."""
    end=min(deadline,clock()+180)
    while True:
        if stop and stop.is_set():
            raise RuntimeError('已停止等待 Muse 连接，尚未发送。')
        state=engine.page.js(PROBE+'(null)',timeout=4)
        if not isinstance(state,dict) or 'warming' not in state:
            raise RuntimeError('未能读取 Muse 连接状态，尚未发送。')
        job.baseline=set(state['notices'])
        if not state['warming']:
            return
        job.stage(17)
        remaining=end-clock()
        if remaining<=0:
            raise RuntimeError('Muse 仍在预热或连接中，本次未发送提示词。')
        sleep(min(.8,remaining))


class Attempt:
    def __init__(self,prompt,report):
        self.prefix=message_key(prompt)
        self.report=report
        self.phase=None
        self.accepted=False
        self.retrieving=False
        self.sent=False
        self.baseline=set()
    def stage(self,n):
        if self.phase==n:return
        self.phase=n
        if self.report:
            try:self.report(n)
            except Exception:log.warning("Cannot record media stage %s",n)

def media_count(items, expect):
    """Compare like-for-like with the engine's per-kind attachment baseline."""
    count = 0
    for item in items:
        tid = (item.get('tid') or '').lower()
        if 'presentation-file' in tid or tid.endswith('-file'):
            continue
        video = item.get('hasVideo') or (item.get('src') or '').endswith(('.mp4', '.webm', '.mov'))
        if expect == 'video':
            match = video or item.get('vSrc') or item.get('videoWrapper') or 'video' in tid
        else:
            match = 'image' in tid or not video
        if match:
            count += 1
    return count


class Watch:
    """Per-call view of the engine. Upstream owns polling, extraction and files.
    Keep the normal page object untouched for other jobs, threads and images.
    """
    def __init__(self,engine,attempt,base,att_base,clock,errors,expect='video'):
        self.expect=expect
        self.engine,self.job,self.base,self.att_base=engine,attempt,base,att_base
        self.clock,self.errors=clock,errors
        self.start=clock()
        self.signal=''
        self.receipt=Receipt()
        self.since=0
        self.keys=[attempt.prefix]
        self.probe=PROBE+'('+json.dumps(attempt.prefix)+')'
        self.failure=None
        self.last_ok=self.start
        self.idle_since=self.start
        self.warming=False
        self.saw_warmup=False
        self.saw_stop=False
        self.current=False
        self.notice=''
        self.refusal=''
        self.refusal_since=0
        self.checks=0
        self.visible_reply=''
        self.on_question=None
        self.job.sent=True
        self.job.stage(20 if not attempt.accepted else 40)

    def __getattr__(self,key):
        return getattr(self.engine,key)
    @property
    def page(self):
        return self
    def _composer_unsent(self):
        # Upstream otherwise clicks send a second time for a retained attachment.
        return ''
    def _scroll_bottom(self):
        # The upstream poll catches page evaluation exceptions. Deliver the verdict
        # just outside that catch, before the next poll can cause side effects.
        if self.failure:raise self.failure
        if self.clock()-self.last_ok>45:
            raise self.errors.stop("无法持续读取 Muse 的送达状态，已停止自动提交。请先核对原对话。")
        return self.engine._scroll_bottom()
    def attachments(self):
        items=self.engine.attachments()
        if media_count(items,self.expect)>self.att_base:
            self.job.accepted=True
            self.receipt.update(None,self.clock())
            self.job.stage(50)
        return items
    def follow(self,key):
        self.keys.append(key)
        self.probe=PROBE+'('+json.dumps(self.keys)+')'
    def can_supplement(self):
        # The composer sometimes clears before the attachment submission is
        # acknowledged. Accept the user's input immediately but avoid racing it.
        return not (self.failure or self.warming or self.refusal) and (
            self.job.accepted or (self.checks>0 and self.clock()-self.idle_since>=8 and not self.signal))
    def js(self,expr,*args,**kwargs):
        if ANCHOR not in expr or 'baseCnt' not in expr:
            return self.engine.page.js(expr,*args,**kwargs)
        raw=self.engine.page.js(expr.replace(ANCHOR,self.probe),*args,**kwargs)
        st=json.loads(raw)
        data=st.pop('tail')
        if not isinstance(data,dict):raise ValueError('missing delivery probe')
        # Do not feed sidebar history, prompt or previous replies into the
        # engine's legacy whole-page delivery/refusal checks.
        st['tail']=''
        if (data.get('receipt') or (data.get('later') and self.receipt.value)) and not data.get('reply'):
            st.update(txt='',cnt=self.base)
        elif data.get('current') and data.get('reply'):
            st['txt']=data['reply']
            st['cnt']=max(st.get('cnt',0),self.base+1)
        elif st.get('cnt',0)<=self.base:st['txt']=''
        self.observe(st,data)
        if len(self.keys)>1:
            # A follow-up answer is not a text-only failure of the pending
            # attachment. Continue checking the original baseline and deadline.
            # Keep genuine quota, refusal, cancellation and service diagnostics.
            if data.get('thread'):
                self.visible_reply=data['thread']
            reply=st.get('txt','')
            if reply and not (POLICY.search(reply) or SYSTEM_FAILURE.search(reply)
                    or re.search(WEEKLY,reply) or re.search(
                        r'额度|配额|上限|(?:视频|图片|生成|任务|出片).{0,12}(?:失败|取消|停止|拒绝)|'
                        r'(?:无法|不能|不支持|未能|取消|已停止|没有|拒绝).{0,12}(?:生成|出片|视频|图片|任务)|'
                        r'quota|limit reached|(?:generation|image|video|task).{0,12}(?:failed|unavailable|cancelled|refused)',reply,re.I)):
                st['txt']=''
        if self.on_question:
            question=data.get('question') if not (self.failure or self.refusal or self.warming or
                       data.get('later') or data.get('receipt') or self.job.phase==50) else None
            self.on_question(question)
            if question:
                # A clarification is not a text-only refusal. Keep the original
                # attachment poll and deadline, including its cancellation path.
                st['txt']=''
                self.visible_reply=question['text']
        return json.dumps(st)
    def observe(self,st,data):
        now=self.clock()
        elapsed=now-self.start
        self.last_ok=now
        self.checks+=1
        if st.get('cnt',0)>self.base:
            # Only the current turn's visible assistant bubbles, never page
            # history, a sidebar entry, or an earlier account's answer.
            text=(st.get('txt') or '').strip()
            if text:self.visible_reply=text[:12000]
            self.job.accepted=True
            if self.job.phase!=50:self.job.stage(40)
        self.current=bool(data.get('current'))
        self.warming=bool(data.get('warming'))
        self.saw_warmup |= self.warming
        self.saw_stop |= bool(st.get('stop'))
        # A fresh toast may be the only response, even before a user bubble mounts.
        # Never search document.body or copied prompt text for refusal keywords.
        for notice in data.get('notices',[]):
            if notice in self.job.baseline or self.job.prefix in ''.join(notice.split()):
                continue
            if POLICY.search(notice) or SYSTEM_FAILURE.search(notice):
                self.receipt.update(None,now)
                self.notice=notice
                self.failure=self.errors.stop(notice)
                return
        # A running task may quote an earlier failure while actively recovering.
        reply=data.get('reply') or ''
        if (self.current and not st.get('stop') and not self.warming and POLICY.search(reply)
                and not re.search(r'正在(?:重试|重新|继续|生成)|已重新提交|retrying|in progress',reply,re.I)):
            if self.refusal!=data['reply']:
                self.refusal=data['reply']
                self.refusal_since=now
            elif now-self.refusal_since>=3 and self.job.phase!=50:
                self.failure=self.errors.stop(self.refusal)
        else:
            self.refusal=''
        if self.job.accepted:
            self.receipt.update(None,now)
            return
        if self.current and (not data.get('later') or data.get('receipt')):
            self.receipt.update(data.get('receipt'),now)
        if self.receipt.value:
            self.idle_since=now
            self.signal='pending'
            self.job.stage(21)
            if self.receipt.terminal(now):
                self.failure=self.errors.stop(self.receipt.value['text'])
            return
        if self.warming or st.get('stop'):
            self.idle_since=now
        if self.warming:
            self.signal=''
            self.job.stage(23)
            return
        hint=data.get('delivery','') if data.get('current') else ''
        if hint:
            ambiguous=('still sending','delivery not confirmed','仍在发送','正在发送','发送中','未确认送达','尚未确认送达','送达未确认')
            flag='pending' if hint.lower().startswith(ambiguous) else 'failed'
        else:
            flag='draft' if data.get('draft') else ''
        if flag!=self.signal:
            self.since,self.signal=now,flag
        stable=now-self.since
        if flag:
            self.job.stage(21 if flag!='draft' else 22)
            if elapsed>=30 and stable>=8 and flag=='failed' and not self.saw_stop and not self.saw_warmup:
                self.failure=self.errors.delivery("Muse 明确提示发送失败，未收到回复或媒体卡片。")
            elif elapsed>=32 and stable>=15 and flag=='draft' and not self.saw_stop and not self.saw_warmup:
                self.failure=self.errors.delivery("提示词仍留在输入框，未产生消息或回复。")
        elif st.get('stop'):
            self.job.stage(25)
        else:
            self.job.stage(20)
        # A posted bubble or created thread can precede a lengthy first reply.
        # Only abandon a genuinely idle, unacknowledged new composer early.
        if (not self.current or flag) and not self.failure and now-self.idle_since>=90 and (
                not st.get('path') or st['path'].rstrip('/')=='/thread/new'):
            self.failure=self.errors.stop(self.timeout_message())

    def timeout_message(self):
        if self.receipt.value:
            return self.receipt.value['text'] if self.receipt.value['state']!='sending' else '等待送达确认超时，请先核对原对话。'
        if self.job.accepted:
            reason='已收到 Muse 回复，但在时限内未取到新'+('视频' if self.expect=='video' else '图片')+'。'
        elif self.warming:
            reason='Muse 仍在预热或连接中，未确认本次送达。'
        elif self.signal in ('pending','failed','draft'):
            reason='Muse 尚未确认送达，无法确定是否已接单。'
        elif self.current:
            reason='Muse 页面已显示本次消息，等待回复超时。'
        else:
            reason='尚未收到 Muse 的送达确认。'
        return reason+'请先核对原对话，已停止重复提交。'

class QuotaMemory:
    """Short local backoff for resources without a native reset timestamp."""
    def __init__(self):
        self.until = {}
        self.lock = threading.Lock()

    def record(self, kind, aid):
        with self.lock:
            self.until[(kind, aid)] = time.monotonic() + 300

    def cooling(self, aid, *kinds):
        # Exclusions passed to the engine are a snapshot taken BEFORE waiting
        # for a lease. Another worker may have exhausted this account meanwhile.
        with self.lock:
            now = time.monotonic()
            return any(self.until.get((kind, aid), 0) > now for kind in kinds)

    def blocked(self, kind):
        now = time.monotonic()
        with self.lock:
            for key in [k for k, wake in self.until.items() if wake <= now]:
                del self.until[key]
            return {aid for resource, aid in self.until if resource == kind}


def quota_memory(api):
    if not hasattr(api,'_mv_quota_memory'):
        api._mv_quota_memory=QuotaMemory()
    return api._mv_quota_memory


def record_lease_use(api, acc):
    # Called while the job holds the account exclusively, after cooldown checks.
    current = api.store.update_account(acc['id'], last_used=time.time(),
                                       use_count=(acc.get('use_count') or 0) + 1)
    if not current or not current.get('enabled', True) or not current.get('cookies'):
        raise api.MuseAuthError('账号已移除或停用，未发送请求。')
    return current


def install_media_leases(api):
    """Keep the engine's native lease/queue. Scope exclusions to one worker."""
    current = ContextVar('mv_media_route', default=None)
    acquire = api.ACCOUNT_POOL.acquire
    memory = quota_memory(api)

    @wraps(acquire)
    def lease(*args, **kw):
        route = current.get()
        if route is None:
            return acquire(*args, **kw)
        start = time.monotonic()
        try:
            if kw.get('account_id'):
                return acquire(*args, **kw)
            static = set(kw.get('extra_exclude') or ()) | route.exhausted
            timeout = kw.get('timeout', 60.)
            count_image = route.kind == 'image' and kw.get('record_use', True)
            if count_image:
                kw['record_use'] = False
            while True:
                cooling = memory.blocked('image') if route.kind == 'image' else set()
                blocked = static | cooling
                if blocked:
                    kw['extra_exclude'] = blocked
                    if (route.reason or cooling) and not any(
                            a.get('enabled', True) and a.get('cookies') and a['id'] not in blocked
                            for a in api.store.accounts):
                        raise api.MuseQuotaExhaustedError(route.reason or '图片额度暂时不可用，请稍后再试。')
                # Temporary selection affects only the first automatic lease.
                # Never pin retries or override an explicit API account.
                manual = getattr(route, 'manual', None)
                selected = manual.account if manual and not route.seen and not manual.moved and not manual.closed.is_set() else ''
                target = next((a for a in api.store.accounts if selected and a['id']==selected
                               and a.get('enabled',True) and a.get('cookies') and selected not in blocked
                               and not (route.kind=='video' and api.store.is_video_cooling(a))),None)
                if target:
                    acc = acquire(*args, **dict(kw,account_id=selected))
                    if kw.get('record_use',True):
                        try:acc=record_lease_use(api,acc)
                        except BaseException:
                            api.ACCOUNT_POOL.release(acc['id'])
                            raise
                else:
                    acc = acquire(*args, **kw)
                if route.kind != 'image':
                    return acc
                try:
                    if not memory.cooling(acc['id'], 'image'):
                        return record_lease_use(api, acc) if count_image else acc
                except BaseException:
                    api.ACCOUNT_POOL.release(acc['id'])
                    raise
                api.ACCOUNT_POOL.release(acc['id'])
                if timeout is not None:
                    kw['timeout'] = max(0., timeout - (time.monotonic() - start))
        finally:
            route.wait += time.monotonic() - start
    api.ACCOUNT_POOL.acquire = lease
    return current


class ImageDelivery:
    """Supply the upstream writer with verified bytes, never its thumbnail fallback."""
    def __init__(self,engine,stop_error):
        self.engine=engine
        self.stop_error=stop_error
        self.original=None

    def __getattr__(self,name):
        return getattr(self.engine,name)

    def _wait_attachment(self,*args,**kwargs):
        from reply_widgets import original_image,task_extension
        import base64
        self.original=None
        att=self.engine._wait_attachment(*args,**kwargs)
        if not att:return att
        src=att.get('src') or ''
        if 'presentation-image' not in (att.get('tid') or '') and not src.startswith('blob:'):
            return att
        for wait in (12000,20000):
            if kwargs.get('stop_event') and kwargs['stop_event'].is_set():break
            try:
                encoded,w,h=original_image(self.page,src,wait=wait)
                data=base64.b64decode(encoded,validate=True)
                ext=task_extension(data,'image')
                self.original=(src,data,'image/'+('jpeg' if ext=='jpg' else ext))
                return dict(att,w=w,h=h)
            except Exception:
                log.warning('Muse original unavailable, refusing to deliver the preview')
        raise self.stop_error('暂未取回 Muse 原图，请在原会话查看。未使用缩略图，也未重新提交。')

    def _full_image_src(self,att):
        if self.original:return None
        return self.engine._full_image_src(att)

    def extract_bytes(self,src,expect):
        if self.original and self.original[0]==src:
            return self.original[1],self.original[2],''
        return self.engine.extract_bytes(src,expect=expect)


def install(api):
    from types import SimpleNamespace
    import engine as core
    cls=core.MuseEngine
    if getattr(cls,'_mv_delivery',False):return 'v2'
    # Avoid speculative duplicate video submissions even after a prior 503.
    api.VIDEO_HEDGE=False
    wait,attached=cls._wait_attachment,cls._generate_attached
    src=inspect.getsource(wait)
    if not all(x in src for x in (ANCHOR,'self._scroll_bottom()', 'baseCnt','self._composer_unsent()','on_progress(milestone)')):
        raise RuntimeError('视频引擎轮询协议已变更')
    class StopRetry(core.MuseModelRefusalError):
        """Use the upstream non-retryable path when a send may have succeeded."""
    errors=SimpleNamespace(delivery=core.MuseDeliveryError,stop=StopRetry)
    task_context=ContextVar('mv_media_task',default=None)
    media_prompt=ContextVar('mv_media_prompt',default='')

    class LivePoll:
        def __init__(self,source,turn,expect,base_count):
            self.source,self.turn=source,turn
            self.expect,self.base_count=expect,base_count
        def __getattr__(self,key):
            return getattr(self.source,key)
        def _scroll_bottom(self):
            self.turn.show_reply(self.source.visible_reply)
            self.turn.snapshot['receipt']=self.source.receipt.value
            if self.source.failure:
                raise self.source.failure
            ack=self.turn.tick(allow_delivery=self.source.can_supplement())
            if ack and ack['state']=='posted':
                # A fast receipt may already have removed this entry from pending.
                key=self.turn.channel.last_posted_key
                self.source.follow(key)
                self.turn.show_question(None)
            if self.turn.channel.stop.is_set():
                raise StopRetry('已停止等待本轮生成，请在 Muse 确认任务状态。')
            return self.source._scroll_bottom()
        def attachments(self):
            items=self.source.attachments()
            if self.turn.monitor.open and media_count(items,self.expect)>self.base_count:
                # The engine opens a separate viewer immediately after this poll.
                # Finish the matched task while the step pane is still mounted.
                if not self.turn.channel.queue and not self.turn.sampled_before_viewer:
                    self.turn.sampled_before_viewer=True
                    change=self.turn.monitor.finish_sample(self.turn.channel.stop)
                    if change:self.turn.snapshot={**self.turn.snapshot,**change}
                self.turn.monitor.finish(False)
                self.turn.monitor.open=False
            return items

    @wraps(wait)
    def waiting(self,baseline_src,timeout,expect,on_progress=None,base_agent_cnt=0,
                base_att_cnt=0,stop_event=None,baseline_sources=None):
        job=_attempt.get()
        args=(base_agent_cnt,base_att_cnt,stop_event,baseline_sources)
        watcher=Watch(self,job,base_agent_cnt,base_att_cnt,time.monotonic,errors,expect) if job else None
        timing=task_context.get()
        source=watcher or self
        turn=None
        if watcher and timing and hasattr(api,'_mv_media_turn') and self.page:
            turn=api._mv_media_turn(self,timing,media_prompt.get(),stop_event)
            watcher.on_question=turn.show_question
            turn.message_keys=watcher.keys
            turn.channel.hashes=job.hashes
            source=LivePoll(source,turn,expect,base_att_cnt)
        try:
            found=wait(source,baseline_src,timeout,expect,None if watcher else on_progress,*args)
        except core.MuseModelRefusalError as exc:
            if watcher and not isinstance(exc,StopRetry) and watcher.visible_reply and str(exc).startswith('模型未生成媒体，仅返回文本:'):
                raise StopRetry(watcher.visible_reply) from exc
            raise
        finally:
            if turn:
                try:
                    if watcher:
                        turn.show_reply(watcher.notice or watcher.visible_reply)
                        turn.snapshot['receipt']=watcher.receipt.value
                        turn.snapshot['delivery']={'checks':watcher.checks,'current':watcher.current,
                                                   'warming':watcher.warming,'accepted':watcher.job.accepted,
                                                   'saw_warmup':watcher.saw_warmup,'saw_stop':watcher.saw_stop,
                                                   'notice':bool(watcher.notice)}
                    turn.close()
                except Exception:log.warning('Task activity unavailable at close')
        if not watcher:return found
        if watcher.failure:raise watcher.failure
        if watcher.refusal and not found:raise StopRetry(watcher.refusal)
        if found:
            job.accepted=job.retrieving=True
            job.stage(80)
        elif not (stop_event and stop_event.is_set()):
            raise StopRetry(watcher.timeout_message())
        return found

    @wraps(attached)
    def submit(self,prompt,expect,deadline,on_progress,stop_event,upload_hashes):
        timing=task_context.get()
        if timing:
            prompt=timing.with_supplements(prompt)
        token=media_prompt.set(prompt)
        try:return generate(self,prompt,expect,deadline,on_progress,stop_event,upload_hashes)
        finally:media_prompt.reset(token)

    def generate(self,prompt,expect,deadline,on_progress,stop_event,upload_hashes):
        job=Attempt(prompt,on_progress)
        job.hashes=upload_hashes
        token=_attempt.set(job)
        try:
            try:
                await_ready(self,job,deadline,stop_event)
            except RuntimeError as exc:
                raise StopRetry(str(exc)) from exc
            except Exception as exc:
                raise StopRetry('无法检查 Muse 的连接状态，本次尚未发送。') from exc
            if time.monotonic()>=deadline or (stop_event and stop_event.is_set()):
                raise StopRetry('等待连接已结束，本次尚未发送。')
            job.stage(16)
            timing=task_context.get()
            if timing and getattr(timing,'uploads',None):
                from reply_stream import mount_files, AttachmentError
                paths=[item for mid in timing.carried if mid in timing.uploads for item in timing.uploads[mid][1]]
                if paths:
                    try:
                        mount_files(self,paths,lambda:time.monotonic()>=deadline or (stop_event and stop_event.is_set()))
                    except AttachmentError as exc:
                        raise StopRetry(str(exc)) from exc
                    except Exception as exc:
                        raise StopRetry('换号时无法恢复追加附件，已停止提交。') from exc
                    upload_hashes.update(digest for _,digest in paths)
            source=ImageDelivery(self,StopRetry) if expect=='image' else self
            return attached(source,prompt,expect,deadline,on_progress,stop_event,upload_hashes)
        except (core.MuseDeliveryError,core.MuseQuotaExhaustedError,core.MuseServiceBusyError,
                core.MuseModelRefusalError,core.MuseAttachmentRejectedError):
            raise
        except Exception as e:
            if str(e)=='提示词发送未确认，已停止生成':
                raise StopRetry(str(e)) from e
            if job.sent:
                phase='取回作品失败' if job.retrieving else 'Muse 状态异常'
                raise StopRetry(phase+'，请先核对原对话。为避免重复生成，已停止自动提交。') from e
            raise
        finally:_attempt.reset(token)

    weekly = cls._QUOTA_EXHAUSTED_WEEKLY_RE
    cls._QUOTA_EXHAUSTED_WEEKLY_RE = re.compile(weekly.pattern+'|'+WEEKLY,weekly.flags)

    class Timing(api.TaskTiming):
        switches=0
        pending_quota=False
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self.confirmed={}
            self.carried={}
            self.uploads={}

        def with_supplements(self,prompt):
            if not self.carried:
                return prompt
            return prompt+'\n该会话中用户随后发送的消息（按原顺序）：\n'+'\n'.join(self.carried.values())

        def account(self,aid,attempt):
            task_context.set(self)
            if self.pending_quota:
                self.switches+=1
                # Snapshot only text positively acknowledged in this job. Never
                # forward a channel key, pending message, or prior account's reply.
                self.carried.update(self.confirmed)
            self.confirmed.clear()
            self.pending_quota=False
            self.route=[*getattr(self,'route',[]),dict(account=str(aid or ''),attempt=attempt,at=time.time(),quota=self.switches)]
            self.store.update_task(self.task_id,account=aid,attempt=attempt,progress=15,account_route=self.route,
                                   quota_switches=self.switches,quota_wait=False,mv_activity=None,last_error='')
        def error(self,message):
            self.pending_quota=bool(quota_failure.get())
            self.store.update_task(self.task_id,last_error=message,progress=14,quota_wait=self.pending_quota)

    # One automatic delivery failover per task, independent of other failure
    # categories. Reuse the existing pool's lease, deadline and cleanup logic.
    run=api._run_generation_locked
    failures=ContextVar('mv_delivery_failures',default=None)
    quota_failure=ContextVar('mv_quota_failure',default=False)
    record=api._record_generation_failure
    media_route=install_media_leases(api)
    signature=inspect.signature(run)

    def run_route(args,route):
        # Normally the engine handles retries itself. If its fixed retry count
        # or 60 s guard expires first, continue with the SAME remaining budget.
        callback=args.get('on_account')
        count=0
        def assigned(aid,attempt):
            nonlocal count
            count+=1
            route.seen.add(aid)
            if route.manual and route.manual.account!=aid:
                route.manual.moved=aid
            if callback:
                callback(aid,count)
        args['on_account']=assigned
        start=time.monotonic()
        initial=args.get('deadline')
        limit=initial if initial is not None else start+args['timeout']
        queued=args.get('queued',0)
        pool_size=len(api.store.accounts)
        while True:
            before=len(route.exhausted)
            try:
                return run(**args)
            except core.MuseQuotaExhaustedError:
                stop=args.get('stop_event')
                if (args.get('account_id') or len(route.exhausted)==before or
                        len(route.seen)>=pool_size or (stop and stop.is_set())):
                    raise
                args['deadline']=limit+route.wait
                args['queued']=queued+route.wait
                args['on_acquired']=None
                if time.monotonic()>=args['deadline'] or (
                        args.get('queue_timeout') and args['queued']>=args['queue_timeout']):
                    raise
                route.exhausted.update(route.seen)

    @wraps(run)
    def bounded(*a,**kw):
        args=signature.bind(*a,**kw).arguments
        route=SimpleNamespace(kind=args['kind'],pinned=bool(args.get('account_id')),exhausted=set(),seen=set(),reason='',wait=0.)
        route.manual=None if route.pinned else getattr(api,'_mv_manual',None)
        route_token=media_route.set(route)
        context_token=task_context.set(None)
        token=failures.set(0)
        quota_token=quota_failure.set(False)
        try:return run_route(args,route)
        finally:
            media_route.reset(route_token)
            timing=task_context.get()
            if timing:
                for temp,_ in getattr(timing,'uploads',{}).values():
                    temp.cleanup()
            task_context.reset(context_token)
            quota_failure.reset(quota_token)
            failures.reset(token)
    @wraps(record)
    def account_failure(acc,exc,kind='video'):
        quota_failure.set(isinstance(exc,core.MuseQuotaExhaustedError))
        route=media_route.get()
        if route is not None and quota_failure.get():
            if route.pinned:
                record(acc,exc,kind=kind)
                return StopRetry(str(exc))
            route.reason=str(exc)
            route.exhausted.add(acc['id'])
            if kind=='image':
                quota_memory(api).record('image',acc['id'])
        result=record(acc,exc,kind=kind)
        n=failures.get()
        if kind=='video' and n is not None and isinstance(exc,core.MuseDeliveryError):
            failures.set(n+1)
            if n>=1:return StopRetry('送达重试仍未成功，已停止继续提交。请检查 Muse 对话和网络连接。')
        return result
    cls._wait_attachment=waiting
    cls._generate_attached=submit
    api.TaskTiming=Timing
    api._run_generation_locked=bounded
    api._record_generation_failure=account_failure
    cls._mv_delivery=True
    return 'v2'
