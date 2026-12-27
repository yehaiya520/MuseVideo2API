"""MuseVideo2API's video delivery policy. No edits to the upstream checkout."""
from __future__ import annotations
import inspect
import json
import logging
from functools import wraps
from contextvars import ContextVar

log = logging.getLogger("musevideo.delivery")
# Read only visible status lines after the current user bubble. Sidebar, prompt
# content, hidden controls and other turns must never trigger another charge.
PROBE = r"""(function(prefix){
 const side='aside,nav,[role="complementary"],[data-testid^="hatch-status-panel"],[data-testid^="hatch-side-chats"],[data-testid="hatch-thread-row"],[aria-hidden="true"],[hidden]';
 const visible=n=>!!n && !n.closest(side) && n.getClientRects().length>0 && getComputedStyle(n).visibility!=='hidden';
 const users=[...document.querySelectorAll('div.hatch-chat-groupable-bubble.bg-chat-user-bubble,div.hatch-chat-groupable-bubble[class*="hatch-user-bubble-bg"],[data-message-author-role="user"]')].filter(visible);
 const last=users.at(-1);
 const valid=last && (!prefix || (last.innerText||'').replace(/\s+/g,'').includes(prefix));
 const out={current:!!valid,delivery:'',draft:false};
 if(!valid){
   const ta=document.querySelector('textarea');
   out.draft=!!(prefix && ta && ta.value.replace(/\s+/g,'').startsWith(prefix));
   return out;
 }
 const rx=/^(?:未确认送达|尚未确认送达|送达未确认|未能送达|未送达|发送失败|消息发送失败|正在发送|发送中|delivery not confirmed|still sending|not delivered|failed to send|message not sent)[.。…！! ]*(?:点击重试|重试|retry|try again)?$/i;
 // Traverse following siblings at every depth, skipping whole inactive subtrees.
 function visit(n){
   if(n.nodeType===3){
     const s=n.nodeValue.trim();
     if(s.length<90 && rx.test(s) && visible(n.parentElement))out.delivery=s;
   }else if(n.nodeType===1 && !n.matches(side+',script,style,textarea,[contenteditable=true],.hatch-chat-groupable-bubble')){
     for(let c=n.firstChild;c&&!out.delivery;c=c.nextSibling)visit(c);
   }
 }
 for(let a=last;a&&a!==document.body&&!out.delivery;a=a.parentElement)
   for(let b=a.nextSibling;b&&!out.delivery;b=b.nextSibling)visit(b);
 return out;
})"""
ANCHOR="document.body ? (document.body.innerText||'').slice(-1200) : ''"
_attempt=ContextVar("mv_request",default=None)

class Attempt:
    def __init__(self,prompt,report):
        self.prefix=''.join(prompt.split())[:48]
        self.report=report
        self.phase=None
        self.accepted=False
        self.retrieving=False
        self.sent=False
    def stage(self,n):
        if self.phase==n:return
        self.phase=n
        if self.report:
            try:self.report(n)
            except Exception:log.warning("Cannot record video stage %s",n)

