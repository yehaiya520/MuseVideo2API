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
    assert rs.Activity(SimpleNamespace(current_acc_id='11110abc09fe')).info['account']=='11110abc09fe'
    left,right=rs.Channel(threading.Event()),rs.Channel(threading.Event())
    assert left.key!=right.key
    for mid in ('a','a','b'):
        left.accept(rs.FollowUp(id=mid,text='追加'+mid))
    assert len(left.queue)==2 and not right.queue
    assert not left.seal_if_empty()
    engine=Mock()
    engine._user_count.return_value=1
    engine._ATTACHED_COUNT_JS='0'
    engine.page.js.side_effect=['busy',True,[2,'追加a'],False]
    turn=SimpleNamespace(engine=engine,monitor=rw.Monitor(engine,'生成橙色热气球'))
    assert left.deliver(turn)==dict(id='a',state='posted')
    assert turn.monitor.prompt=='生成橙色热气球' and turn.monitor.supplements==['追加a']
    assert left.deliver(turn)['state']=='rejected'
    engine._send.assert_called_once_with('追加a')
    assert left.seal_if_empty() and left.closed
    try:left.accept(rs.FollowUp(id='c',text='拒绝'))
    except rs.HTTPException as exc:assert exc.status_code==409
    else:raise AssertionError('closed channel accepted a followup')

test_channels()

def test_file_followups():
    channel=rs.Channel(threading.Event())
    sample='data:application/octet-stream;base64,AAEC'
    for name in ('../other','a\\b','C:other','CON.txt','..','a:b'):
        try:channel.accept(rs.FollowUp(id='upload',text='',files=[dict(name=name,data=sample)]))
        except rs.HTTPException as exc:assert exc.status_code==422
        else:raise AssertionError('invalid upload path accepted')
    for data in ('http://localhost/file','data:image/png;base64,!!!!','file:///a'):
        try:channel.accept(rs.FollowUp(id='upload',text='test',files=[dict(name='file',data=data)]))
        except rs.HTTPException as exc:assert exc.status_code==422
        else:raise AssertionError('non file payload accepted')
    msg=rs.FollowUp(id='upload',text='',files=[dict(name='样本.wav',data=sample)]*2)
    channel.accept(msg)
    channel.accept(msg)
    assert len(channel.queue)==1 and not channel.queue[0].files
    paths=[Path(p) for p,_ in channel.uploads['upload'][1]]
    assert paths[0]!=paths[1] and all(p.name=='样本.wav' and p.read_bytes()==bytes(range(3)) for p in paths)
    engine=Mock()
    engine._ATTACHED_COUNT_JS='count'
    engine._read_composer_alert.return_value='Muse upload error'
    engine.page.js.side_effect=lambda expr: 0 if expr=='count' else True
    try:rs.send_files(engine,'不要只发文字',[(str(paths[0]),'hash')],lambda:False)
    except rs.AttachmentError as exc:assert str(exc)=='Muse upload error'
    else:raise AssertionError('text submitted after file refusal')
    assert not engine._click_send.called and engine._clear_attachments.called
    channel.cleanup()
    assert not any(p.exists() for p in paths)

test_file_followups()

def test_file_turn():
    e=Mock()
    e.page.js.return_value=4
    t=rs.Turn(e)
    t.channel=rs.Channel(threading.Event())
    p=rs.NativePrompt('',[rs.Upload(name='物料.csv',data='data:text/csv;base64,YQ==')])
    assert p.strip() is p and p and str(p)==''
    with patch.object(rs,'send_files') as send:
        t._send(p)
        assert send.call_count==1 and not e._send.called and t.key=={'attachment':4}
        assert send.call_args.args[1]==''
        f=Path(send.call_args.args[2][0][0])
        assert f.name=='物料.csv' and f.read_bytes()==b'a'
    t.channel.cleanup()
    assert not f.exists()

test_file_turn()

def test_media_channels():
    channels,active={},{}
    engine=Mock()
    timing=SimpleNamespace(task_id='media-1',route=[{'account':'A'}],store=Mock(),confirmed={})
    first=rs.MediaTurn(engine,timing,'paper boat',None,channels,active)
    first.monitor=Mock(open=False)
    first.monitor.finish_sample.return_value=None
    first.monitor.sample.side_effect=[dict(steps=['准备','处理'],status='处理中'),None,None]
    question=dict(text='背景色？',options=['保持浅蓝色','改为白色'])
    first.show_question(question)
    qid=first.snapshot['question']['id']
    first.show_question(question)
    assert first.snapshot['question']['id']==qid
    first.channel.accept(rs.FollowUp(id='boat1',text='保持浅蓝色',question=qid))
    for key,label in [(qid,'改为白色'),('old','保持浅蓝色')]:
        try:first.channel.accept(rs.FollowUp(id='extra',text=label,question=key))
        except rs.HTTPException as exc:assert exc.status_code==409
        else:raise AssertionError('choice was accepted twice')
    engine._user_count.return_value=1
    engine._ATTACHED_COUNT_JS='0'
    engine.page.js.side_effect=[True,[2,'保持浅蓝色'],[dict(current=True,receipt=dict(state='sending',text='仍在发送中'))],[dict(current=True,reply='已收到')]]
    first.tick(allow_delivery=False)
    assert len(first.channel.queue)==1 and not engine._send.called
    first.tick()
    assert not timing.confirmed and first.snapshot['acks'][0]['receipt']['state']=='sending'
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
    assert second.snapshot['unsent']==['boat2']
    assert 'reply' not in second.snapshot
    assert second.snapshot['carried']==['boat1'] and '保持浅蓝色' not in str(second.snapshot)
    second.channel.stop.set()
    second.close()
    assert not channels and not active
    # The drawing worker may change owners twice between two /live polls.
    timing.route.append({'account':'C'})
    third=rs.MediaTurn(engine,timing,'paper boat',None,channels,active)
    assert third.snapshot.get('unsent')==['boat2'],third.snapshot
    third.channel.accept(rs.FollowUp(id='boat2',text='保留原色'))
    third.channel.queue.popleft()  # now possibly posted, no longer safe to replay
    third.channel.accept(rs.FollowUp(id='boat3',text='横版'))
    third.close()
    timing.route.append({'account':'D'})
    fourth=rs.MediaTurn(engine,timing,'paper boat',None,channels,active)
    assert fourth.snapshot.get('unsent')==['boat3']
    fourth.close()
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

