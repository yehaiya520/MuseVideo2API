"""Replay real polling transitions with the installed adapter; no account needed."""
import json, os, sys, tempfile
import threading
from unittest.mock import Mock
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import reply_stream as rs
import reply_widgets as rw

def test_channels():
    left,right=rs.Channel(threading.Event()),rs.Channel(threading.Event())
    assert left.key!=right.key
    for mid in ('a','a','b'):
        left.accept(rs.FollowUp(id=mid,text='追加'+mid))
    assert len(left.queue)==2 and not right.queue
    engine=Mock()
    engine._user_count.return_value=1
    engine.page.js.side_effect=[True,[2,'追加a'],False]
    turn=SimpleNamespace(engine=engine,monitor=rw.Monitor(engine,'生成橙色热气球'))
    assert left.deliver(turn)==dict(id='a',state='sent')
    assert turn.monitor.prompt=='生成橙色热气球' and turn.monitor.supplements==['追加a']
    assert left.deliver(turn)==dict(id='b',state='rejected')
    engine._send.assert_called_once_with('追加a')
    left.stop.set()
    try:left.accept(rs.FollowUp(id='c',text='拒绝'))
    except rs.HTTPException as exc:assert exc.status_code==409
    else:raise AssertionError('closed channel accepted a followup')

test_channels()

def test_media_channels():
    channels,active={},{}
    engine=Mock()
    timing=SimpleNamespace(task_id='media-1',route=[{'account':'A'}],store=Mock(),confirmed={})
    first=rs.MediaTurn(engine,timing,'paper boat',None,channels,active)
    first.monitor=Mock(open=False)
    first.monitor.sample.side_effect=[dict(steps=['准备','处理'],status='处理中'),None,None]
    first.channel.accept(rs.FollowUp(id='boat1',text='保持浅蓝色'))
    engine._user_count.return_value=1
    engine.page.js.side_effect=[True,[2,'保持浅蓝色']]
    first.tick(allow_delivery=False)
    assert len(first.channel.queue)==1 and not engine._send.called
    first.tick()
    first.show_reply('正在准备素材')
    first.channel.accept(rs.FollowUp(id='boat2',text='保留原色'))
    first.close()
    _,fields=timing.store.update_task.call_args
    report=fields['mv_activity']
    assert report['closed'] and 'channel' not in report
    assert report['reply']=='正在准备素材'
    assert report['acks']==[dict(id='boat1',state='sent'),dict(id='boat2',state='rejected')]
    assert timing.confirmed=={'boat1':'保持浅蓝色'}
    assert not channels and not active
    timing.route.append({'account':'B'})
    timing.carried=timing.confirmed.copy()
    second=rs.MediaTurn(engine,timing,'paper boat',None,channels,active)
    assert second.channel.key!=first.channel.key and not second.channel.queue
    assert second.snapshot['account']=='B' and not second.snapshot['acks']
    assert 'reply' not in second.snapshot
    assert second.snapshot['carried']==['boat1'] and '保持浅蓝色' not in str(second.snapshot)
    second.channel.stop.set()
    second.close()
    assert not channels and not active
    engine._send.assert_called_once_with('保持浅蓝色')

test_media_channels()

def test_linked_tasks():
    engine=Mock()
    engine.page.js.side_effect=[
        dict(open=True,title='生成纸船视频'),
        dict(steps=['已开始','检查素材'],detail=dict(index=1,label='检查素材',body='原始画面')),
        None,
        dict(open=True,title='核实当前进度'),
    ]
    monitor=rw.Monitor(engine,'生成纸船视频')
    for _ in range(2):
        monitor.next=0
        monitor.sample()
    monitor.finish(False)
    monitor.next=0
    change=monitor.sample()
    assert change['steps']==[] and change['details']==[]
    assert change['history'][0]['details'][0]['body']=='原始画面'
    assert change['title']=='核实当前进度'

test_linked_tasks()

