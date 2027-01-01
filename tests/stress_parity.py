"""Isolated regression for long native requests, steps, widgets and subscription fanout."""
from pathlib import Path
import tempfile
from unittest.mock import patch
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from playwright.sync_api import sync_playwright

import delivery
import reply_stream as rs
import reply_widgets as rw


def messages(page):
    page.set_content('<div data-message-author-role="user"></div><div data-message-author-role="assistant">done</div>')
    # Reuse the exact same matcher as in live chat and receipt polling.
    page.evaluate("""()=>{
        window.probe=keys=>["""+rw.TURN_USERS+"""(keys)?.length||0,
            ..."""+delivery.RECEIPTS+"""(keys).map(r=>!!r.current)]
    }""")
    prompts=[c+'内容'*n+'尾' for c in ('😀','👨‍👩‍👧','汉字','\ufeff测试') for n in (254,256,512,4000)]
    cases=[]
    for s in prompts:
        for caption in (False,True):
            for identical in (True,False):
                text=s if identical else s[:-1]+'别'
                k=delivery.message_key(s)
                cases.append(['你：\n'+('转录\n\n' if caption else '')+text,
                              {'caption':k} if caption else k,identical])
    result=page.evaluate("""cases=>cases.map(([text,k])=>{
        document.querySelector('[data-message-author-role=user]').innerText=text;
        return probe([k])
    })""",cases)
    misses=sum(not all(v) for v,c in zip(result,cases) if c[2])
    false_hits=sum(any(v) for v,c in zip(result,cases) if not c[2])
    print('long captions',len(cases),'misses',misses,'wrong matches',false_hits)
    assert not misses and not false_hits


def repeated(page):
    # A slow submit leaves the old, identical prompt in the DOM for a while.
    def pair(mid,reply):
        return (f'<div data-message-role="user" data-message-id="{mid}">'
                '<div data-message-author-role="user">继续</div></div>'
                f'<div data-message-author-role="assistant">{reply}</div>')
    old=pair('first','更早')+pair('second','上一轮')
    page.set_content(old)
    last=page.evaluate(rs.LAST_USER)
    for key in ('继续',dict(caption='继续')):
        assert page.evaluate(rs.REPLY_SNAPSHOT,[key])['texts']==['上一轮']
        guarded=rs.after_previous(key,('guard',last))
        assert guarded['previousId']=='second'
        assert page.evaluate(rs.REPLY_SNAPSHOT,[guarded]) is None
        assert not page.evaluate(delivery.RECEIPTS,[guarded])[0]['current']
        page.set_content(old+pair('third','本轮'))
        assert page.evaluate(rs.REPLY_SNAPSHOT,[guarded])['texts']==['本轮']
        assert page.evaluate(delivery.RECEIPTS,[guarded])[0]['reply']=='本轮'
        page.set_content(old)
    assert rs.after_previous('继续',None)=='继续'


def timeline(page):
    n=360
    body='资料'*18000+'末行'
    buttons=''.join(f'<div><button class="items-start">步骤{i}</button></div>' for i in range(n))
    page.set_content(f"""<div role="dialog"><h2>进行中<br>长任务</h2>
      <div style="display:flex"><div style="width:200px">{buttons}
      <div class="items-start"><span class="text-footnote">正在生成...</span></div></div>
      <article style="width:400px"><h3>步骤{n-1}</h3><p>{body}</p></article></div></div>""")
    info=page.evaluate(rw.STATUS+"('长任务',100,true,'长任务',{},true)")
    print('native steps',len(info.get('steps',[])),'last detail',len(info.get('detail',{}).get('body','')))
    assert info['steps']==[f'步骤{i}' for i in range(n)]
    assert info['generating']=={str(n-1):'正在生成...'}
    assert info['detail']['body']==body and info['detail']['index']==n-1


def cumulative():
    labels=[f'步骤{i}' for i in range(400)]
    def detail(i):
        return dict(index=i,label=labels[i],body=('记录'+str(i))*400+'末尾')
    engine=SimpleNamespace(page=SimpleNamespace(js=lambda *a,**kw:dict(steps=labels.copy(),detail=detail(index))))
    monitor=rw.Monitor(engine,'test')
    for index in range(len(labels)):
        monitor.next=0
        monitor.incremental=True
        delta=monitor.sample()
        assert delta['details']==[detail(index)]
    stored=monitor.last['details']
    print('complete step bodies',sum(d['body']==detail(d['index'])['body'] for d in stored),'/',len(labels))
    assert stored==list(map(detail,range(len(labels))))
    # A newly inserted main step must send the aligned full snapshot.
    labels.insert(0,'插入')
    index=0
    monitor.next=0
    assert len(monitor.sample()['details'])==401


def cards(page):
    page.set_content('<div class="hatch-chat-groupable-bubble chat-user-bubble">提问</div>'+
        ''.join(f'<div data-testid="hatch-chat-attachment-presentation-file"><span data-testid="hatch-chat-file-card-{f"{i}.md".encode().hex()}"></span></div>' for i in range(36)))
    items=page.evaluate(rw.INSPECT)
    print('native file cards',len(items))
    assert [i['name'] for i in items]==[f'{i}.md' for i in range(36)]