class Watch:
    """Per-call view of the engine. Upstream owns polling, extraction and files.
    Keep the normal page object untouched for other jobs, threads and images.
    """
    def __init__(self,engine,attempt,base,att_base,clock,errors):
        self.engine,self.job,self.base,self.att_base=engine,attempt,base,att_base
        self.clock,self.errors=clock,errors
        self.start=clock()
        self.signal=''
        self.since=0
        self.probe=PROBE+'('+json.dumps(attempt.prefix)+')'
        self.failure=None
        self.last_ok=self.start
        self.checks=0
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
        if len(items)>self.att_base and any(
            a.get('videoWrapper') or a.get('vSrc') or a.get('hasVideo') or
            'presentation-video' in (a.get('tid') or '') for a in items[self.att_base:]):
            self.job.accepted=True
            self.job.stage(50)
        return items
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
        if st.get('cnt',0)<=self.base:st['txt']=''
        self.observe(st,data)
        return json.dumps(st)
    def observe(self,st,data):
        now=self.clock()
        elapsed=now-self.start
        self.last_ok=now
        self.checks+=1
        if st.get('cnt',0)>self.base:
            self.job.accepted=True
            if self.job.phase!=50:self.job.stage(40)
        if self.job.accepted:return
        hint=data.get('delivery','') if data.get('current') else ''
        flag='pending' if hint.lower().startswith(('still sending','正在发送','发送中')) else 'failed' if hint else 'draft' if data.get('draft') else ''
        if flag!=self.signal:
            self.since,self.signal=now,flag
        stable=now-self.since
        if flag:
            self.job.stage(21 if flag!='draft' else 22)
            if elapsed>=30 and stable>=8 and flag=='failed':
                self.failure=self.errors.delivery("Muse 持续未确认送达，未收到回复或视频卡片。")
            elif elapsed>=32 and stable>=15 and flag=='draft' and not st.get('stop'):
                self.failure=self.errors.delivery("提示词仍留在输入框，未产生消息或回复。")
        elif st.get('stop'):
            self.job.stage(25)
        else:
            self.job.stage(20)
        if elapsed>=90 and not self.failure and not st.get('stop'):
            self.failure=self.errors.stop("90 秒内没有取得 Muse 送达结果。为避免重复生成，已停止自动提交，请先核对原对话。")

def install(api):
    import time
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

    @wraps(wait)
    def waiting(self,baseline_src,timeout,expect,on_progress=None,base_agent_cnt=0,
                base_att_cnt=0,stop_event=None,baseline_sources=None):
        job=_attempt.get()
        args=(base_agent_cnt,base_att_cnt,stop_event,baseline_sources)
        if expect!='video' or not job:
            return wait(self,baseline_src,timeout,expect,on_progress,*args)
        watcher=Watch(self,job,base_agent_cnt,base_att_cnt,time.monotonic,errors)
        found=wait(watcher,baseline_src,timeout,expect,None,*args)
        if watcher.failure:raise watcher.failure
        if found:
            job.accepted=job.retrieving=True
            job.stage(80)
        elif not (stop_event and stop_event.is_set()):
            raise StopRetry('已收到 Muse 回复，但在时限内未取到新视频。请先核对原对话，已停止重复提交。' if job.accepted else
                            '等待 Muse 送达确认超时，未取得视频。请先核对原对话，已停止重复提交。')
        return found

    @wraps(attached)
    def submit(self,prompt,expect,deadline,on_progress,stop_event,upload_hashes):
        if expect!='video':
            return attached(self,prompt,expect,deadline,on_progress,stop_event,upload_hashes)
        job=Attempt(prompt,on_progress)
        token=_attempt.set(job)
        job.stage(16)
        try:
            return attached(self,prompt,expect,deadline,on_progress,stop_event,upload_hashes)
        except (core.MuseDeliveryError,core.MuseQuotaExhaustedError,core.MuseServiceBusyError,
                core.MuseModelRefusalError,core.MuseAttachmentRejectedError):
            raise
        except Exception as e:
            if job.sent:
                phase='取回视频失败' if job.retrieving else 'Muse 状态异常'
                raise StopRetry(phase+'，请先核对原对话。为避免重复生成，已停止自动提交。') from e
            raise
        finally:_attempt.reset(token)

    class Timing(api.TaskTiming):
        def account(self,aid,attempt):
            self.store.update_task(self.task_id,account=aid,attempt=attempt,progress=15)
        def error(self,message):
            self.store.update_task(self.task_id,last_error=message,progress=14)

    # One automatic delivery failover per task, independent of other failure
    # categories. Reuse the existing pool's lease, deadline and cleanup logic.
    run=api._run_generation_locked
    failures=ContextVar('mv_delivery_failures',default=None)
    record=api._record_generation_failure
    @wraps(run)
    def bounded(*a,**kw):
        token=failures.set(0)
        try:return run(*a,**kw)
        finally:failures.reset(token)
    @wraps(record)
    def account_failure(acc,exc,kind='video'):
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