root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'.local/muse2api-main'
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(MUSE2API_HOME=tmp,MUSE2API_HOME_DIR=tmp,MUSE2API_PROFILE_ROOT=tmp)
    sys.path.append(str(root))
    import app as api
    rs.install(api)
    engine=api.engine
    with sync_playwright() as pl:
        browser=pl.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page()
        page.set_content('<main><div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg"><p>原始回复</p><button>帮我转成竖屏720×1280</button></div></main>')
        assert json.loads(page.evaluate(engine._POLL_CHAT_JS))['txt']=='原始回复'
        page.set_content('''<main>
         <div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg"><button>旧选项</button></div>
         <div class="hatch-chat-groupable-bubble chat-user-bubble">提问</div>
         <div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">去哪里？<button>海边</button><button>山间</button></div>
         <div data-testid="hatch-chat-attachment-presentation-file"><span data-testid="hatch-chat-file-card-612e6d64"></span></div>
         <div data-testid="hatch-chat-attachment-presentation-audio"></div></main>''')
        items=page.evaluate(rw.INSPECT)
        assert items[0]['options']==['海边','山间'] and items[1]['name']=='a.md' and items[2]['kind']=='audio'
        assert json.loads(page.evaluate(engine._POLL_CHAT_JS))['txt']=='去哪里？'
        page.set_content('''<div role="dialog"><h1>核实素材参数</h1>
          <div style="display:flex"><div style="width:200px">
            <button class="items-start" onclick="document.querySelector('article').innerText='检查素材'+'\\n'+'实测尺寸为 720×960。'">检查素材</button>
            <button class="items-start">检查时长</button>
          </div><article style="width:400px"><h2>检查时长</h2>15 秒</article></div></div>''')
        sample=lambda title: page.evaluate('title=>'+rw.STATUS+"('素材',100,true,title,{},true)",title)
        assert not sample('另一任务').get('steps')
        assert sample('核实素材参数')['detail']==dict(index=1,label='检查时长',body='15 秒')
        assert sample('核实素材参数')['detail']==dict(index=0,label='检查素材',body='实测尺寸为 720×960。')
        browser.close()
    def replay(events):
        frames=iter([(0,'',False)]+[(n,s,True) for n,s in events]+[(*events[-1],False)]*14)
        result=''
        sent=[]
        with patch.object(engine,'_send',sent.append),patch.object(engine,'_poll_chat',lambda:next(frames)),patch('time.sleep',lambda _:None):
            for text in engine._chat_stream_turn('demo',60,None):
                for part in api._pace_text(text):
                    packet=api._chat_chunk('test',0,'muse',{'content':part})
                    delta=json.loads(json.dumps(packet))['choices'][0]['delta']
                    result=delta.get('mv_replace',result+delta['content'])
        assert sent==['demo']
        return result
    line='这条不是标准 720P。\n\n我查了你发的这个文件，实际是 720×960，竖屏 3:4，15 秒、24fps。标准 720P 是 1280×720，竖屏版对应 720×1280。这条只是宽度达到了 720，高度和总像素都比标准 720P 少'
    suggestion='\n\n帮我转成竖屏720×1280'
    final=line+'一些。\n\n需要的话，我可以帮你转成竖屏。'
    assert replay([(1,'我来核对。'),(2,line+suggestion),(2,line+'一些。'+suggestion),(2,final)])=='我来核对。\n\n'+final
    assert replay([(1,'你好'),(1,'你好，'),(1,'你好，世界')])=='你好，世界'
    assert replay([(1,'数值是 920'),(1,'数值是 720'),(1,'数值是 720。')])=='数值是 720。'
    assert replay([(1,'答复'),(2,'答复'),(2,'答复继续')])=='答复继续'
    assert replay([(1,'第一段。'),(2,'第二段。'),(2,'第二段。第三句。')])=='第一段。\n\n第二段。第三句。'
    assert replay([(1,'好，好，好。\n\nabc\nabc')])=='好，好，好。\n\nabc\nabc'
    print('DOM controls, replayed snapshots, revisions, multi-bubble, intentional repeats OK')