def concurrent():
    channel=rs.Channel(threading.Event())
    items=[rs.FollowUp(id=str(i),text='一样的文字') for i in range(40)]
    with ThreadPoolExecutor(24) as pool:
        list(pool.map(channel.accept,items*100))
    assert len(channel.queue)==40 and {m.id for m in channel.queue}==channel.ids
    print('4000 follow-up attempts, 40 distinct IDs retained once each')


def reader_fixture():
    engine=SimpleNamespace(current_acc_id='demo',cfg=SimpleNamespace(),page=SimpleNamespace())
    monitor=rw.Monitor(engine,'test')
    turn=SimpleNamespace(engine=engine,key='request',channel=rs.Channel(threading.Event()),
                         posted=[],monitor=monitor)
    return rs.Inbox(turn,dict(thread='verified',proof='a'*64),[])


def fanout():
    inbox=reader_fixture()
    def poll(i,close=False,revision=0):
        return inbox.read(rs.InboxRequest(token=inbox.token,client=f'tab-{i}',
                                          revision=revision,close=close))
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(poll,range(32)))
        list(pool.map(lambda i:poll(i,True),range(31)))
        list(pool.map(lambda i:inbox.publish({'bubbles':[str(i)]}),range(800)))
    inbox.publish(dict(bubbles=['最终回复']))
    response=poll(31)
    print('multi-tab after 31 closes',response['closed'],response['revision'])
    assert not response['closed'] and response['revision']==801
    assert response['changes']=={'bubbles':['最终回复']}
    assert poll(31,revision=801)['changes']=={}
    assert poll(31,True)['closed']


def interruption():
    inbox=reader_fixture()
    inbox.verified_at-=90
    engine=inbox.turn.engine
    api=SimpleNamespace(engine=engine,store=SimpleNamespace(get_account=lambda _:dict(enabled=True)))
    reads=iter([False,False,False,True])
    engine.page.js=lambda *a,**kw:next(reads)
    snap=dict(thread='verified',proof='a'*64,texts=['迟到回复'],layout=dict(styles=[[]],order=[['text',0]]))
    with patch.object(inbox.closed,'wait',side_effect=[False]*4+[True]), \
            patch.object(rs,'reply_snapshot',return_value=snap),patch.object(rs,'chat_cards',return_value=[]):
        inbox.listen(api)
    assert inbox.update['bubbles']==snap['texts']
    monitor=inbox.turn.monitor
    monitor.last=dict(title='已结束任务',task_state='已完成')
    monitor.pending=True
    def mounted(_):
        monitor.pending=False
        monitor.last.update(details=[dict(index=1,label='末步',body='最后一条')])
        return monitor.last
    with patch.object(rs,'reply_snapshot',return_value=snap),patch.object(rs,'chat_cards',return_value=[]), \
            patch.object(monitor,'finish_sample',side_effect=mounted) as read:
        inbox.sample()
        inbox.next_task=0
        inbox.sample()
        assert read.call_count==1
    assert inbox.update['task']['details'][0]['body']=='最后一条'


def late_text():
    inbox=reader_fixture()
    with tempfile.TemporaryDirectory() as tmp:
        media=Path(tmp)/'media'
        media.mkdir()
        inbox.turn.engine.cfg.media_dir=media
        inbox.delivery=rs.LateReceipt(account='demo',delivery_id='11111111-1111-1111-1111-111111111111')
        snap=dict(thread='verified',proof='a'*64,texts=['完整修订'],layout=dict(styles=[[]],order=[['text',0]]))
        with patch.object(rs,'reply_snapshot',return_value=snap),patch.object(rs,'chat_cards',return_value=[]):
            inbox.sample()
            saved=rs.read_delivery(media,inbox.delivery)
            print('late text receipt',bool(saved))
            assert saved['bubbles']==snap['texts'] and saved['proof']==snap['proof']
            snap.update(texts=['错误会话'],proof='b'*64)
            inbox.sample()
            assert rs.read_delivery(media,inbox.delivery)==saved
            assert not rs.read_delivery(media,inbox.delivery.model_copy(update={'account':'other'}))
        # A valid verbose task must not invalidate an otherwise verified delivery.
        inbox.turn.monitor.last=dict(title='长任务',task_state='已完成',details=[
            dict(index=i,label=str(i),body='任务详情'*2400) for i in range(240)])
        inbox.checkpoint()
        assert len(rs.read_delivery(media,inbox.delivery)['task']['details'])==240


def run():
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page()
        page.route('**/*',lambda route:route.abort())
        probes=(messages,repeated,timeline,cards)
        for fn in (*probes,cumulative,concurrent,fanout,interruption,late_text):
            try:
                start=time.monotonic()
                fn(page) if fn in probes else fn()
                print('PASS',fn.__name__,round(time.monotonic()-start,3))
            except Exception as exc:
                import traceback
                traceback.print_exc()
                errors.append(fn.__name__)
        browser.close()
    assert not errors, errors


if __name__=='__main__':
    run()