def test_chat_originals(page,adapter,tmp):
    import base64
    from delivery import ImageDelivery
    page.set_content("""<main>
      <div data-message-author-role="user">第一轮</div>
      <div data-testid="hatch-chat-attachment-presentation-image"><button><img></button></div>
      <div data-message-author-role="user">第二轮</div>
      <div data-testid="hatch-chat-attachment-presentation-image">
        <button><img alt="甲"></button><button disabled><img alt="乙"></button>
      </div></main>""")
    expected=page.evaluate("""async()=>{
      const paint=(width,height)=>{
        const c=document.createElement('canvas');c.width=width;c.height=height;
        c.getContext('2d').fillRect(0,0,12,9);return c.toDataURL()
      };
      window.clicks=[];
      const raw=[];
      for(const [i,card] of Array.from(document.images).entries()){
        card.src=paint(496+i,280);await card.decode();
        raw.push(paint(2559+i,1440));
        card.parentElement.onclick=()=>{
          clicks.push(i);
          const d=document.createElement('div');d.role='dialog';
          d.innerHTML='<button data-pel-click="media_close">关闭</button><img><div data-pel-click="media_edit_action"><img></div>';
          d.firstChild.onclick=()=>d.remove();
          d.querySelector('img').src=paint(3200,1800);
          const active=d.lastChild.firstChild;
          active.src=card.src;active.alt=card.alt;
          document.body.append(d);
          setTimeout(()=>{active.src=raw[i]},130)
        }
      }
      return raw
    }""")
    def data(i):return base64.b64decode(expected[i].split(',')[1])
    def read(asset):return (Path(tmp)/'task-previews'/asset['url'].split('/')[-1]).read_bytes()
    media=rw.TaskMedia()
    adapter.current_acc_id='test-owner'
    prior=set(Path(tmp).glob('*.png'))
    assert not media.from_reply(adapter,['第一轮'],library_thread='verified')
    assert set(Path(tmp).glob('*.png'))==prior
    first=media.from_reply(adapter,['第二轮'],library_thread='verified')
    assert [p.read_bytes() for p in set(Path(tmp).glob('*.png'))-prior]==[data(1)]
    assert media.reply_pending and len(first)==1 and read(first[0])==data(1)
    assert page.evaluate('clicks')==[1] and not page.locator('[role=dialog]').count()
    page.locator('main button').last.evaluate('b=>b.disabled=false')
    media.retry_after.clear()
    both=media.from_reply(adapter,['第二轮'],library_thread='verified')
    assert {p.read_bytes() for p in set(Path(tmp).glob('*.png'))-prior}=={data(1),data(2)}
    assert not media.reply_pending and [read(f) for f in both]==[data(1),data(2)]
    assert media.from_reply(adapter,['第二轮'])==both and page.evaluate('clicks')==[1,2]
    src=page.locator('main img').last.evaluate('im=>im.src')
    adapter._wait_attachment=lambda:dict(tid='hatch-chat-attachment-presentation-image',src=src)
    job=ImageDelivery(adapter,RuntimeError)
    item=job._wait_attachment()
    assert (item['w'],item['h'])==(2561,1440) and job._full_image_src(item) is None
    assert job.extract_bytes(src,'image')==(data(2),'image/png','')
    page.evaluate("""()=>{document.body.insertAdjacentHTML('beforeend','<div role="dialog"><button data-pel-click="media_close">其他会话</button></div>')}""")
    try:job._wait_attachment()
    except RuntimeError as e:assert '原图' in str(e)
    else:raise AssertionError('must not fall back to a thumbnail')
    assert page.evaluate('clicks')==[1,2,2] and page.locator('[role=dialog]').count()==1
    # In a task detail the viewer opens over the existing task dialog
    # and has no editing toolbar. Its foreground is still the same original.
    page.evaluate("""()=>{
      const d=document.querySelector('[role=dialog]'),b=document.querySelector('main button');
      d.replaceChildren(b);
      const open=b.onclick;
      b.onclick=()=>{
        open();
        const layer=document.body.lastChild.lastChild;
        delete layer.dataset.pelClick;layer.className='relative z-10'
      }
    }""")
    src=page.locator('[role=dialog] img').evaluate('im=>im.src')
    step=media.read(adapter,[dict(kind='image',original=True,src=src)])
    assert read(step[0])==data(0) and page.locator('[role=dialog]').count()==1
    print('PASS native image originals, delayed multi-image viewer, existing dialog, no thumbnail fallback')


def test_slow_task_dialog():
    # A resumed task can be absent, then show a shell before the real steps.
    engine=Mock()
    task=dict(title='核对配色',task_state='已完成',steps=['已开始','已完成'],generating={})
    engine.page.js.side_effect=[dict(open=True,title=task['title']),dict(_closed=True),
                                dict(status=''),task.copy(),task.copy()]
    monitor=rw.Monitor(engine,task['title'])
    monitor.last.update(title=task['title'],task_state='进行中',steps=['已开始'],generating={0:'正在生成...'})
    with patch.object(rw.time,'sleep'):
        delta=monitor.finish_sample()
    assert delta['task_state']=='已完成' and delta['steps']==task['steps']
    assert delta['generating']=={} and not monitor.last['generating']
    assert engine.page.js.call_count==5
    assert sum('"resume"' in call.args[0].split('(...')[-1] and ', false,' in call.args[0].split('(...')[-1]
               for call in engine.page.js.call_args_list)==1

