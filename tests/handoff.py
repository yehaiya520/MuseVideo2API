"""Isolated real engine leases, injected engine outcomes, no external network."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch
import asyncio
import json
import logging
import os
import sys
import tempfile
import threading
import time

import delivery
import reply_stream as rs

root=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as temp:
    os.environ.update(MUSE2API_HOME=temp,MUSE2API_HOME_DIR=temp,MUSE2API_PROFILE_ROOT=temp)
    sys.path.append(str(root))
    import app as api, engine, store
    assert Path(api.CFG.data_dir).resolve().is_relative_to(Path(temp).resolve())
    logging.disable(logging.CRITICAL)
    delivery.install(api)
    rs.install(api)
    api._bind_account_proxy=api._clear_account_proxy=api._sync_cookies=api._renew_and_persist=Mock(return_value=None)
    api.engine=Mock()
    api.engine.current_acc_id=None
    pool=api.ACCOUNT_POOL
    memory=delivery.quota_memory(api)
    quota=api.MuseQuotaExhaustedError
    def reset(n):
        assert not pool.busy_accounts and not api.GEN_LOCK.locked()
        memory.until.clear()
        api.store.accounts=[dict(id=f'id{i:04}',cookies={'demo':str(i)},enabled=True,ok=True)
                            for i in range(n)]
        api.engine.reset_mock()
        return api.store.accounts
    def chat(prompt='hello',aid='id0000'):
        return list(api.safe_chat_stream({},prompt,None,30,aid))
    def assignments(seq):
        return [v.info['assignment'] for v in seq if isinstance(v,rs.Activity) and 'assignment' in v.info]

    for text in ('video_daily_budget_exhausted','你已达到每周视频生成数量上限。立即升级即可创建更多视频。','本周额度已用完。',
                 'You have reached your weekly video limit.','抱歉，当前账号的聊天额度已用完。'):
        assert rs.quota_notice(text),text
    for text in ('你已达到每周视频生成数量上限吗？','已达到上限的意思是……','示例：额度已用完。',
                 '未确认送达','额度已恢复。','如果额度已耗尽，请稍后再试。','生成完成。','此内容无法生成。',
                 '额度已耗尽，但已经恢复。','“你已达到每周视频生成数量上限。”','Your quota is not exhausted.'):
        assert not rs.quota_notice(text),text

    reset(3)
    seen=[]
    data=rs.Upload(name='原件.txt',data='data:text/plain;base64,YWJj')
    original=rs.NativePrompt('上一轮：青色。\n这轮：文件。',[data])
    def send(_,prompt,*args,**kw):
        relay=rs._chat_relay.get()
        aid=kw['account_id']
        seen.append(aid)
        assert pool.busy_accounts=={aid}
        assert prompt.files[0].data==data.data
        if len(seen)==1:
            yield rs.Activity(api.engine,'上传原件')
            channel=rs.Channel(kw['stop_event'])
            channel.accept(rs.FollowUp(id='file12345678',text='看附件',files=[data]))
            channel.queue.popleft()
            channel.posted_keys={'text12345678':1,'file12345678':2,'noack12345678':3}
            relay.confirmed.update(file12345678='看附件',text12345678='换成蓝色')
            channel.accept(rs.FollowUp(id='wait12345678',text='排队中'))
            relay.capture(channel)
            channel.cleanup()
            raise quota('消息额度已用完。')
        assert prompt.startswith(original) and prompt.endswith('换成蓝色\n看附件')
        assert prompt.count('看附件')==1 and '排队中' not in prompt
        path=Path(prompt.extra_paths[0][0])
        assert path.read_bytes()==b'abc'
        if len(seen)==2:raise quota('消息额度已用完。')
        yield '已读'
    api.engine.chat_stream.side_effect=send
    seq=chat(original)
    assert ''.join(seq)=='已读' and len(set(seen))==3
    assert [a['quota'] for a in assignments(seq)]==[0,1,2]
    assert any(getattr(v,'info',{}).get('unsent')==['wait12345678'] for v in seq)
    assert not Path(api.engine.chat_stream.call_args.args[1].extra_paths[0][0]).exists()
    print('A1-3: chat + native originals + ordered confirmed uploads + unsent IDs, 3 owners')

    def generate(kind,budget,n,fail,halt=False):
        accounts=reset(n)
        calls=[]
        timing=api.TaskTiming(api.store,'demo')
        def run(_,prompt,**kw):
            aid=kw['account_id']
            calls.append(aid)
            assert pool.busy_accounts=={aid}
            assert prompt=='同一请求' and kw['reference_image']=='ref'
            if len(calls)<=fail:raise quota('额度已耗尽')
            return {'filename':'ok'}
        api.engine.generate.side_effect=run
        with patch.object(api.store,'update_task') as update:
            try:
                result,owner=api._run_generation('同一请求',kind,budget,reference_images=['ref'],
                    on_account=timing.account,on_acquired=timing.acquired,on_error=timing.error)
                assert not halt and result['filename']=='ok' and owner==calls[-1]
            except quota:
                assert halt
            assert all(v.args[0]=='demo' for v in update.call_args_list)
        assert len(calls)==len(set(calls))==min(n,fail+1)
        assert [v['account'] for v in timing.route]==calls
        assert [v['attempt'] for v in timing.route]==list(range(1,len(calls)+1))
        assert timing.switches==len(calls)-1
        return calls
    from types import SimpleNamespace
    from threading import Event
    for resource in ('image','video','chat'):
        selected=api._mv_manual=SimpleNamespace(account='id0002',closed=Event(),moved='')
        if resource=='chat':
            reset(3)
            prompt=rs.ContextPrompt('临时指定')
            prompt.temporary_account=prompt.preferred_account=selected.account
            def send_selected(_,text,*args,**kw):
                if kw['account_id']==selected.account:raise quota('消息额度已用完。')
                yield '已收到'
            api.engine.chat_stream.side_effect=send_selected
            owners=[a['account'] for a in assignments(chat(prompt))]
        else:owners=generate(resource,300,3,1)
        assert len(owners)==2 and owners[0]==selected.account and owners[1]!=owners[0],owners
        assert selected.moved==owners[1] and not pool.busy_accounts
    del api._mv_manual
    for kind in ('image','video'):
        generate(kind,45,3,2)
        generate(kind,300,11,9)
        generate(kind,300,3,3,True)
    print('A4/6: short budget + >4 quota switches + exhaustion for video and image')

    reset(2)
    api.engine.generate.side_effect=quota('图片额度已耗尽')
    try:
        api._run_generation('固定账号','image',300,account_id='id0000')
    except engine.MuseModelRefusalError as e:
        assert '图片额度已耗尽' in str(e)
    else:raise AssertionError('Pinned owner silently changed')
    assert api.engine.generate.call_count==1
    acc=reset(3)
    acc[1]['video_cooldown_until']=time.time()+600
    def chat_video(_,prompt,*args,**kw):
        if kw['account_id']=='id0000':raise quota('视频周额度已耗尽')
        yield 'OK'
    api.engine.chat_stream.side_effect=chat_video
    assert [a['account'] for a in assignments(chat())]==['id0000','id0002']
    acc=reset(2)
    memory.record('upload','id0000')
    memory.record('image','id0000')
    api.engine.chat_stream.side_effect=lambda *args,**kw: iter(['ok'])
    assert assignments(chat(original))[0]['account']=='id0001'
    assert assignments(chat())[0]['account']=='id0000'
    with patch('time.monotonic',return_value=time.monotonic()+310):
        assert memory.blocked('upload')==memory.blocked('image')==set()
    print('Pinned owner, video cooldown, independent upload/image backoff and expiry passed')

    acc=reset(4)
    acc[1]['enabled']=False
    pool.busy_accounts.add(acc[2]['id'])
    def limited(_,prompt,*args,**kw):
        if kw['account_id']=='id0000':raise quota('额度已耗尽')
        yield prompt
    api.engine.chat_stream.side_effect=limited
    assert [a['account'] for a in assignments(chat())]==['id0000','id0003']
    pool.release('id0002')
    reset(2)
    api.engine.chat_stream.side_effect=quota('消息额度已耗尽')
    try: chat()
    except api.MuseGenerationError as e: assert '消息额度已耗尽' in str(e)
    else: raise AssertionError
    assert api.engine.chat_stream.call_count==2
    for problem in [engine.MuseModelRefusalError('拒绝'),engine.MuseDeliveryError('未确认送达'),TimeoutError()]:
        reset(3)
        api.engine.chat_stream.side_effect=problem
        try: chat()
        except type(problem):pass
        else:raise AssertionError
        assert api.engine.chat_stream.call_count==1
    for mode in ['stop','delivered']:
        acc=reset(3)
        acc[0]['video_cooldown_until']=time.time()+500
        def finish(*args,**kw):
            if mode=='stop':kw['stop_event'].set()
            else:yield rs.Activity(api.engine,'视频已取回',video={'filename':'demo.mp4'})
            raise quota('视频额度已用完')
        api.engine.chat_stream.side_effect=finish
        chat()
        assert api.engine.chat_stream.call_count==1
        assert bool(acc[0]['video_cooldown_until'])==(mode=='stop')
        assert len(acc[0].get('video_timestamps',[]))==(mode=='delivered')
    print('A6-8: busy, disabled, exhausted, delivery, refusal, cancel, obtained result')
    reset(4)
    barrier=threading.Barrier(2)
    def parallel(_,p,*args,**kw):
        if kw['account_id'] in ('id0000','id0001'):
            rs._chat_relay.get().confirmed['key']='补充'+p
            barrier.wait(timeout=4)
            raise quota('消息额度已耗尽')
        yield p
    api.engine.chat_stream.side_effect=parallel
    with ThreadPoolExecutor(2) as executor:
        jobs=[executor.submit(chat,str(i),f'id{i:04}') for i in range(2)]
        for i,job in enumerate(jobs):
            answer=''.join(job.result(timeout=10))
            assert answer.startswith(str(i)) and answer.endswith('补充'+str(i))
    print('A8: parallel jobs isolated')
    # An earlier lease records a cooldown while this request is sleeping
    # INSIDE pool.acquire. Signal the actual condition wait, not a guessed delay.
    wrong=[]
    for resource in ('chat','upload','image'):
        reset(2)
        pool.busy_accounts.update(['id0000','id0001'])
        waiting=threading.Event()
        native_wait=pool.cond.wait
        def entered(timeout=None):
            waiting.set()
            return native_wait(timeout)
        api.engine.chat_stream.side_effect=lambda *a,**kw: iter(['ok'])
        api.engine.generate.side_effect=lambda *a,**kw: {'filename':'ok'}
        with patch.object(pool.cond,'wait',entered), ThreadPoolExecutor(1) as ex:
            if resource=='image':
                job=ex.submit(api._run_generation,'画一朵花','image',45)
            else:
                job=ex.submit(chat,original if resource=='upload' else 'hello')
            try:
                assert waiting.wait(3)
                memory.record(resource,'id0000')
                pool.release('id0000')
                pool.release('id0001')
                result=job.result(timeout=5)
                owner=result[1] if resource=='image' else assignments(result)[0]['account']
                if api.store.accounts[0].get('use_count'):
                    wrong.append((resource,'phantom use'))
                if owner!='id0001':wrong.append((resource,owner))
            finally:
                if not waiting.is_set():
                    pool.release('id0000')
                    pool.release('id0001')
        assert not pool.busy_accounts and not api.GEN_LOCK.locked()
    assert not wrong,('sent to account cooled while waiting',wrong)
    # One-image lease can be stale more than once. Advancing the fake clock
    # verifies that no recheck buys a fresh queue timeout.
    from types import SimpleNamespace
    isolated=SimpleNamespace(store=api.store,ACCOUNT_POOL=Mock())
    reset(3)
    times=[100.]
    def stale_image(**kw):
        i=int(times[0]-100)
        times[0]+=1
        account=api.store.accounts[i]
        if i<2:delivery.quota_memory(isolated).record('image',account['id'])
        return account
    # Use a distinct pool so its captured acquire can simulate a competing task.
    original_acquire=Mock(side_effect=stale_image)
    isolated.ACCOUNT_POOL.acquire=original_acquire
    ctx=delivery.install_media_leases(isolated)
    token=ctx.set(SimpleNamespace(kind='image',exhausted=set(),reason='',wait=0.))
    with patch('time.monotonic',side_effect=lambda:times[0]):
        chosen=isolated.ACCOUNT_POOL.acquire(timeout=5)
    assert chosen['id']=='id0002'
    assert [entry.kwargs['timeout'] for entry in original_acquire.call_args_list]==[5,4,3]
    assert [entry.args[0] for entry in isolated.ACCOUNT_POOL.release.call_args_list]==['id0000','id0001']
    assert ctx.get().wait==3
    ctx.reset(token)
    for kind in ('image','chat'):
        reset(2)
        with patch.object(api.store,'update_account',side_effect=OSError('disk full')):
            try:
                if kind=='chat':chat()
                else:api._run_generation('图片','image',45)
            except OSError:pass
            else:raise AssertionError('write failure swallowed')
        assert not pool.busy_accounts and not api.GEN_LOCK.locked()
        assert not api.engine.chat_stream.called and not api.engine.generate.called
    print('P1: queued requests skip newly cooled chat, upload and image accounts')
    reset(1000)
    def batch(_,prompt,*args,**kw):
        if kw['account_id']!='id0999':raise quota('消息额度已耗尽')
        yield prompt
    api.engine.chat_stream.side_effect=batch
    with patch.object(store,'_write',return_value=None):
        start=time.perf_counter()
        seq=chat()
        elapsed=time.perf_counter()-start
    assert len(set(a['account'] for a in assignments(seq)))==1000
    assert ''.join(seq)=='hello' and api.engine.chat_stream.call_count==1000
    print('A9: 1000 real leases, synthetic outcomes, store writes mocked, %.3fs'%elapsed)
    acc=reset(1000)
    for a in acc[1:-1]:
        a['enabled']=False
    start=time.perf_counter()
    assert len(assignments(chat()))==2
    assert api.engine.chat_stream.call_args.kwargs['account_id']=='id0999'
    persisted=json.loads(Path(api.CFG.accounts_file).read_text(encoding='utf8'))
    assert len(persisted)==1000 and persisted[-1]['id']=='id0999' and persisted[-1]['ok']
    print('A9: 1000-account pool with real disk writes and 998 disabled, %.3fs'%(time.perf_counter()-start))
    # Read the endpoint all the way past [DONE], including final bookkeeping.
    async def run_sse():
        route=next(r for r in api.app.routes if getattr(r,'path',None)=='/v1/chat/completions')
        reply=await route.dependant.call(api.ChatRequest(prompt='hi',stream=True))
        lines=[part[5:].strip() async for part in reply.body_iterator if part.startswith('data:')]
        assert lines.pop()=='[DONE]'
        return ''.join(json.loads(line)['choices'][0]['delta'].get('content','') for line in lines)
    accounts=reset(2)
    def authenticate(*a,**kw):
        if kw['account_id']=='id0000':
            raise api.MuseAuthError('登录过期')
        yield 'success'
    api.engine.chat_stream.side_effect=authenticate
    assert asyncio.run(run_sse())=='success'
    assert accounts[0]['ok'] is False and accounts[0]['note']=='登录过期',accounts[0]
    assert accounts[1]['ok'] and accounts[1]['note']==''
    accounts=reset(2)
    pool.busy_accounts.add('id0000')
    try:
        stream=asyncio.run(run_sse())
    finally:
        pool.release('id0000')
    assert stream=='success'
    assert 'checked_at' not in accounts[0] and not accounts[0].get('use_count'),accounts[0]
    assert accounts[1]['use_count']==1 and accounts[1]['ok']
    async def protocol(endpoint,request):
        reply=await endpoint(request)
        if request.stream:
            content=''.join([part async for part in reply.body_iterator])
            events=[json.loads(line[5:]) for line in content.splitlines() if line.startswith('data:')]
            assert events[-1]['type'] in ('message_stop','response.completed')
            text=''.join(e['delta'] if e['type']=='response.output_text.delta' else e['delta']['text']
                         for e in events if e['type'] in ('response.output_text.delta','content_block_delta'))
            assert text=='success',content
        else:
            assert 'success' in json.dumps(reply),reply
    for streaming in [False,True]:
        for endpoint,request in [
            (api.responses_api,api.ResponsesRequest(input='hi',stream=streaming)),
            (api.anthropic_messages,api.AnthropicMessagesRequest(messages=[dict(role='user',content='hi')],stream=streaming))
        ]:
            accounts=reset(2)
            asyncio.run(protocol(endpoint,request))
            assert [a.get('use_count',0) for a in accounts]==[1,1]
            assert [a['ok'] for a in accounts]==[False,True]
    print('SSE: no false health recovery or phantom usage on preferred account')
    # A busy queue can cross the local wait threshold. Only native turns
    # keep waiting. Even after the reminder there is just one engine send.
    reset(1)
    sent=[]
    def native_reply(_,prompt,*args,**kw):
        sent.append((str(prompt),list(getattr(prompt,'files',[]))))
        yield 'model_overloaded'
    api.engine.chat_stream.side_effect=native_reply
    prompt=rs.ContextPrompt('生成一个小猫钓鱼视频，9:16宽高比，15秒')
    prompt.listen=True
    with patch.object(api,'GEN_LOCK',api.ConcurrencyLock(1)):
        assert api.GEN_LOCK.acquire(timeout=1)
        try:
            stream=api.safe_chat_stream({},prompt,None,.05,'id0000')
            assert next(stream).info['waiting'] and not sent
        finally:
            api.GEN_LOCK.release()
        assert ''.join(stream)=='model_overloaded'
    assert sent==[(str(prompt),[])]
    async def native_request(previous):
        route=next(r for r in api.app.routes if getattr(r,'path',None)=='/studio-chat/turn')
        req=rs.NativeTurn(previous_account=previous,files=[data],messages=[
            dict(role='user',content='历史消息'),dict(role='assistant',content='原回复'),
            dict(role='user',content='  换成这张图再生成一遍  ')])
        reply=await route.dependant.call(req)
        lines=[part[5:].strip() async for part in reply.body_iterator if part.startswith('data:')]
        assert lines.pop()=='[DONE]'
        assert ''.join(json.loads(line)['choices'][0]['delta'].get('content','') for line in lines)=='model_overloaded'
    asyncio.run(native_request('id0000'))
    assert sent[-1]==('  换成这张图再生成一遍  ',[data]),sent[-1][0]
    asyncio.run(native_request('other'))
    assert len(sent)==3 and sent[-1][1]==[data] and '历史消息' in sent[-1][0] and sent[-1][0].endswith(sent[-2][0])
    reset(2)
    # Force the preliminary selection elsewhere. A live conversation should
    # prefer the actual owner even for an attachment-only message.
    visits_native=[]
    def inspect_native(_,prompt,*args,**kw):
        visits_native.append((kw['account_id'],str(prompt),list(getattr(prompt,'files',[]))))
        yield 'ok'
    api.engine.chat_stream.side_effect=inspect_native
    async def answer(text='选第二项',detached=False,thread='',error=''):
        route=next(r for r in api.app.routes if getattr(r,'path',None)=='/studio-chat/turn')
        req=rs.NativeTurn(previous_account='id0001',choice_reply=bool(text),detached=detached,
                          previous_thread=thread,files=[data]*3 if thread else [data],
                          messages=[dict(role='user',content='原任务'),dict(role='assistant',content='请确认'),
                                    dict(role='user',content=text)])
        reply=await route.dependant.call(req)
        parts=[part[5:].strip() async for part in reply.body_iterator if part.startswith('data:')]
        if error:
            assert error in json.loads(parts[-1])['error']['message'],parts
        else:assert parts[-1]=='[DONE]'
    asyncio.run(answer())
    assert visits_native[-1]==('id0001','选第二项',[])
    asyncio.run(answer(''))
    assert visits_native[-1]==('id0001','',[data])
    asyncio.run(answer(detached=True))
    assert visits_native[-1][0]=='id0001' and '原任务' in visits_native[-1][1] and visits_native[-1][2]==[data]
    pool.busy_accounts.add('id0001')
    try:asyncio.run(answer())
    finally:pool.release('id0001')
    assert visits_native[-1][0]=='id0000' and visits_native[-1][1:]==visits_native[-2][1:]
    reset(2)
    def quota_native(*args,**kw):
        yield from inspect_native(*args,**kw)
        if kw['account_id']=='id0001':raise quota('消息额度已耗尽')
    api.engine.chat_stream.side_effect=quota_native
    asyncio.run(answer())
    assert visits_native[-2]==('id0001','选第二项',[]) and visits_native[-1]==visits_native[-3]
    reset(2)
    api.engine.chat_stream.side_effect=inspect_native
    pool.busy_accounts.add('id0001')
    release=threading.Timer(.2,pool.release,args=('id0001',))
    release.start()
    before=len(visits_native)
    try:asyncio.run(answer('',thread='exact'))
    finally:release.join()
    assert visits_native[before:]==[('id0001','',[data]*3)]
    api.engine.chat_stream.side_effect=quota_native
    asyncio.run(answer('',thread='exact',error='消息额度已耗尽'))
    assert visits_native[before:]==[('id0001','',[data]*3)]*2
    asyncio.run(answer('',thread='exact',error='工作台未发送附件'))
    assert len(visits_native)==before+2  # owner cooling, no blind upload elsewhere
    print('Busy file-only owner restored once, quota and cooldown never leak originals')
    print('Native affinity, immediate vs detached choice, original-only input, busy and quota fallback passed')
    # A lost SSE must transfer a verified page to the passive reader and
    # release the scarce resources. No second engine attempt is allowed.
    reset(2)
    from uuid import uuid4
    prompt=rs.ContextPrompt('原话')
    prompt.listen=True
    prompt.delivery_id=str(uuid4())
    ready=threading.Event()
    finished=threading.Event()
    def detached(_,p,*args,**kw):
        relay=rs._chat_relay.get()
        aid=kw['account_id']
        yield rs.Activity(api.engine,thread='confirmed')
        assert kw['stop_event'].wait(3)
        listener=Mock(account=aid,thread='confirmed',token='demo',snapshot=None)
        listener.closed=threading.Event()
        def observe(api):
            assert not pool.busy_accounts and not api.GEN_LOCK.locked()
            ready.set()
            finished.wait(3)
        listener.listen.side_effect=observe
        relay.inbox=listener
    api.engine.chat_stream.side_effect=detached
    stream=api.safe_chat_stream({},prompt,None,30,'id0001')
    for part in stream:
        if isinstance(part,rs.Activity) and part.info.get('thread'):break
    stream.close()
    try:
        assert ready.wait(3)
        lookup=next(r.endpoint for r in api.app.routes if getattr(r,'path','')=='/studio-chat/recovered')
        req=rs.RecoveryRequest(account='id0001',thread='confirmed',delivery_id=prompt.delivery_id)
        assert lookup(req)==dict(thread='confirmed',inbox='demo')
        for key,val in (('thread','other'),('account','id0000'),('delivery_id',str(uuid4()))):
            assert not lookup(req.model_copy(update={key:val}))
        assert api.engine.chat_stream.call_count==1
    finally:finished.set()
    print('SSE disconnect releases leases, reconnect requires exact account, thread and delivery')
    # P3. Leave the engine's real semaphore, account selection, event queue,
    # worker threads and cleanup intact. Substitute network I/O and disk writes.
    reset(1000)
    jobs=1200
    lock=threading.Lock()
    active=set()
    visits={}
    errors=[]
    peaks=[]
    def loaded(cookies,prompt,*args,**kw):
        i=int(prompt.split('\n')[0])
        aid=kw['account_id']
        with lock:
            if aid in active or aid not in pool.busy_accounts or str(int(aid[2:]))!=cookies['demo']:
                errors.append(('collision',aid,i))
            active.add(aid)
            peaks.append(len(active))
            attempts=visits.setdefault(i,[])
            assert aid not in attempts
            attempts.append(aid)
        try:
            time.sleep(.002)
            if i%19==0:
                # A full output queue must not strand a worker on disconnect.
                for part in range(180):
                    yield str(part)
            elif i%17==0:
                kw['stop_event'].set()
                raise quota('消息额度已耗尽')
            else:
                if i%7==0 and len(attempts)==1:
                    rs._chat_relay.get().confirmed['extra']='补充'+str(i)
                    raise quota('消息额度已耗尽')
                yield prompt
        finally:
            with lock:
                active.remove(aid)

    def client(i):
        start=time.perf_counter()
        stream=api.safe_chat_stream({},str(i),None,20,'id0000')
        if i%19==0:
            assert next(stream).info['assignment']['attempt']==1
            assert next(stream)=='0'
            time.sleep(.005)
            stream.close()
        else:
            seq=list(stream)
            answer=''.join(seq)
            assert [a['account'] for a in assignments(seq)]==visits[i]
            if i%17==0:
                assert not answer and len(visits[i])==1
            elif i%7==0:
                assert len(visits[i])==2 and answer.startswith(str(i)+'\n') and answer.endswith('补充'+str(i))
            else:
                assert len(visits[i])==1 and answer==str(i)
        return time.perf_counter()-start

    api.engine.chat_stream.side_effect=loaded
    with patch.object(api,'GEN_LOCK',api.ConcurrencyLock(16)),patch.object(store,'_write',return_value=None):
        start=time.perf_counter()
        with ThreadPoolExecutor(32) as ex:
            samples=sorted(ex.map(client,range(jobs)))
        deadline=time.monotonic()+5
        while api.GEN_LOCK.locked() and time.monotonic()<deadline:
            time.sleep(.01)
        elapsed=time.perf_counter()-start
        assert not errors and not active and not pool.busy_accounts and not api.GEN_LOCK.locked(),errors[:3]
        assert 1<max(peaks)<=16 and len(visits)==jobs
        assert all(len(visits[i])==1 for i in range(0,jobs,19))
        handoffs=sum(len(ids)-1 for ids in visits.values())
        assert len(memory.blocked('chat'))==handoffs
        print(f'P3: 1000 accounts, {jobs} synthetic requests, 32 clients, peak {max(peaks)}, '
              f'{handoffs} handoffs, {len(range(0,jobs,19))} disconnects, '
              f'{sum(i%19!=0 for i in range(0,jobs,17))} cancellations, '
              f'{jobs/elapsed:.1f} req/s, p50/p95/p99 ms:',
              *(round(samples[jobs*p//100]*1000,1) for p in (50,95,99)))
    reset(0)