test_slow_task_dialog()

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
        page.set_content('''<div data-testid="hatch-status-panel-sliding-surface" hidden>
          <div class="group/status-avatar">Muse<br>旧任务</div></div>
          <div class="group/status-avatar">Muse<br>创建故事文件夹</div>''')
        assert page.evaluate(rw.STATUS+"('素材',100,false,'',{},false)")['status']=='创建故事文件夹'
        page.set_content("""<main>
         <div data-testid="hatch-chat-attachment-presentation-video"><img src="old.png"></div>
         <div data-message-author-role="user">钓鱼猫</div>
         <div data-message-author-role="assistant">生成中</div>
         <div data-message-author-role="user">写诗</div>
         <div data-message-author-role="assistant">月色入怀</div>
         <div class="group/status-avatar"><video src="logo.mp4"></video></div>
         <aside><div data-hatch-video-wrapper><img src="wrong.png"></div></aside>
         <div data-testid="hatch-chat-attachment-presentation-video"><img src="cat.png"></div>
        </main>""")
        probe=lambda keys:page.evaluate(rs.CHAT_VIDEO+'('+json.dumps(keys)+')')
        assert probe(['钓鱼猫','写诗'])['poster'].endswith('cat.png')
        assert not probe(['其他','写诗']) and not probe(['钓鱼猫'])
        page.evaluate("document.querySelector('main').lastElementChild.remove()")
        assert not probe(['钓鱼猫','写诗'])
        page.locator('main').evaluate("""el=>el.insertAdjacentHTML('beforeend',`
            <div class="group/msg"><div data-hatch-video-wrapper><img src="input.png"></div></div>
            <div class="group/msg"><div data-message-author-role="user">更换衣服</div>
              <div data-hatch-video-wrapper><video src="input.mp4"></video></div></div>
            <div class="group/msg"><div data-message-author-role="assistant">
              <video><source src="answer.mp4" type="video/mp4"></video></div></div>` )""")
        grouped=probe(['钓鱼猫','写诗','更换衣服'])
        assert grouped and grouped['src'].endswith('answer.mp4'),grouped
        assert not probe(['钓鱼猫','写诗'])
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
        # Non-interactive, independently disappearing native group footers.
        page.set_content("""<div role="dialog"><h2>进行中<br>核实素材参数</h2>
          <div style="display:flex"><div style="width:200px">
            <div><div><button style="width:190px" class="items-start">已委托重绘</button></div>
              <div id="progress" class="flex items-start"><svg height="20"></svg>
              <div><span class="text-footnote">正在生成...</span></div></div></div>
            <div>子智能体 01</div><section>
              <div><button class="items-start">检查素材</button></div>
              <div class="items-start" hidden><span class="text-footnote">Generating…</span></div>
            </section>
          </div><article style="width:400px"><h3>检查素材</h3>
            <div class="items-start"><span class="text-footnote">正在生成...</span></div>
          </article></div></div>""")
        assert not sample('另一任务').get('generating')
        mon=rw.Monitor(SimpleNamespace(page=SimpleNamespace(js=lambda script,**kw:page.evaluate(script))),'核实素材参数')
        mon.open=True
        mon.last={'title':'核实素材参数'}
        change=mon.sample(final=True)
        assert change['steps']==['已委托重绘','子智能体 01','检查素材'],change
        assert change['generating']=={'0':'正在生成...'} and change['details'][0]['index']==2,change
        page.eval_on_selector('#progress',"el=>el.remove()")
        assert mon.sample(final=True)=={'generating':{}}
        assert not mon.sample(final=True)
        page.eval_on_selector('section [hidden]',"el=>el.hidden=false")
        assert mon.sample(final=True)=={'generating':{'2':'Generating…'}}
        page.eval_on_selector('h2',"el=>el.firstChild.data='已完成'")
        assert mon.sample(final=True)['generating']=={}
        page.set_content("""<div role="dialog"><h2>已完成<br>核实素材参数</h2>
          <div style="display:flex"><div style="width:200px">
            <button class="items-start" aria-pressed="true" style="width:190px">已完成</button>
            <div>子智能体 01</div><section><button class="items-start">检查素材</button></section>
          </div><article style="width:400px"><h3>摘要</h3><p>核实 <code>clip.mp4</code></p>
          <ul><li>文件类型：视频</li><li><strong>正常</strong></li></ul>
          <pre><code class="language-bash">ffmpeg -i clip.mp4\n  echo ok</code></pre>
          <img alt="帧" width="120"><button class="items-start">禁止采集</button>
          <a href="https://example.invalid/hidden">报告</a><span hidden>不可见</span></article></div></div>""")
        page.evaluate("""()=>{
          const c=document.createElement('canvas');c.width=120;c.height=90;
          document.querySelector('img').src=c.toDataURL();
        }""")
        assert not sample('检查素材').get('steps')
        with tempfile.TemporaryDirectory() as tmp:
            adapter=SimpleNamespace(page=SimpleNamespace(js=lambda script,**kw:page.evaluate(script)),
                                    cfg=SimpleNamespace(media_dir=tmp))
            mon=rw.Monitor(adapter,'核实素材参数')
            mon.open=True
            mon.last={'title':'核实素材参数'}
            change=mon.sample(final=True)
            assert change['steps']==['已完成','子智能体 01','检查素材'],change
            detail=change['details'][0]
            assert detail['heading']=='摘要' and detail['index']==0 and detail['label']=='已完成'
            assert all(t in detail['body'] for t in ('`clip.mp4`','- 文件类型：视频','**正常**',
                       '```bash\nffmpeg -i clip.mp4\n  echo ok\n```')),detail
            rendered=json.dumps(change,ensure_ascii=False)
            assert not any(t in rendered for t in ['不可见','禁止采集','example.invalid','data:image','_media','<code'])
            asset=detail['assets'][0]
            name=asset['url'].split('/')[-1]
            assert rw.TASK_NAME.fullmatch(name) and not rw.TASK_NAME.fullmatch('../'+name)
            assert (Path(tmp)/'task-previews'/name).stat().st_size==asset['bytes']
            serve=next(route.endpoint for route in api.app.routes if getattr(route,'path','')=='/studio-task-media/{name}')
            with patch.object(api,'CFG',adapter.cfg):
                response=serve(name)
                assert response.media_type=='image/png' and response.headers['x-content-type-options']=='nosniff'
                for unsafe in ('../'+name, 'x'*40+'.svg', '0'*40+'.png'):
                    try:serve(unsafe)
                    except rs.HTTPException as exc:assert exc.status_code==404
                    else:raise AssertionError(unsafe)
            mon.sample(final=True)
            assert len(list((Path(tmp)/'task-previews').iterdir()))==1
            mon.last['steps']=['子智能体 01','检查素材','检查素材','子智能体 02','检查素材']
            mon.details={i:dict(index=i,label='检查素材',body=str(i)) for i in (1,2,4)}
            mon.align(['已完成',*mon.last['steps']])
            assert {i:d['body'] for i,d in mon.details.items()}=={2:'1',3:'2',5:'4'}
            assert mon.finish_sample(SimpleNamespace(is_set=lambda:True)) is None
            page.set_content('''<main>
                <div data-testid="hatch-chat-attachment-presentation-image"><img alt="旧图"></div>
                <div data-message-author-role="user">山湖视频</div>
                <div class="group/msg"><div data-testid="hatch-chat-attachment-presentation-image"><img alt="上传"></div>
                    <div data-message-author-role="user">再检查一次</div></div>
                <aside><div data-testid="hatch-chat-attachment-presentation-image"><img alt="侧栏"></div></aside>
                <div data-testid="hatch-chat-attachment-presentation-image"><img alt="关键帧"><span><img alt="后续帧"></span></div>
                <div role="dialog"><div data-testid="hatch-chat-attachment-presentation-image"><img alt="其他任务"></div></div></main>''')
            page.evaluate("""async()=>{
              const c=document.createElement('canvas');c.width=120;c.height=90;
              for(const img of document.images){
                if(img.alt==='后续帧')c.getContext('2d').fillRect(0,0,12,9);
                img.src=c.toDataURL();await img.decode()
              }
            }""")
            assert not mon.media.from_reply(adapter,['错误内容','再检查一次'])
            matched=mon.media.from_reply(adapter,['山湖视频','再检查一次'])
            assert [a['name'] for a in matched]==['关键帧','后续帧']
            assert matched[0]['url']==asset['url'] and matched[0]['url']!=matched[1]['url']
            assert rw.TaskMedia().from_reply(adapter,['山湖视频','再检查一次'])[0]['bytes']==asset['bytes']
            test_chat_originals(page,adapter,tmp)
        page.set_content("""<div class="group/msg"><div class="hatch-chat-groupable-bubble chat-user-bubble">生成视频</div></div>
         <div class="group/msg"><div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">label.pdf</div>
         <div style="white-space:pre" class="hatch-chat-groupable-bubble chat-user-bubble">你：\n\nThank you.\n\n\n\n查收附件</div></div>
         <div class="group/msg"><div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">收到三份</div></div>
         <div class="group/msg"><button class="hatch-chat-groupable-bubble"><img src="shirt.png"></button></div>
         <div class="group/msg"><div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">黄星</div></div>""")
        from delivery import RECEIPTS
        keys=['生成视频',{'caption':'查收附件'},{'attachment':0}]
        result=page.evaluate(RECEIPTS,keys)
        assert [p.get('reply') for p in result]==['','收到三份','黄星'],result
        for sep in ('\n\n','\n\n\n\n'):
            page.locator('.chat-user-bubble').last.evaluate('(e,s)=>e.textContent=s','你：\n\nThank you.'+sep+'查收附件')
            assert page.evaluate(RECEIPTS,keys)[1].get('reply')=='收到三份'
            assert not page.evaluate(RECEIPTS,[{'caption':'附件'}])[0]['current']
        assert page.evaluate(rs.LAST_USER)=={'file':True}
        # A file-only send can gain a user bubble as Muse processes audio.
        page.set_content("""<main>
         <div class="group/msg"><div class="hatch-chat-groupable-bubble chat-user-bubble">上轮</div></div>
         <div class="group/msg"><div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">请补传素材</div></div>
         <div data-testid="hatch-chat-attachment-presentation-video"><img src="old.png"></div>
         <div class="group/msg ms-auto items-end" id="upload">
           <img><img><img><video src="input.mp4"></video><button data-pel-click="chat_audio_overflow_open"></button>
         </div></main>""")
        key=[{'attachment':0}]
        assert page.evaluate(rs.REPLY_SNAPSHOT,key)['texts']==[]
        page.locator('#upload').evaluate("""g=>g.insertAdjacentHTML('beforeend',
            '<div class="hatch-chat-groupable-bubble chat-user-bubble">[Voice note]</div>')""")
        snap=page.evaluate(rs.REPLY_SNAPSHOT,key)
        assert snap and not snap['texts'] and not snap['videoKeys'],snap
        assert json.loads(page.evaluate(engine._POLL_CHAT_JS))['txt']==''
        assert page.evaluate(rs.LAST_USER)['file']
        page.locator('main').evaluate("""g=>g.insertAdjacentHTML('beforeend',
            '<div data-message-author-role="assistant"><b>已收齐</b></div>'+
            '<div data-testid="hatch-chat-attachment-presentation-video"><img src="draft.png"></div>'+
            '<div data-message-author-role="assistant">完成</div>'.repeat(2)+
            '<div data-testid="hatch-chat-attachment-presentation-video"><img src="final.png"></div>')""")
        snap=page.evaluate(rs.REPLY_SNAPSHOT,key)
        assert snap['texts']==['已收齐','完成','完成']
        assert snap['layout']['order']==[['text',0],['video',0],['text',1],['text',2],['video',1]]
        assert [c['poster'] for c in snap['videoKeys']]==[c['poster'] for c in page.evaluate(rs.CHAT_VIDEO+'('+json.dumps(key)+',true)')]
        assert page.evaluate(RECEIPTS,key)[0]['reply']=='已收齐\n完成\n完成'
        assert page.evaluate(RECEIPTS,['上轮',*key])[0]['reply']=='请补传素材'
        page.locator('#upload .chat-user-bubble').evaluate("(e)=>e.innerText='转录更新'")
        page.locator('#upload img,#upload video').evaluate_all("els=>els.forEach(e=>e.remove())")
        assert page.evaluate(rs.REPLY_SNAPSHOT,key)['texts']==snap['texts']
        assert page.evaluate(rs.REPLY_SNAPSHOT,[{'caption':'转录更新'}])['texts']==snap['texts']
        page.locator('main').evaluate("""g=>g.insertAdjacentHTML('beforeend',
            '<div class="group/msg ms-auto items-end"><img src="next.png"></div><div data-message-author-role="assistant">其他轮次</div>')""")
        assert not page.evaluate(rs.REPLY_SNAPSHOT,key)
        assert page.evaluate(rs.REPLY_SNAPSHOT,[{'attachment':1}])['texts']==['其他轮次']
        # File-only first message, then a second question. Cards on either
        # side belong to this request, but earlier files/options do not.
        def card(name):
            return (f'<div data-testid="hatch-chat-attachment-presentation-file">'
                    f'<span data-testid="hatch-chat-file-card-{name.encode().hex()}"></span></div>')
        page.set_content(card('old.csv')+'<div class="group/msg"><img src="local.png"></div>'+
            card('a.csv')+card('a.pdf')+'<div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg"><button>旧选择</button></div>'
            '<div class="hatch-chat-groupable-bubble chat-user-bubble">再来一份</div>'+card('简报.md')+
            '<aside>'+card('hidden.csv')+'</aside>')
        keys=[{'attachment':0},'再来一份']
        files=page.evaluate(rw.scope(rw.INSPECT,keys))
        assert [(x['name'],x['index']) for x in files]==[('a.csv',0),('a.pdf',1),('简报.md',2)],files
        assert page.evaluate(rw.scope(rw.INSPECT,['不属于本轮']))==[]
        assert page.evaluate(rw.scope(rw.INSPECT,['再来一份']))[0]['name']=='简报.md'
        assert page.evaluate(rs.LAST_USER)=={'text':'再来一份'}
        page.set_content('<div data-message-author-role="user">本轮</div>'+card('brief.md'))
        page.evaluate("""()=>{
            const card=document.querySelector('span');
            card.innerHTML='制作简报<br>MD';
            const panel=document.createElement('aside');
            panel.dataset.testid='hatch-status-panel-sliding-surface';
            panel.style.width='310px';
            const handle=document.createElement('div');
            handle.style='position:fixed;right:0;bottom:0;width:16px;height:60px';
            handle.dataset.testid='hatch-status-panel-open-drag-handle';
            document.body.append(panel);
            window.drags=[];
            handle.onpointerdown=e=>window.drags.push(e.clientX);
            handle.onpointerup=e=>{window.drags.push(e.clientX);handle.replaceWith(panel)};
            window.clicks=0;
            card.onclick=()=>{
              window.clicks++;
              panel.remove();handle.remove();
              document.body.insertAdjacentHTML('beforeend',
                '<section><div data-testid="hatch-file-editor-file-name">制作简报</div>'+
                '<button data-testid="hatch-file-editor-more-actions"></button>'+
                '<button data-testid="hatch-file-editor-download" onclick="window.saveDoc()"></button>'+
                '<button data-testid="hatch-file-editor-close"></button></section>');
              document.querySelector('[data-testid=hatch-file-editor-close]').onclick=e=>{
                e.target.parentNode.remove();document.body.append(handle)
              }
            }
        }""")
        with tempfile.TemporaryDirectory() as tmp:
            page.expose_function('saveDoc',lambda:(Path(tmp)/'制作简报 (1).md').write_bytes('原文'.encode()))
            doc_engine=SimpleNamespace(download_dir=tmp,page=SimpleNamespace(js=lambda src,**kw:page.evaluate(src)))
            item=page.evaluate(rw.scope(rw.INSPECT,['本轮']))[0]
            assert item['name']=='brief.md' and item['title']=='制作简报'
            def read_doc(data):return rw.fetch_item(doc_engine,data,1024,lambda:False,['本轮'])
            try:read_doc(dict(item,cardId='other'))
            except ValueError:pass
            else:raise AssertionError('stale card accepted')
            assert page.evaluate('window.clicks')==0
            assert read_doc(item)==dict(kind='markdown',name='brief.md',text='原文')
            assert page.evaluate('window.clicks')==1
            start,end=page.evaluate('window.drags')
            assert start-end==310
            # An already collapsed panel must stay collapsed on another download.
            page.evaluate("document.querySelector('[data-testid=hatch-status-panel-sliding-surface]').remove()")
            (Path(tmp)/'制作简报 (1).md').unlink()
            assert read_doc(item)['text']=='原文'
            assert page.evaluate('window.drags')==[start,end]
        page.set_content('<div class="hatch-chat-groupable-bubble chat-user-bubble">生成表格</div>'
            '<div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">已生成</div>'
            '<div data-testid="hatch-chat-attachment-presentation-file">'
            '<div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">first.csv<br>CSV</div></div>')
        assert page.evaluate(RECEIPTS,['生成表格'])[0]['reply']=='已生成'
        # Replies after the original stream closes are observed, never sent.
        class Page:
            def js(self,script,**kwargs):return page.evaluate(script)
        owner=SimpleNamespace(page=Page(),current_acc_id='active')
        page.set_content('<div data-message-author-role="user">测试</div>'
                         '<div data-message-author-role="assistant">第一条</div>')
        before=rs.reply_snapshot(owner.page,['测试'])
        assert before['texts']==['第一条'],before
        turn=SimpleNamespace(key='测试',posted=[],engine=owner,channel=SimpleNamespace(hashes=set()),
                             monitor=rw.Monitor(owner,'测试'))
        listener=rs.Inbox(turn,before,None)
        page.evaluate("""()=>document.body.insertAdjacentHTML('beforeend',
            '<aside><div data-message-author-role="assistant">旧任务</div></aside>'+
            '<div data-message-author-role="assistant">model_overloaded</div>'.repeat(2))""")
        listener.sample()
        listener.sample()
        item=listener.read(rs.InboxRequest(token=listener.token,revision=0))
        assert item['revision']==1 and item['changes']['bubbles']==['第一条','model_overloaded','model_overloaded'],item
        page.evaluate("""()=>document.body.insertAdjacentHTML('beforeend',
           '<div data-message-author-role="assistant"><video src="https://example.invalid/late1.mp4"></video>'+
           '<video src="https://example.invalid/late2.mp4"></video></div>')""")
        turn.monitor.last.update(title='这轮任务',task_state='已完成',steps=['已开始','已完成'])
        with patch.object(turn.monitor,'finish_sample',return_value={'task_state':'已完成'}) as refresh, \
                patch.object(rs,'take_video',side_effect=lambda eng,c,*args:dict(url=c['src'])) as take:
            listener.sample()
            listener.sample()
            assert take.call_count==2 and refresh.call_count==1
        received=listener.read(rs.InboxRequest(token=listener.token,revision=1))
        assert received['changes']['task']['task_state']=='已完成'
        assert received['revision']==2 and [v['url'].split('/')[-1] for v in received['changes']['videos']]==['late1.mp4','late2.mp4']
        page.evaluate("""()=>document.body.insertAdjacentHTML('beforeend',
            '<div data-message-author-role="user">别的消息</div><div data-message-author-role="assistant">不能串台</div>')""")
        listener.sample()
        assert not listener.read(rs.InboxRequest(token=listener.token,revision=2))['changes']
        assert 'bubbles' not in received['changes']  # only changed fields since revision 1
        # A task can finish independently of the answer. An in-progress panel
        # should be revisited, without rewriting the chat or redownloading video.
        page.set_content('<div data-message-author-role="user">测试</div>'
                         '<div data-message-author-role="assistant">第一条</div>')
        turn.monitor.last.update(task_state='进行中')
        follow=rs.Inbox(turn,before,None)
        def finish(_):
            turn.monitor.last.update(task_state='已完成')
            return {'task_state':'已完成'}
        with patch.object(turn.monitor,'finish_sample',side_effect=finish) as probe_task:
            follow.sample()
            follow.sample()
            assert probe_task.call_count==1 and list(follow.update)==['task']
            assert follow.update['task']['task_state']=='已完成'
        # Choices mounted after the text are not part of the reply body.
        page.evaluate("""()=>document.querySelector('[data-message-author-role=assistant]').insertAdjacentHTML('beforeend',
            '<button>茶</button><div role="radio">咖啡</div>')""")
        follow.sample()
        assert follow.update['widgets']==[dict(kind='choices',options=['茶','咖啡'])],follow.update
        assert rs.reply_snapshot(owner.page,['测试'])['texts']==['第一条']
        page.set_content('<div data-message-author-role="user">测试</div>'
                         '<div data-message-author-role="user">再来</div>'
                         '<span role="status">未确认送达</span>')
        turn.channel.pending={'f1':None}
        turn.channel.posted_keys={'f1':'再来'}
        turn.posted=['再来']
        late=rs.Inbox(turn,None,[])
        late.sample()
        assert late.update['acks'][0]['receipt']['text']=='未确认送达'
        page.evaluate("""()=>document.querySelector('[role=status]').outerHTML='<div data-message-author-role="assistant">已收到补充</div>'""")
        late.sample()
        assert late.update['acks']==[dict(id='f1',state='sent')] and not late.pending
        assert late.update['bubbles']==['已收到补充']
        # A short reply followed by a longer reply with the same opening
        # is two real bubbles. The assistant's mood belongs to the user row.
        def mood_badge(value):
            return f'<span role="img" aria-label="助手心情：{value}"><span>{value}</span></span>'
        def sent_group(text,badge):
            return ('<div class="group/msg"><div class="hatch-chat-groupable-bubble bg-chat-user-bubble">'
                    +text+'</div>'+badge+'</div>')
        def assistant(text):
            return '<div class="hatch-chat-groupable-bubble hatch-agent-bubble-bg">'+text+'</div>'
        page.set_content(sent_group('前一条',mood_badge('❌'))+sent_group('谢谢',mood_badge('🎉'))+
                         assistant('很高兴。')+assistant('<p>很高兴。</p><p>下次见。</p>'))
        snap=rs.reply_snapshot(owner.page,['谢谢'])
        assert snap['texts']==['很高兴。','很高兴。\n\n下次见。'],snap
        assert snap.get('moods')==['🎉'],snap
        assert not rs.reply_snapshot(owner.page,['前一条'])
        assert rs.reply_snapshot(owner.page,['谢谢'],moods_only=True)=={'moods':['🎉']}
        page.set_content(sent_group('谢谢','')+sent_group('谢谢','<div hidden>'+mood_badge('🤔')+'</div>')+
                         assistant('🎉'))
        mood_turn=SimpleNamespace(key='谢谢',posted=['谢谢'],engine=owner,monitor=rw.Monitor(owner,'谢谢'),
                                  channel=SimpleNamespace(hashes=set(),posted_keys={'f1':'谢谢'},pending={}))
        first=rs.reply_snapshot(owner.page,['谢谢','谢谢'])
        assert first.get('moods')==[] and first['texts']==['🎉']
        listener=rs.Inbox(mood_turn,first,None)
        page.evaluate("""badge=>document.querySelectorAll('[class~="group/msg"]')[1].insertAdjacentHTML('beforeend',badge)""",
                      mood_badge('👍🏽'))
        listener.sample()
        listener.sample()
        assert listener.revision==1 and listener.update=={'moods':[{'id':'f1','text':'👍🏽'}]},listener.update
        page.evaluate("""()=>document.querySelectorAll('[class~="group/msg"]')[1].lastChild.remove()""")
        listener.sample()
        assert listener.revision==2 and listener.update['moods']==[]
        print('Repeated native openings and assistant moods on the exact user send passed')
        # The second of two identical captions can be acknowledged first.
        # Later polls must not attribute that same reply to the first caption.
        page.set_content('<div data-message-author-role="user">测试</div>'
                         '<div data-message-author-role="user">再来</div><span role="status">未确认送达</span>'
                         '<div data-message-author-role="user">再来</div><div data-message-author-role="assistant">收到第二条</div>')
        active=rs.Channel(None)
        active.posted_keys={'one':'再来','two':'再来'}
        active.pending={k:(SimpleNamespace(id=k,text='再来'),None) for k in active.posted_keys}
        confirmed={}
        active.refresh(turn,confirmed,True)
        assert list(confirmed)==['two'] and list(active.pending)==['one']
        assert not active.refresh(turn,confirmed,True) and list(confirmed)==['two']
        page.evaluate("""()=>document.querySelector('[role=status]').outerHTML='<div data-message-author-role="assistant">收到第一条</div>'""")
        assert active.refresh(turn,confirmed,True)==[dict(id='one',state='sent')]
        # Separate videos can deliberately use the same cover.
        page.set_content('<div data-message-author-role="user">测试</div><div data-message-author-role="assistant">'+
            ''.join(f'<div data-hatch-video-wrapper><img src="same.png"><video src="take{i}.mp4"></video></div>' for i in (1,2))+'</div>')
        assert len(page.evaluate(rs.CHAT_VIDEO+'(["测试"],true)'))==2
        page.set_content("""<div role="dialog"><header>已完成</header><h1>用新图重新生成视频</h1>
          <div style="display:flex"><div style="width:200px">
            <button class="items-start" aria-pressed="true">生成单视频素材失败</button>
          </div><article style="width:400px"><h2>生成单视频素材失败</h2>
          <p>错误码 <code>integrity_check_failed</code></p><p>The video could not be made.</p>
          <p>状态码 500，media_type 为 video，ok: false</p></article></div></div>""")
        r=sample('用新图重新生成视频')
        page.locator('header').evaluate("h=>h.innerText='已屏蔽'")
        assert sample('用新图重新生成视频')['task_state']=='已屏蔽'
        assert r['task_state']=='已完成' and 'integrity_check_failed' in r['detail']['body'] and '500' in r['detail']['body'],r
        for state in ('错误','Error'):
            page.locator('header').evaluate('(h,t)=>h.innerText=t',state)
            info=sample('用新图重新生成视频')
            assert info.get('task_state')==state and info['steps']==['生成单视频素材失败'],info
        page.set_content('<div role="dialog"><header>已定时</header><h2>每周提醒</h2>'
                         '<p>每周一</p><button role="switch" aria-checked="true"></button>'
                         '<button onclick="window.ran=true">立即运行</button></div>')
        assert 'task_state' not in sample('其他任务')
        scheduled=sample('每周提醒')
        assert scheduled['task_state']=='已定时' and scheduled['schedule']['enabled'] is True
        assert '每周一' in scheduled['schedule']['body'] and not page.evaluate('window.ran')
        assert not scheduled.get('steps')
        # A virtualized user send still separates turns even without a child bubble.
        page.set_content('<main data-hatch-chat-column>'
            '<div data-message-author-role="user">已发送</div>'
            '<div data-message-author-role="assistant">第一条</div>'
            '<div data-message-item data-message-role="user" data-message-id="placeholder"></div>'
            '<div data-message-author-role="assistant">后续回复<button role="radio">选项</button></div></main>')
        assert page.evaluate(rs.REPLY_SNAPSHOT+'(["已发送"])') is None
        assert page.evaluate(rs.LAST_USER) is None
        from delivery import RECEIPTS
        receipt=page.evaluate(RECEIPTS+'(["已发送"])')[0]
        assert receipt['later'] and receipt['reply']=='第一条' and 'question' not in receipt
        page.locator('[data-message-item]').evaluate("""e=>e.innerHTML='<div data-message-author-role="user">新消息</div>'""")
        assert page.evaluate(rs.REPLY_SNAPSHOT+'(["已发送","新消息"])')['texts']==['第一条','后续回复']
        assert page.evaluate(rs.LAST_USER)=={'messageId':'placeholder','text':'新消息'}
        page.locator('[data-message-item]').evaluate("e=>e.setAttribute('aria-hidden','true')")
        assert page.evaluate(rs.LAST_USER)=={'text':'已发送'}
        browser.close()
    # Run the native stream generator against a missing receipt and a later,
    # unrelated reply. No synthetic reply and no second upstream submission.
    clock=[0.]
    def delayed_tick(_):
        clock[0]+=.25
    def status(*_):
        text='仍在发送中' if clock[0]<1 else '未确认送达'
        return [dict(current=True,later=True,receipt=dict(
            state='sending' if clock[0]<1 else 'unconfirmed',text=text))]
    sent=[]
    with patch.object(engine,'_send',sent.append), patch.object(engine,'_poll_chat',lambda:(int(bool(sent)),'你好' if sent else '',False)), \
         patch.object(rs,'read_receipts',status), patch.object(rw.Monitor,'sample',return_value=None), \
         patch('time.sleep',delayed_tick), patch('time.monotonic',lambda:clock[0]):
        chunks=list(engine._chat_stream_turn('demo',60,None))
    assert sent==['demo'] and not ''.join(chunks)
    assert chunks[-1].info['closed'] and chunks[-1].info['receipt']['text']=='未确认送达'
    assert any(c.info.get('receipt',{}).get('state')=='sending' for c in chunks)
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
    # A quiet but active render can outlive the upstream text-only stability
    # guard of 1,500 identical polls. No extra user sends or synthetic text.
    sent=[]
    clock=[0.]
    def delayed_video():
        if not sent:return (0,'',False)
        return 1,'正在生成视频',clock[0]<115
    def advance(sec):
        clock[0]+=sec
    def video_card(turn):
        return {'src':'late'} if clock[0]>=115 else None
    with patch.object(engine,'_send',sent.append),patch.object(engine,'_poll_chat',delayed_video), \
            patch.object(type(engine),'page',new=object()),patch.object(rs,'chat_card',video_card), \
            patch.object(rs,'take_video',return_value={'filename':'late.mp4'}), \
            patch.object(rs,'collect',return_value=[]),patch.object(rs,'read_receipts',return_value=[]), \
            patch.object(rw.Monitor,'sample',return_value=None),patch('time.sleep',advance), \
            patch('time.monotonic',lambda:clock[0]),patch('time.time',lambda:clock[0]):
        chunks=list(engine._chat_stream_turn('等候成片',180,threading.Event()))
    assert sent==['等候成片'] and ''.join(chunks)=='正在生成视频' and clock[0]>=115
    assert chunks[-1].info['video']['filename']=='late.mp4'
    # Native idle reminders do not close the active stream or resend the prompt.
    clock[0]=0
    class Stop:
        def wait(self,sec):
            clock[0]+=30 if clock[0]<3600 else .3
            return clock[0]>3660
    turn=Mock()
    turn.snapshot=turn.out=''
    turn.native_busy=True
    turn.delivery_stopped=False
    turn.observed=0
    turn.base=(0,'')
    def slow_poll():
        turn.latest={}
        if clock[0]>3600:
            turn.native_busy=False
            turn.snapshot=turn.out='迟到的回复'
    turn._poll_chat.side_effect=slow_poll
    with patch('time.monotonic',lambda:clock[0]):
        ticks=[turn.latest for _ in rs.native_events(turn,'只发送一次',Stop())]
    turn._send.assert_called_once_with('只发送一次')
    assert sum(bool(t.get('waiting')) for t in ticks)>=60 and turn.out=='迟到的回复' and clock[0]<3660
    print('Late chat media after >1500 unchanged polls recovered exactly once')

    # A mood alone must not close the receive channel before Muse speaks.
    clock[0]=0
    waiting=Mock()
    waiting.snapshot=waiting.out=''
    waiting.native_busy=waiting.delivery_stopped=False
    waiting.observed=0
    waiting.base=(0,'')
    waiting.posted=[]
    waiting.moods=[]
    waiting.channel.posted_keys={}
    waiting.thread_id='confirmed'
    def poll_mood():
        if waiting._poll_chat.call_count==3:raise TimeoutError('temporary DOM read timeout')
        waiting.latest={}
        if clock[0]>60:
            waiting.snapshot=waiting.out='晚到的正文'
    waiting._poll_chat.side_effect=poll_mood
    with patch('time.monotonic',lambda:clock[0]),patch.object(rs,'chat_cards',return_value=[]), \
         patch.object(rs,'reply_snapshot',return_value={'moods':['🎉'],'texts':[]}):
        updates=[e.info for e in rs.native_events(waiting,'开始',Stop()) if isinstance(e,rs.Activity)]
        assert sum(bool(item.get('waiting')) for item in updates)==1
        badges=[item['moods'] for item in updates if 'moods' in item]
    assert badges==[[dict(id='',text='🎉')]] and waiting.out=='晚到的正文'
    waiting._send.assert_called_once_with('开始')

    # The global text can change during a file upload even before a new
    # user message exists. Never publish that old text or end the stream.
    clock[0]=0
    scoped=rs.Turn(Mock(current_acc_id='file-owner'))
    scoped.key={'attachment':0}
    scoped.channel=rs.Channel(threading.Event())
    scoped._send=Mock()
    scoped.base=(1,'旧消息')
    scoped.latest={}
    def poll_old():
        scoped.observed=2
        scoped.snapshot='上一轮的请求'
        scoped.native_busy=False
    scoped._poll_chat=poll_old
    layout=dict(styles=[[],[]],order=[['text',0],['text',1]])
    def anchored(*args,**kwargs):
        if clock[0]<60:return None
        return dict(thread='current',texts=['相同','相同'],layout=layout)
    with patch('time.monotonic',lambda:clock[0]),patch.object(rs,'chat_cards',return_value=[]), \
         patch.object(rs,'reply_snapshot',side_effect=anchored):
        edits=[]
        for piece in rs.native_events(scoped,'',Stop()):
            if piece is None:assert not scoped.snapshot
            if isinstance(piece,rs.Revision):edits.append(piece.full)
        assert edits==['相同\n\n相同'] and scoped.thread_id=='current'
        scoped._send.assert_called_once_with('')

    # A shrinking global DOM count and a stale unformatted tail used
    # to hold a full, verified single bubble until the video finished.
    clock[0]=0
    active=rs.Turn(Mock(current_acc_id='owner'))
    active.key='first'
    active.base=(11,'old')
    active.count=11
    active.channel=rs.Channel(threading.Event())
    active._send=Mock()
    def lagged_poll():
        active.observed=7
        active.snapshot='prefix'
        active.native_busy=True
        active.latest={}
    active._poll_chat=lagged_poll
    def anchored_text(page,keys):
        assert keys==['first']
        rich=dict(styles=[[[0,6,'weight',600]]],order=[['text',0]],controls=[])
        if clock[0]>30:rich['controls']=[dict(target=0,options=['A','B'])]
        return dict(thread='current',texts=['prefix and full reply'],layout=rich)
    with patch('time.monotonic',lambda:clock[0]),patch.object(rs,'chat_cards',return_value=[]), \
         patch.object(rs,'reply_snapshot',side_effect=anchored_text):
        events=rs.native_events(active,'first',Stop())
        layouts=[]
        for piece in events:
            if isinstance(piece,rs.Activity) and piece.info.get('layout'):
                layouts.append(piece.info['layout'])
                if len(layouts)==2:break
        assert active.out=='prefix and full reply' and active.native_busy
        assert not layouts[0]['controls'] and layouts[1]['controls'][0]['options']==['A','B']
        active._send.assert_called_once_with('first')

    # Reproduce a 5s partial result followed by the final 10s video.
    # Deliberately keep Muse busy, with no second user input.
    def live_video_turn(streaming):
        clock[0]=0
        sent.clear()
        class Session:
            def wait(self,secs):
                clock[0]+=secs
                return clock[0]>45
            def is_set(self):return False
        test_stop=Session()
        prompt=rs.ContextPrompt('分两段交付')
        prompt.listen=True
        relay=rs.ChatRelay(prompt)
        def wait_for_final():
            if not sent:return 0,'',False
            if streaming and clock[0]<24:
                return 1,'正在回复 '+str(int(clock[0]*2)),False
            return 1,'仍在处理' if clock[0]<20 else '已发出',clock[0]<24
        def videos(turn):
            return [dict(src='',poster=name) for sec,name in [(2,'part'),(20,'final')] if sec<=clock[0]]
        def take(eng,card,*args):
            return dict(url='/v1/media/'+card['poster']+'.mp4')
        token=rs._chat_relay.set(relay)
        try:
            with patch.object(engine,'_send',sent.append),patch.object(engine,'_poll_chat',wait_for_final), \
                 patch.object(type(engine),'page',new=object()),patch.object(rs,'chat_cards',videos), \
                 patch.object(rs,'take_video',side_effect=take) as fetch,patch.object(rs,'collect',return_value=[]), \
                 patch.object(rs,'reply_snapshot',return_value={'texts':['已发出']}), \
                 patch.object(rs,'read_receipts',return_value=[]),patch.object(rw.Monitor,'sample',return_value=None), \
                 patch.object(rw.TaskMedia,'from_reply',return_value=[]),patch('time.monotonic',lambda:clock[0]):
                packets=[(clock[0],e.info) for e in engine._chat_stream_turn(prompt,180,test_stop) if hasattr(e,'info')]
                results=[(t,d['video']['url'],d.get('closed')) for t,d in packets if d.get('video')]
                assert [url for t,url,_ in results]==['/v1/media/part.mp4','/v1/media/final.mp4'],results
                assert results[0][0]<6 and results[1][0]<24 and not any(r[2] for r in results),results
                assert len(sent)==1 and relay.inbox
                relay.inbox.sample()
                assert fetch.call_count==2
        finally:
            rs._chat_relay.reset(token)
    live_video_turn(False)
    # Streaming text without a mounted Stop button must not hide a video either.
    live_video_turn(True)
    print('Live partial and final videos delivered without a follow-up, no duplicate on passive reads')
    # Reach the real Stop route during a native stream. The worker must
    # release its turn while read-only late delivery remains attached.
    def check_thread_binding():
        page=Mock()
        context=SimpleNamespace(owner='first',previous_thread='sample-1',previous_send='收尾')
        worker=SimpleNamespace(page=page,current_acc_id='other',_wait_ws_ready=Mock(return_value=True))
        rs.restore_thread(worker,context,threading.Event())
        page.send.assert_not_called()
        page.js.assert_not_called()
        worker.current_acc_id='first'
        page.js.side_effect=[False,{'text':'收尾'},{'text':'收尾'}]
        rs.restore_thread(worker,context,threading.Event())
        page.send.assert_called_once_with('Page.navigate',{'url':'https://muse.ai/thread/sample-1'},timeout=8)
        assert 'https://muse.ai/thread/sample-1' in page.js.call_args.args[0]
        wrapped='你：\n历史对话（仅作上下文）\n旧的要求\n\n当前要求（优先）：收 尾'
        def matches(text,key='收尾',proof=''):
            return rs.matches_thread(dict(text=text),'sample-1',key,proof)
        assert matches(wrapped) and matches('转录\n\n收尾') and matches('You:\n收尾')
        assert not matches(wrapped+'！') and not matches('早先说收尾')
        assert not matches(wrapped.replace('旧的要求','收尾').replace('收 尾','其他'))
        long='甲'*600
        proof=rs.thread_proof('sample-1',long+'乙')
        assert matches(long+'乙',long+'乙',proof)
        assert not matches(long+'丙',long+'乙',proof)
        assert not matches(long+' 乙',long+'乙',proof)
        assert not matches(long+'乙',long[:512])
        assert not rs.matches_thread({'text':long+'乙'},'other',long+'乙',proof)
        assert rs.matches_thread({'file':True},'sample-1','','')
        assert not matches('别的消息','')
        page.js.side_effect=None
        page.js.return_value=False
        with patch('time.monotonic',side_effect=[0,30]):
            try:rs.restore_thread(worker,context,threading.Event())
            except RuntimeError as e:assert '未发送' in str(e)
            else:raise AssertionError('unverified thread accepted')
        # Replay a cold, delayed original page, a navigation failure, a
        # changing history during hydration and a late socket connection.
        relay=rs.ChatRelay('new')
        notices=[]
        relay.progress=lambda item:notices.append(item.info)
        token=rs._chat_relay.set(relay)
        try:
            previous={'text':'收尾'}
            event=threading.Event()
            page.reset_mock()
            page.send.side_effect=[{'result':{'errorText':'net::ERR_TIMED_OUT'}},{}]
            page.js.side_effect=[False,None,'failed','loading',TimeoutError(),previous,previous,previous]
            worker._wait_ws_ready.side_effect=[False,True]
            with patch('time.monotonic',side_effect=[0,1,27,55,56,57]),patch.object(event,'wait'):
                check,last=rs.restore_thread(worker,context,event)
            assert last==previous and 'thread/sample-1' in check and page.send.call_count==2
            assert len(notices)==2 and all(i['waiting'] and not i.get('not_sent') for i in notices)
            worker._wait_ws_ready.side_effect=None
            page.send.side_effect=None
            page.js.side_effect=[False,previous,{'text':'变更'},previous,previous]
            with patch.object(event,'wait'):
                assert rs.restore_thread(worker,context,event)[1]==previous
            page.js.side_effect=None
            page.js.return_value={'text':'变更'}
            with patch('time.monotonic',side_effect=[0,2,6]),patch.object(event,'wait'):
                try:rs.restore_thread(worker,context,event)
                except rs.ThreadNotVerified as e:assert '已变化' in str(e)
                else:raise AssertionError('other message accepted')
            page.js.return_value=False
            with patch.object(event,'wait',side_effect=lambda _:event.set()):
                assert rs.restore_thread(worker,context,event) is None
            event.clear()
            with patch.object(event,'wait',side_effect=lambda _:setattr(worker,'current_acc_id','other')):
                try:rs.restore_thread(worker,context,event)
                except rs.ThreadNotVerified as e:assert '账号' in str(e)
                else:raise AssertionError('owner changed')
        finally:rs._chat_relay.reset(token)
    check_thread_binding()

    def stop_and_receive(disconnect=False):
        from uuid import uuid4
        cancel=next(r.endpoint for r in api.app.routes if getattr(r,'path','')=='/studio-chat/{key}/stop')
        clock[0]=0
        sent.clear()
        prompt=rs.ContextPrompt('原请求')
        prompt.listen=True
        prompt.delivery_id=str(uuid4())
        relay=rs.ChatRelay(prompt)
        token=rs._chat_relay.set(relay)
        class Clock(threading.Event):
            def wait(self,t):
                clock[0]+=t
                assert clock[0]<8
                return self.is_set()
        stop=Clock()
        snap=dict(thread='original',texts=['收到','核对中'],layout=dict(styles=[[],[]],order=[['text',0],['text',1]]))
        channel=None
        packets=[]
        try:
            with patch.object(engine,'_send',sent.append),patch.object(type(engine),'page',new=object()), \
                 patch.object(type(engine),'current_acc_id',new='demo'),patch('time.monotonic',lambda:clock[0]), \
                 patch.object(engine,'_poll_chat',lambda:(2,'核对中',True) if sent else (0,'',False)), \
                 patch.object(rs,'read_receipts',return_value=[]),patch.object(rw.Monitor,'sample',return_value=None), \
                 patch.object(rs,'reply_snapshot',return_value=snap),patch.object(rs,'chat_cards',return_value=[]), \
                 patch.object(rw.Monitor,'finish') as finish:
                for piece in engine._chat_stream_turn(prompt,180,stop):
                    if not isinstance(piece,rs.Activity):continue
                    data=piece.info
                    packets.append(data)
                    channel=data.get('channel',channel)
                    if data.get('bubbles'):
                        assert data['bubbles']==snap['texts'] and channel
                        if disconnect:stop.set()
                        else:assert cancel(channel)==dict(requested=True,listening=True)
                finish.assert_called_once_with(not disconnect)
                assert sent==['原请求'] and stop.is_set()==disconnect
                if disconnect:
                    assert not packets[-1].get('stopped') and relay.inbox.detached
                    relay.inbox.delivery=rs.LateReceipt(account='demo',delivery_id=prompt.delivery_id)
                else:assert packets[-1]['stopped']
                assert any(d.get('thread')=='original' for d in packets)
                assert relay.inbox and relay.inbox.thread=='original'
                assert not cancel(channel)['requested']
                name='a'*32+'.mp4'
                path=Path(engine.cfg.media_dir)
                path.mkdir(parents=True,exist_ok=True)
                (path/name).write_bytes(b'video')
                video=dict(filename=name,url='/v1/media/'+name,bytes=5)
                with patch.object(rs,'chat_cards',return_value=[dict(src='late')]), \
                     patch.object(rs,'take_video',return_value=video) as fetch:
                    snap['thread']='unrelated'
                    relay.inbox.sample()
                    fetch.assert_not_called()
                    snap['thread']='original'
                    relay.inbox.sample()
                    relay.inbox.sample()
                    fetch.assert_called_once()
                assert relay.inbox.update['videos']==[video]
                key=relay.inbox.delivery
                assert rs.read_delivery(path,key)['videos']==[video]
                assert rs.read_delivery(path,key)['bubbles']==snap['texts']
                get=next(r.endpoint for r in api.app.routes if getattr(r,'path','')=='/studio-chat/recovered')
                req=rs.RecoveryRequest(**key.model_dump(),thread='original')
                assert get(req)['videos']==[video]
                assert not get(req.model_copy(update={'thread':'different'}))
                assert not rs.read_delivery(path,key.model_copy(update={'account':'another'}))
                (path/name).write_bytes(b'')
                assert not rs.read_delivery(path,key)
        finally:
            rs._chat_relay.reset(token)
    stop_and_receive()
    stop_and_receive(disconnect=True)
    print('Stopped worker retained exact thread, live bubbles and late video, no replay or cross-account delivery')

    # One poster can still be loading when a second, playable card arrives.
    tracker=rs.TurnVideos()
    source=SimpleNamespace(engine=engine,channel=SimpleNamespace(hashes=set()),monitor=Mock(open=True))
    cards=[dict(src='',poster='one'),dict(src='second',poster='two')]
    with patch.object(rs,'take_video',side_effect=[None,dict(url='second'),dict(url='first')]) as fetch, \
         patch('time.monotonic',return_value=11):
        assert not list(tracker.collect(source,cards[:1],lambda:False))
        assert list(tracker.collect(source,cards,lambda:False))==[dict(url='second')]
        source.monitor.finish.assert_called_once_with(False)
        assert not list(tracker.collect(source,cards,lambda:False))
        cards[0]['src']='first'
        assert list(tracker.collect(source,cards,lambda:False))==[dict(url='first')]
        assert not list(tracker.collect(source,cards,lambda:False))
        assert fetch.call_count==3


    # A production status can precede a separate answer with no Stop button.
    # It is Muse's observed activity, never the user's wording, that matters.
    def late_after_answer(action):
        sent.clear()
        clock[0]=0.
        def reply():
            return (1,'银河落在窗前。',False) if sent else (0,'',False)
        with patch.object(engine,'_send',sent.append),patch.object(engine,'_poll_chat',reply), \
                patch.object(type(engine),'page',new=object()),patch.object(rs,'chat_card',video_card), \
                patch.object(rs,'take_video',return_value={'filename':'late.mp4'}), \
                patch.object(rs,'collect',return_value=[]),patch.object(rs,'read_receipts',return_value=[]), \
                patch.object(rw.Monitor,'sample',side_effect=lambda **kw:dict(status=action) if clock[0]<.1 else None), \
                patch('time.sleep',advance),patch('time.monotonic',lambda:clock[0]),patch('time.time',lambda:clock[0]):
            chunks=list(engine._chat_stream_turn('制作视频这个词怎么念',180,threading.Event()))
        assert len(sent)==1 and ''.join(chunks)=='银河落在窗前。'
        return any(getattr(c,'info',{}).get('video') for c in chunks)
    assert not late_after_answer('正在回复') and clock[0]<5
    assert late_after_answer('制作视频')
    assert late_after_answer('制作郁金香视频')
    assert not late_after_answer('正在制作视频脚本') and clock[0]<5
    # A busy upstream can report a final failure without using the word 失败.
    # Its stop button has disappeared. Don't wait until the ten-minute deadline.
    def poll_result(reply):
        owner=Mock()
        owner._poll_chat.return_value=(2,reply,False)
        turn=rs.Turn(owner)
        turn.posted=['再写一首诗']
        turn.base=(0,'')
        turn.expect_video=True
        turn.monitor=Mock()
        turn.monitor.sample.return_value=None
        turn.video_deadline=float('inf')
        with patch.object(rs,'chat_card',return_value=None):
            return turn._poll_chat()[-1]
    assert not poll_result('这次视频没生成成功，服务繁忙，暂时没有可播放成片。稍等几分钟后可以重新生成。')
    assert poll_result('上次视频没生成成功，我正在重试生成视频。')
    assert poll_result('银河流向哪里？星光落在窗前。')
    assert not poll_result('生成失败，需要重试吗？')

    # Reproduce the native notice/upgrade control captured in a real A -> B run.
    limit='你已达到每周视频生成数量上限。立即升级即可创建更多视频。'
    for msg,retry in [('好的，正在为你生成。\n\nMuse：\n\n'+limit+'\n\n没有产出 MP4。',True),
                      ('举例说明：\n'+limit,False),('额度已恢复。',False)]:
        token=rs._chat_relay.set(rs.ChatRelay('测试'))
        sent=[]
        try:
            with patch.object(engine,'_send',sent.append), \
                 patch.object(engine,'_poll_chat',lambda:(1,msg,False) if sent else (0,'',False)), \
                 patch.object(rs,'read_receipts',return_value=[]),patch.object(rs,'chat_card',return_value=None), \
                 patch.object(rw.Monitor,'sample',return_value=None),patch('time.sleep',lambda _:None), \
                 patch.object(rs,'collect',return_value=[{'kind':'choices','options':['升级']},{'kind':'notice','text':'提示'}]):
                try:list(engine._chat_stream_turn('测试',60,threading.Event()))
                except api.MuseQuotaExhaustedError:assert retry
                else:assert not retry
        finally:rs._chat_relay.reset(token)
    print('Quota with upgrade controls and quoted advice correctly separated')
