"""Isolated browser tests. All endpoints intercepted, no account or credits."""
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
import json, sys, tempfile
from continuation_test import synth
import base64, io, wave


def widgets():
    audio=io.BytesIO()
    with wave.open(audio,'wb') as out:
        out.setparams((1,2,8000,0,'NONE','PCM'))
        out.writeframes(bytes(32000))
    return [
        dict(kind='markdown',name='春日散步.md',text='# 春日散步\n\n- **建议**\n- <img onerror=alert(1)>'),
        dict(kind='audio',name='测试.wav',mime='audio/wav',data=base64.b64encode(audio.getvalue()).decode()),
        dict(kind='choices',options=['去海边','去山间']),
        dict(kind='space',name='私有清单',path='/library/artifacts/test',body='只在这里展示这份清单。'),
    ]


def run(root, capture=None):
    with tempfile.TemporaryDirectory() as tmp:
        clip=synth(Path(tmp)/'late.mp4',sound=False).read_bytes()
    posts, errors, polls, extras = [], [], [], []
    state={'job':'completed', 'stream':'ok', 'missing':False}
    receipt=dict(closed=True,account='A',receipt=dict(state='unconfirmed',text='未确认送达'))
    def route(r):
        path = urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f = root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return r.fulfill(path=str(f))
        if path=='/studio-chat/main':return r.fulfill(status=409,json={})
        if path=='/studio-chat/capabilities':
            return r.fulfill(json={'original_files':True}) if not state.get('old_server') else r.fulfill(status=404)
        if path=='/studio-chat/turn' and state.get('originals'):
            posts.append((path,r.request.post_data_json))
            rows='fruit,count\r\n"apple, red",4\r\n"<img onerror=alert(1)>",7'
            items=[dict(kind='document',name='统计.csv',data=base64.b64encode(rows.encode()).decode()),
                   dict(kind='markdown',name='摘要.md',text='|项目|结果|\n|---|---|\n|苹果|4|')]
            return r.fulfill(json={'choices':[{'message':{'mv_widgets':items}}]})
        if path.startswith('/studio-media/') and state['job']=='rotated':
            return r.fulfill(json=dict(channel='next-media',account='B',status='继续绘制',
                steps=['继续绘制'],carried=[x['id'] for x in extras[:2]],
                acks=[dict(id=x['id'],state='sent') for x in extras[2:]]))
        if path.startswith('/studio-media/') and state['job'] in ('pending','final','stale'):
            return r.fulfill(json=dict(channel='test-media',account='A',status='绘制白帆船',reply=state.get('reply','已收到帆船的要求'),question=state.get('question'),
                steps=['已开始','绘制白帆船']+(['已完成'] if state.get('sub_done') else []),details=[dict(index=1,label='绘制白帆船',body='正在描绘白帆。')],
                acks=[dict(id=x['id'],state='sent') for x in extras]))
        if path in ('/studio-chat/test-media/continue','/studio-chat/test-media/append-files','/studio-chat/next-media/continue'):
            if state.get('legacy') and path.endswith('/append-files'):
                return r.fulfill(status=404,json=dict(detail='Not Found'))
            state['last_channel']=path
            extras.append(r.request.post_data_json)
            return r.fulfill(json=dict(queued=True))
        if path=='/v1/media/late.mp4':
            return r.fulfill(content_type='video/mp4',body=clip)
        if path=='/studio-chat/inbox':
            q=r.request.post_data_json
            if q['token']=='b'*32:
                if state['stream']=='pending':
                    return r.fulfill(json=dict(account='AcctA',revision=0,changes={}))
                if state['stream']=='orphan' or q['revision']:return r.fulfill(json={'closed':True})
                return r.fulfill(json=dict(account='AcctA',revision=1,changes=dict(videos=[dict(url='/v1/media/late.mp4')])))
            assert q['token']=='a'*32
            if q['revision']:return r.fulfill(json={'closed':True})
            return r.fulfill(json=dict(account='AcctA',revision=1,changes=dict(
                moods=[dict(id='',text='🎉')],bubbles=['开始','主动补发','主动补发'],videos=[dict(url='/v1/media/late.mp4')])))
        if r.request.method == 'POST':
            posts.append((path, r.request.post_data_json))
            if path=='/studio-chat/turn':
                if state['stream']=='pending':
                    return r.fulfill(json=dict(choices=[dict(message=dict(content='',
                        mv_activity=dict(account=state.get('pending_owner','AcctA'),closed=True,collecting=True,inbox='b'*32)))]))
                if state['stream']=='push':
                    return r.fulfill(json=dict(choices=[dict(message=dict(content='开始',
                        mv_activity=dict(account='AcctA',closed=True,inbox='a'*32)))]))
                if state['stream']=='integrity':
                    label='生成单视频素材失败'
                    details='错误码 `integrity_check_failed`\n错误信息 “The video could not be made.”\n状态码 500，media_type 为 video，ok: false。'
                    activity=dict(closed=True,task_state='已完成',title='用新图重新生成视频',
                        steps=['已开始','已完成','子智能体 01',label],details=[dict(index=3,label=label,body=details)])
                    data=dict(choices=[dict(delta=dict(content='又被拦下了，没产出文件。',mv_activity=activity))])
                    return r.fulfill(content_type='text/event-stream',body='data: '+json.dumps(data)+'\n\ndata: [DONE]\n\n')
                if state['stream']=='images':
                    return r.fulfill(json=dict(choices=[dict(message=dict(content='',mv_activity=dict(closed=True,assets=[
                        dict(kind='image',url='/v1/media/bamboo.png'),dict(kind='image',url='/v1/media/boat.png')]))) ]))

                if state['stream'] in ('clip','no-clip'):
                    activity=dict(closed=True)
                    if state['stream']=='clip':activity['video']=dict(url='/v1/media/from-chat.mp4')
                    else:activity['missing_video']=True
                    data=dict(choices=[dict(delta=dict(content='风路过窗台',mv_activity=activity))])
                    return r.fulfill(content_type='text/event-stream',body='data: '+json.dumps(data)+'\n\ndata: [DONE]\n\n')
                if state['stream'] in ('unconfirmed','recovered'):
                    info=dict(receipt,account='AcctA',inbox='a'*32) if state['stream']=='recovered' else receipt
                    data={'choices':[{'delta':{'content':'','mv_activity':info}}]}
                    return r.fulfill(content_type='text/event-stream',body='data: '+json.dumps(data)+'\n\ndata: [DONE]\n\n')
                if state['stream']=='widgets':
                    data={'choices':[{'delta':{'content':'文件已准备好。\n\n私有清单\n\n空间','mv_widgets':widgets(),'mv_activity':{'step':'核对附件','account':'TEST_1'}}}]}
                    return r.fulfill(content_type='text/event-stream',body='data: '+json.dumps(data)+'\n\ndata: [DONE]\n\n')
                if state['stream']=='revision':
                    parts=[{'content':'分辨率需要复查。'},{'content':'','mv_replace':'实测分辨率是 720×960。'},{'content':'\n\n谢谢，谢谢。'}]
                    wire=''.join('data: '+json.dumps({'choices':[{'delta':part}]})+'\n\n' for part in parts)
                    return r.fulfill(content_type='text/event-stream',body=wire+'data: [DONE]\n\n')
                data = {'choices':[{'delta':{'content':'湖面上的**小船**正驶向远山。'}}]}
                if state['stream']=='http':
                    return r.fulfill(status=503,body='Unavailable')
                tail='' if state['stream']=='lost' else 'data: [DONE]'
                return r.fulfill(content_type='text/event-stream',body='data: '+json.dumps(data)+'\r\n\r\n'+tail)
            return r.fulfill(json={'id':str(len(posts))})
        if path.startswith('/v1/media/'):
            if state['missing']:return r.fulfill(status=404)
            if path.endswith('/bamboo.png'):
                return r.fulfill(path=str(root/'public'/'nailong.png'))
            return r.fulfill(content_type='image/png',body=b'asset')
        if path.startswith('/v1/'):
            polls.append(path)
            if state['job']=='local_timeout':
                return r.fulfill(json=dict(status='failed',error='90 秒内没有取得 Muse 送达结果。为避免重复生成，已停止自动提交，请先核对原对话。'))
            if state['job']=='unconfirmed':
                return r.fulfill(json=dict(status='failed',error='未确认送达',account='A',mv_activity=receipt))
            if state['job']=='quota':
                return r.fulfill(json={'status':'failed','error':'模型未生成媒体，仅返回文本:你已达到每周视频生成数量上限。'})
            if state['job']=='extended':
                return r.fulfill(json={'status':'completed','quota_switches':1,'attempt':2,
                    'extension':{'source':10,'total':15,'added':5,'method':'copy'},
                    'result':{'url':'/v1/media/long.mp4'}})
            if state['job']=='offline':return r.abort()
            if state['job'] in ('stale','rotated'):
                return r.fulfill(json={'account':'B','status':'processing','progress':25,'attempt':2,'quota_switches':1})
            if state['job']=='unpublished':return r.fulfill(json={'status':'completed','result':{}})
            if state['job']=='final':
                return r.fulfill(json={'status':'completed','result':{'url':'/v1/media/bamboo.png'},
                    'mv_activity':dict(closed=True,account='A',title='竹影交付',steps=['已开始','保存竹影'],
                                       acks=[dict(id=x['id'],state='sent') for x in extras])})
            if state['job']=='failed':return r.fulfill(json={'status':'failed','error':'素材格式无效'})
            if state['job']=='pending':return r.fulfill(json={'status':'processing','progress':25,'attempt':1})
            return r.fulfill(json={'status':'completed','result':{'url':'/v1/media/'+path.split('/')[-1]+('.mp4' if 'videos' in path else '.png')}})
        if path=='/admin/media':
            return r.fulfill(json={'media':[{'name':'boat.png','bytes':5,'mtime':1234,'kind':'image'}]})
        if path=='/admin/tasks':
            return r.fulfill(json={'tasks':[dict(id='route',kind='video',status='completed',prompt='跨号任务',account='B',created_at=100,updated_at=135,
                account_route=[dict(account='A',at=103,attempt=1,quota=0),dict(account='B',at=120,attempt=2,quota=1)])]})
        if path=='/readyz':
            return r.fulfill(json={'accounts':1})
        return r.fulfill(json={'media':[],'accounts':[],'tasks':[],'config':{},'paths':{},'queue_timeout':3600,'studio':'2.1.1','delivery':'v2','ffmpeg':True})
    with sync_playwright() as pl:
        b=pl.chromium.launch(channel='chrome',headless=True)
        p=b.new_page(viewport={'width':1240,'height':800})
        p.route('**/*',route)
        p.set_default_timeout(3200)
        p.on('pageerror',lambda e: (errors.append(str(e)),print(e)))
        p.goto('http://127.0.0.1:18610/studio/')
        def enter():
            p.click('[data-t=chat]')
            p.wait_for_selector('.mc [data-act=send]:enabled')
        enter()
        p.wait_for_function("document.querySelector('.mc-avatar img').naturalWidth===1254")
        assert p.locator('.mc-avatar img').get_attribute('src')=='./nailong.png'
        assert p.input_value('#mcSec')==''
        assert p.locator('#mcSec option').first.inner_text()=='自动'
        assert p.input_value('#mvSec')==''
        assert p.locator('#mvPresets button[aria-pressed=true]').inner_text()=='自动'
        def ask(s):
            p.fill('.mc textarea',s)
            with p.expect_request(lambda r:r.method=='POST'):
                p.press('.mc textarea','Enter')
            p.wait_for_selector('.mc-row:last-child .mc-actions, .mc-row:last-child [role=status].mc-hint')
            return posts[-1]
        def restore_job(prompt, kind='image', params=None):
            # Older releases persisted /v1 jobs. They must still resume, but
            # the new composer must never create one or replay its POST.
            p.evaluate("""async row=>{
                const db=await new Promise(ok=>{const r=indexedDB.open('mv-main-conversation');r.onsuccess=()=>ok(r.result)});
                const tx=db.transaction('turns','readwrite');
                const time=Date.now();
                tx.objectStore('turns').put({...row,time,attachments:[],job:{id:'job'+time}});
                await new Promise(ok=>tx.oncomplete=ok);db.close()
            }""",dict(kind=kind,prompt=prompt,params=params or {}))
            p.reload()
            p.wait_for_selector('.mc [data-act=send]')
        assert ask('湖里有什么？')[0].endswith('/studio-chat/turn')
        # Do not inherit the dark dashboard's pale foreground on light bubbles.
        assert p.locator('.mc-rich p').last.evaluate('''el=>{
            const text=getComputedStyle(el),bubble=getComputedStyle(el.closest('.mc-text'));
            return text.color===bubble.color && text.lineHeight===bubble.lineHeight
        }''')
        assert ask('然后呢？')[1]['messages'][1]['role']=='assistant'
        if capture:p.screenshot(path=str(capture/'chat-test.png'))
        for words in ('生成一段3秒的配音','生成一段3秒钟的视频脚本','生成一段3秒钟的音乐','怎么生成一只3秒钟的猫？'):
            assert ask(words)[0].endswith('/studio-chat/turn'),words
        state['stream']='clip'
        ask('给我看刚才的那一条')
        assert p.locator('.mc-row:last-child a[download][href$="from-chat.mp4"]').count()==1
        assert '风路过窗台' in p.locator('.mc-row').last.inner_text()
        state['stream']='no-clip'
        ask('现在好了吗？')
        assert '本轮未取回可播放的视频' in p.locator('.mc-row').last.inner_text()
        state['stream']='normal'
        phrase='生成一个小猫钓鱼视频，9:16宽高比，15秒'
        assert p.locator('#mcMode option').all_text_contents()==['Muse 原生','生成图片','生成视频','续拍视频']
        p.fill('.mc textarea','保留原生草稿')
        p.evaluate("""()=>{const key='mv.chat.options',old=JSON.parse(sessionStorage.getItem(key));
            sessionStorage.setItem(key,JSON.stringify({...old,mode:'chat',tools:true,ratio:'9:16',seconds:'15'}))}""")
        p.reload()
        enter()
        assert p.input_value('#mcMode')=='auto' and p.input_value('.mc textarea')=='保留原生草稿'
        assert not p.input_value('#mcRatio') and not p.input_value('#mcSec')
        assert p.evaluate("JSON.parse(sessionStorage.getItem('mv.chat.options')).mode")=='auto'
        for mode in ['auto','video']:
            if not p.is_visible('#mcMode'):p.click('.mc [data-act=tools]')
            p.select_option('#mcMode',mode)
            if mode=='video':
                p.select_option('#mcSec','15')
                p.select_option('#mcRatio','9:16')
            path,body=ask(phrase.split('，')[0] if mode=='video' else phrase)
            assert path=='/studio-chat/turn' and body['messages'][-1]['content']==phrase
        for text in ['生成一只3秒钟的钓鱼的猫','生成一段31秒视频','生成一张小船的图片','改成水彩风格',
                     '先不要续拍，给我两条建议','写个视频脚本','生成视频，时间定在11:15']:
            path,body=ask(text)
            assert path=='/studio-chat/turn' and body['messages'][-1]['content']==text and not body['files']
        state['stream']='push'
        count=len(posts)
        ask('这轮请稍后补发')
        p.fill('.mc textarea','还没发送的文字')
        p.locator('.mc-row:last-child a[download][href$="late.mp4"]').wait_for()
        assert p.locator('.mc-row:last-child video').evaluate('async v=>{v.muted=true;await v.play();return v.videoWidth}')==320
        assert p.locator('.mc-row:last-child .mc-text').all_inner_texts()==['开始','主动补发','主动补发']
        assert p.locator('.mc-row.mine').last.locator('.mc-mood').all_inner_texts()==['🎉']
        assert len(posts)==count+1 and p.input_value('.mc textarea')=='还没发送的文字'
        p.reload()
        enter()
        assert p.locator('.mc-row:last-child .mc-text').all_inner_texts()==['开始','主动补发','主动补发']
        assert p.locator('.mc-row.mine').last.locator('.mc-mood').all_inner_texts()==['🎉']
        state['stream']='recovered'
        count=len(posts)
        ask('先未确认，后补回')
        p.wait_for_selector('.mc-row:last-child .mc-receipt button')
        p.wait_for_selector('.mc-row:last-child .mc-receipt',state='detached')
        p.locator('.mc-row:last-child a[download][href$="late.mp4"]').wait_for()
        assert len(posts)==count+1 and not p.locator('.mc-receipt').count()
        assert p.locator('.mc-row:last-child .mc-text').all_inner_texts()==['开始','主动补发','主动补发']
        assert p.locator('.mc-row.mine').last.locator('.mc-mood').all_inner_texts()==['🎉']
        # Muse can put a video card on the page before its bytes are readable.
        state['stream']='pending'
        count=len(posts)
        ask('先出现视频卡片')
        assert '正在等待 Muse 返回内容' in p.inner_text('.mc-row:last-child'),p.inner_text('.mc-row:last-child')
        p.reload()
        enter()
        assert '正在等待 Muse 返回内容' in p.inner_text('.mc-row:last-child')
        state['stream']='available'
        p.locator('.mc-row:last-child a[download][href$="late.mp4"]').wait_for()
        assert len(posts)==count+1 and not p.locator('.mc-row:last-child .mc-hint,.mc-row:last-child .mc-text').count()
        state['stream']='pending'
        state['pending_owner']='AcctB'
        ask('已经离线的页面')
        state['stream']='orphan'
        p.locator('.mc-row:last-child .mc-hint').filter(has_text='接收已断开').wait_for()
        assert len(posts)==count+2
        state['stream']='integrity'
        _,next_body=ask('换成这张图再生成一遍')
        assert next_body['previous_account']=='AcctB'
        assert '已经离线的页面' not in str(next_body['messages']) and '已生成undefined' not in str(next_body['messages'])
        assert '又被拦下了，没产出文件。' in p.inner_text('.mc-row:last-child')
        assert not p.locator('.mc-row:last-child video').count()
        if not p.is_visible('.mc-activity'):p.locator('.mc-shortcuts button').first.click()
        p.locator('.mc-task').filter(has_text='用新图重新生成视频').first.click()
        assert p.inner_text('.mc-detail-head small')=='已完成'
        p.locator('.mc-steps').get_by_text('生成单视频素材失败',exact=True).click()
        detail=p.inner_text('.mc-summary')
        assert all(t in detail for t in ['integrity_check_failed','The video could not be made.','500','ok: false'])
        p.keyboard.press('Escape')
        p.click('.mc-side-close')
        state['stream']='images'
        ask('生成两张图片')
        assert p.locator('.mc-row:last-child a[download]').count()==2,p.inner_text('.mc-row:last-child')
        state['stream']='normal'
        p.click('.mc [data-act=tools]')
        restore=p.get_by_role('button',name='恢复自动引用',exact=True)
        for target in ['auto','image','video']:
            p.select_option('#mcMode','extend')
            assert '引用上次视频' in p.inner_text('.mc-opts')
            p.click('#mcOmit')
            assert restore.is_visible()
            p.select_option('#mcMode',target)
            assert not restore.is_visible(),target
            assert '引用上次视频' not in p.inner_text('.mc-opts')
        p.select_option('#mcMode','extend')
        label=p.get_by_text('引用上次视频',exact=True)
        label.click()
        assert label.is_visible() and not restore.is_visible()
        p.click('#mcOmit')
        restore.click()
        assert label.is_visible()
        p.select_option('#mcMode','auto')
        p.reload()
        enter()
        assert not restore.is_visible()
        p.click('.mc [data-act=tools]')
        # Native mode must not infer or silently re-upload earlier files.
        path,data=ask('分析上一张图，为什么要生成视频？')
        assert path=='/studio-chat/turn' and not data['files']
        p.click('.mc [data-act=library]')
        p.click('.mc-picker button[aria-label*="boat.png"]')
        p.fill('.mc textarea','保留这份草稿')
        p.click('.mc [data-act=tools]')
        p.select_option('#mcMode','video')
        p.select_option('#mcSec','9')
        p.select_option('#mcRatio','3:4')
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        assert p.input_value('.mc textarea')=='保留这份草稿' and p.locator('.mc-strip>div').count()==1
        _,data=ask('按原构图拍摄')
        assert '3:4宽高比，9秒' in data['messages'][-1]['content'] and len(data['files'])==1
        p.set_input_files('.mc input[type=file]',{'name':'note.pdf','mimeType':'application/pdf','buffer':b'document'})
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        p.fill('.mc textarea','总结附件')
        p.press('.mc textarea','Enter')
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert posts[-1][1]['files'][0]['data'].endswith('ZG9jdW1lbnQ=') and posts[-1][1]['messages'][-1]['content']=='总结附件'
        p.locator('.mc-row.mine .mc-file').filter(has_text='note.pdf').last.click()
        assert p.locator('.mc-reader a.mc-pdf').get_attribute('href').startswith('blob:')
        p.locator('.mc-reader [aria-label="关闭文档"]').click()
        p.locator('.mc-row:last-child').hover()
        p.locator('.mc-row:last-child [aria-label="收藏回复"]').click()
        p.keyboard.press('Control+k')
        p.locator('.mc-filters').get_by_text('文件',exact=True).click()
        p.fill('.mc-search input','note.pdf')
        assert 'note.pdf' in p.inner_text('.mc-hits')
        p.fill('.mc-search input','')
        p.locator('.mc-filters').get_by_text('收藏',exact=True).click()
        assert p.locator('.mc-hits button').count()==1
        p.keyboard.press('Escape')
        p.click('.mc [data-act=menu]')
        with p.expect_download() as archive:
            p.click('.mc [data-act=export]')
        assert '总结附件' in archive.value.path().read_text(encoding='utf8')
        state['stream']='lost'
        ask('中断测试')
        assert '已中断' in p.inner_text('.mc-row:last-child') and '小船' in p.inner_text('.mc-row:last-child')
        state['stream']='http'
        ask('无效响应')
        assert '503' in p.inner_text('.mc-row:last-child')
        assert not p.locator('.mc[data-mascot]').count()
        state['stream']='ok'
        assert '中断测试' not in str(ask('继续聊')[1]['messages'])
        state['job']='pending'
        n=len(posts)
        restore_job('生成一张白帆船的图片')
        p.wait_for_selector('.mc-progress')
        assert p.inner_text('.mc-live-reply')=='已收到帆船的要求'
        p.click('.mc-progress')
        p.locator('.mc-summary').filter(has_text='已收到帆船的要求').wait_for()
        state['reply']='正在处理帆船的构图'
        p.locator('.mc-summary').filter(has_text=state['reply']).wait_for(timeout=6000)
        assert p.locator('.mc-live-reply').count()==1 and p.inner_text('.mc-live-reply')==state['reply']
        state['sub_done']=True
        p.locator('.mc-steps').get_by_text('等待图片文件',exact=True).wait_for(timeout=6000)
        assert p.locator('.mc-detail-head small').inner_text()=='进行中'
        state['sub_done']=False
        p.keyboard.press('Escape')
        p.fill('.mc textarea','接下来再讨论')
        assert p.is_enabled('.mc-bar .send')
        p.press('.mc textarea','Enter')
        p.fill('.mc textarea','背景清晨')
        p.click('.mc-bar .send')
        p.wait_for_function("document.querySelectorAll('.mc-follow').length===2&&!document.querySelector('.mc-follow>small')",timeout=6000)
        assert [x['text'] for x in extras]==['接下来再讨论','背景清晨']
        p.fill('.mc textarea','下一条草稿')
        p.reload()
        p.wait_for_selector('.mc-progress')
        p.wait_for_selector('.mc.mc-poses-ready[data-mascot=video]')
        assert p.input_value('.mc textarea')=='下一条草稿'
        assert p.locator('.mc-follow').count()==2 and not p.locator('.mc-follow>small').count()
        state['job']='stale'
        p.locator('.mc-progress').filter(has_text='已换号').wait_for(timeout=6000)
        assert not p.locator('.mc-live-reply').count()
        p.fill('.mc textarea','换号后增加水面倒影')
        p.press('.mc textarea','Enter')
        assert len(extras)==2
        state['job']='rotated'
        p.wait_for_function("document.querySelectorAll('.mc-follow').length===3&&!document.querySelector('.mc-follow>small')",timeout=9000)
        assert len(extras)==3 and state['last_channel']=='/studio-chat/next-media/continue'
        state['job']='completed'
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert len(posts)==n and polls[-1]==polls[-2]
        state['missing']=True
        p.locator('.mc-row:last-child').get_by_text('修改',exact=True).click()
        p.fill('.mc textarea','把上一张图改成海报')
        p.press('.mc textarea','Enter')
        p.locator('.mc-row:last-child').get_by_text('引用的原作品已不可用',exact=False).wait_for()
        assert len(posts)==n
        state.update(job='failed',missing=False)
        restore_job('画一张竹林')
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert '素材格式无效' in p.inner_text('.mc-row:last-child')
        p.locator('.mc-row:last-child').get_by_text('重新编辑',exact=True).click()
        assert p.input_value('.mc textarea')=='画一张竹林'
        state['job']='offline'
        p.fill('.mc textarea','')
        restore_job('画一张竹林')
        resume=p.locator('.mc-row:last-child').get_by_role('button',name='继续查询',exact=True)
        resume.wait_for(timeout=13000)
        if not p.locator('.mc-activity').is_visible():p.locator('.mc-shortcuts button').first.click()
        paused=p.locator('.mc-task[data-state="查询暂停"]').filter(has_text='竹林')
        paused.first.click()
        assert p.locator('.mc-detail').get_by_role('button',name='继续查询').is_visible()
        p.keyboard.press('Escape')
        # Resume an older job after a newer conversation. Follow-ups, progress,
        # stop controls and terminal snapshots must all refer to the original turn.
        ask('另一条无关的提问？')
        n=len(posts)
        state['job']='pending'
        p.locator('.mc-row').get_by_text('继续查询',exact=True).click()
        p.locator('.mc-progress').click()
        assert '竹林' in p.inner_text('.mc-detail-head')
        p.keyboard.press('Escape')
        assert '竹林' in p.inner_text('.mc-current')
        p.fill('.mc textarea','保留林间薄雾')
        p.press('.mc textarea','Enter')
        p.wait_for_function("document.querySelectorAll('.mc-follow').length===4")
        assert '竹林' in p.locator('.mc-row.mine').filter(has_text='保留林间薄雾').inner_text()
        assert '保留林间薄雾' not in p.locator('.mc-row.mine').last.inner_text()
        p.click('.mc-side-close')
        p.click('.mc-working')
        p.wait_for_selector('.mc-head',state='hidden')
        assert not p.is_visible('.mc-detail')
        p.locator('.mc-current .mc-task').click()
        assert '竹林' in p.inner_text('.mc-detail-head')
        p.keyboard.press('Escape')
        state['job']='final'
        p.locator('.mc-row a[download][href*="bamboo"]').wait_for(timeout=6000)
        p.locator('.mc-task').filter(has_text='竹影交付').wait_for()
        assert not p.locator('.mc-follow>small').count()
        assert extras[-1]['text']=='保留林间薄雾'
        state['job']='completed'
        p.click('.mc-side-close')
        assert len(posts)==n
        state['job']='unpublished'
        restore_job('画一张留白山水画')
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        n=len(posts)
        state['job']='completed'
        p.locator('.mc-row:last-child').get_by_role('button',name='继续查询',exact=True).click()
        p.locator('.mc-row:last-child a[download]').wait_for()
        assert len(posts)==n
        p.keyboard.press('Control+k')
        p.fill('.mc-search input','竹林')
        assert p.locator('.mc-hits button').count()==2
        p.keyboard.press('Escape')
        p.locator('.mc-search').wait_for(state='detached')
        n=len(posts)
        p.set_input_files('.mc input[type=file]',{'name':'bad.pdf','mimeType':'application/pdf','buffer':b'bad'})
        state['old_server']=True
        p.fill('.mc textarea','请总结这份文件')
        p.press('.mc textarea','Enter')
        p.locator('.mc-row:last-child').get_by_text('当前后台尚未开放原件发送',exact=False).wait_for()
        state.pop('old_server')
        assert n==len(posts)
        feed=p.locator('.mc-feed')
        p.wait_for_timeout(250)
        gap='e=>e.scrollHeight-e.scrollTop-e.clientHeight'
        assert abs(feed.evaluate(gap))<3
        feed.evaluate('e=>e.scrollTop=0')
        p.locator('.mc-jump').wait_for()
        p.fill('.mc textarea','本地草稿\n'*6)
        p.wait_for_timeout(150)
        assert feed.evaluate('e=>e.scrollTop')<3
        p.click('.mc-jump')
        assert abs(feed.evaluate(gap))<3
        p.fill('.mc textarea','')
        p.click('.mc [data-act=menu]')
        p.click('.mc [data-act=context]')
        p.fill('.mc-memory textarea','绿眼睛，暖色棚拍，项目 825')
        p.get_by_text('保存设置',exact=True).click()
        p.reload()
        p.wait_for_selector('.mc-pin')
        state['job']='extended'
        restore_job('续接此公仔后续的动作','video',{'video_mode':'extend'})
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert '已换号' in p.inner_text('.mc-row:last-child')
        assert '本机合片 15 秒' in p.inner_text('.mc-row:last-child')
        state['job']='quota'
        restore_job('续拍5秒，保持绿色眼睛','video',{'video_mode':'extend'})
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert '你已达到每周视频生成数量上限。' in p.inner_text('.mc-row:last-child')
        p.locator('.mc-row:last-child').get_by_text('重新编辑',exact=True).click()
        assert p.input_value('#mcMode')=='extend'
        path,body=ask(p.input_value('.mc textarea'))
        assert path=='/studio-chat/turn' and '项目 825' in body['messages'][-1]['content']
        p.click('.mc-pin')
        p.locator('.mc-memory input[type=checkbox]').check()
        p.fill('.mc-memory textarea','')
        p.get_by_text('保存设置',exact=True).click()
        _,data=ask('如何续拍视频？')
        # A random delivery UUID may contain the digits 825. Inspect
        # all request content except that independently generated token.
        content={k:v for k,v in data.items() if k!='delivery_id'}
        assert len(data['messages'])==1 and '825' not in str(content),content
        state['stream']='revision'
        ask('这条视频的分辨率是多少？')
        final='实测分辨率是 720×960。\n\n谢谢，谢谢。'
        assert p.locator('.mc-row:last-child .mc-text').inner_text()==final
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        assert p.locator('.mc-row:last-child .mc-text').inner_text()==final
        assert ask('再确认一下')[1]['messages'][-2]['content']==final
        line='这条不是标准 720P。\n\n我查了你发的这个文件，实际是 720×960，竖屏 3:4，15秒、24fps。标准 720P 是 1280×720，竖屏版对应 720×1280。这条只是宽度达到了 720，高度和总像素都比标准 720P 少'
        tip='\n\n帮我转成竖屏720×1280'
        lead='我来核对这条视频文件的实际分辨率。'
        complete=line+'一些。\n\n需要的话，我可以帮你转成竖屏。'
        old=lead+line+tip+line+'一些。\n\n需要的话，我可以帮'+tip+complete+tip
        p.evaluate("""async answer=>{
            const db=await new Promise(ok=>{const r=indexedDB.open('mv-main-conversation');r.onsuccess=()=>ok(r.result)});
            const tx=db.transaction('turns','readwrite');
            tx.objectStore('turns').put({time:Date.now()+100,kind:'chat',prompt:'这条',attachments:[],answer});
            await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""",old)
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        assert p.locator('.mc-row:last-child .mc-text').inner_text()==lead+complete
        state['stream']='widgets'
        ask('给我文件和语音')
        assert p.locator('.mc-row:last-child').inner_text().count('私有清单')==1
        assert '文件已准备好。' in p.locator('.mc-row:last-child').inner_text()
        p.locator('.mc-row:last-child .mc-file').filter(has_text='春日散步.md').click()
        assert not p.locator('.mc-reader img').count()
        assert p.locator('.mc-reader h1').inner_text()=='春日散步'
        with p.expect_download() as download:
            p.click('.mc-reader [aria-label=更多操作]')
            p.click('.mc-md-menu [aria-label=下载]')
        assert download.value.path().read_text(encoding='utf8')==widgets()[0]['text']
        p.keyboard.press('Escape')
        p.click('.mc-play')
        p.wait_for_selector('.mc-play.playing')
        p.click('.mc-play')
        p.click('.mc-audio-more')
        p.click('.mc-rates button:has-text("1.5×")')
        assert p.eval_on_selector('.mc-player audio','e=>e.playbackRate')==1.5
        p.click('.mc-space')
        assert p.locator('.mc-origin').get_attribute('href')=='https://muse.ai/library/artifacts/test'
        p.click('.mc-side-close')
        p.locator('.mc-shortcuts button').first.click()
        assert p.locator('.mc-profile img').get_attribute('src')=='./nailong.png'
        p.get_by_role('button',name='跨号任务').click()
        assert '额度不足，切换账号 · B' in p.inner_text('.mc-steps')
        p.keyboard.press('Escape')
        p.click('.mc-side-close')
        state['stream']='ok'
        p.fill('.mc textarea','保留草稿')
        before=len(posts)
        with p.expect_request(lambda r:r.method=='POST'):
            p.click('.mc-choices button:first-child')
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert len(posts)==before+1 and p.input_value('.mc textarea')=='保留草稿'
        assert '保留草稿' not in str(posts[-1])
        assert '去海边' in str(posts[-1]) and '可选回复' in str(posts[-1])
        p.fill('.mc textarea','')
        p.reload()
        p.wait_for_selector('.mc-choices button[aria-pressed=true]:disabled')
        assert p.locator('.mc-player audio').count()==1
        assert p.locator('.mc-row:last-child>time').get_attribute('datetime')
        # Supply one step at a time, as a live Muse stream would.
        p.set_viewport_size({'width':1440,'height':850})
        if not p.is_visible('.mc-side'):
            p.locator('.mc-shortcuts button').first.click()
        p.wait_for_selector('.mc-profile')
        p.wait_for_selector('.mc-head',state='hidden')
        p.evaluate(r"""()=>{
          const original=window.fetch;
          window.fetch=(url,opts)=>{
            if(!String(url).endsWith('/studio-chat/turn'))return original(url,opts);
            return Promise.resolve(new Response(new ReadableStream({start(c){
              window.simulateStep=status=>c.enqueue(new TextEncoder().encode('data: '+
                JSON.stringify({choices:[{delta:{mv_activity:{status}}}]})+'\n\n'));
              opts.signal.addEventListener('abort',()=>c.error(opts.signal.reason))
            }}),{headers:{'content-type':'text/event-stream'}}))
          }
        }""")
        p.fill('.mc textarea','介绍一下你的工作方式')
        p.press('.mc textarea','Enter')
        p.wait_for_function("!!window.simulateStep")
        p.eval_on_selector('.mc [data-act=send]',"b=>b.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,detail:2}))")
        assert p.is_visible('.mc-typing')
        for label,pose,pos in [('创建故事文件夹','work','0% 0%'),('生成图片素材','video','100% 100%'),
                               ('正在回复','work','0% 0%'),('核验生成剧照','video','100% 100%'),('创建清单','work','0% 0%'),('查阅视频资料','research','100% 0%'),
                               ('录制语音','audio','0% 100%'),('剪辑视频','video','100% 100%')]:
            p.evaluate('label=>window.simulateStep(label)',label)
            p.wait_for_selector('.mc.mc-poses-ready[data-mascot='+pose+']')
            p.wait_for_function("label=>document.querySelector('.mc-wire').textContent===label",arg=label)
            assert p.locator('.mc-wire svg').count()==1
            assert label in p.inner_text('.mc-working')==p.inner_text('.mc-wire')
            assert not p.is_visible('.mc-avatar')
            assert p.is_visible('.mc-portrait')
            assert p.eval_on_selector('.mc-portrait .mc-figure',"e=>getComputedStyle(e,'::after').backgroundPosition")==pos
        p.click('.mc [data-act=send]')
        p.wait_for_selector('.mc[data-mascot]',state='detached')
        assert not p.is_visible('.mc-working')
        assert '已停止' in p.inner_text('.mc-row:last-child')
        # A slow upload preflight must be cancelled before any upstream request.
        p.evaluate("""()=>{
            const fetchBefore=window.fetch;
            window.fetch=(url,opts)=>{
                if(!String(url).endsWith('/studio-chat/capabilities'))return fetchBefore(url,opts);
                window.reading=true;
                return new Promise((_,reject)=>opts.signal.addEventListener('abort',()=>{
                    window.cancelled=true;reject(opts.signal.reason)
                }))
            }
        }""")
        p.set_input_files('.mc input[type=file]',{'name':'slow.pdf','mimeType':'application/pdf','buffer':b'document'})
        p.fill('.mc textarea','请总结这份文档')
        p.press('.mc textarea','Enter')
        p.wait_for_function("window.reading===true")
        p.click('.mc [data-act=send]')
        p.wait_for_function("window.cancelled===true")
        p.locator('.mc-row:last-child').get_by_text('已停止',exact=False).wait_for()
        for w in [1440,900,390,320]:
            p.set_viewport_size({'width':w,'height':750})
            assert p.evaluate('document.body.scrollWidth')<=w
            assert p.is_visible('.mc textarea')
        # In a mixed message every clip has its own reference and continuation actions.
        p.set_viewport_size({'width':1440,'height':840})
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        state.update(stream='ok', job='completed')
        p.set_input_files('.mc input[type=file]',[
            dict(name='still.png',mimeType='image/png',buffer=b'still'),
            dict(name='one.mp4',mimeType='video/mp4',buffer=b'one'),
            dict(name='two.mp4',mimeType='video/mp4',buffer=b'two')])
        ask('描述一下这几份素材')
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        group=p.get_by_role('group',name='素材 3 · two.mp4')
        group.hover()
        group.get_by_role('button',name='素材 3 操作').click()
        group.get_by_text('续拍',exact=True).click()
        assert p.input_value('#mcMode')=='extend'
        assert p.locator('.mc-quote [aria-label="播放视频 two.mp4"]').count()==1
        path,data=ask('从结尾再续拍5秒')
        assert path=='/studio-chat/turn' and '续拍视频' in data['messages'][-1]['content']
        assert [f['data'] for f in data['files']]==['data:video/mp4;base64,dHdv']
        # Stress recovery of a long, mixed-version local conversation.
        p.set_viewport_size({'width':1440,'height':840})
        p.fill('.mc textarea','刷新保留的输入')
        p.evaluate("""async ()=>{
            const db=await new Promise(ok=>{const op=indexedDB.open('mv-main-conversation');op.onsuccess=()=>ok(op.result)});
            const tx=db.transaction('turns','readwrite'),store=tx.objectStore('turns');
            for(let i=1;i<=500;i++)store.put({time:i*1000,kind:'chat',prompt:'记录'+i,answer:'已归档'+i});
            store.put({time:501000,kind:'chat',prompt:'旧消息',answer:'仍可读取',receivedAt:'bad',
                       attachments:[null],widgets:[null,{kind:'audio'}],nativeSteps:[null],nativeHistory:[{}]});
            await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""")
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled',timeout=12000)
        assert p.input_value('.mc textarea')=='刷新保留的输入'
        assert p.locator('.mc-row.mine').count()>500
        assert '仍可读取' in p.locator('#turn-501000-0').inner_text()
        print('500 turns + legacy record restored (ms)',round(p.evaluate('performance.now()')))
        assert ask('恢复后能正常对话吗？')[0].endswith('/studio-chat/turn')
        p.once('dialog',lambda d:d.dismiss())
        p.click('.mc [data-act=menu]')
        p.click('.mc [data-act=clear]')
        assert p.locator('.mc-row.mine').count()>500
        p.once('dialog',lambda d:d.accept())
        p.click('.mc [data-act=menu]')
        p.click('.mc [data-act=clear]')
        p.wait_for_selector('.mc-empty')
        p.reload()
        p.wait_for_selector('.mc-empty')
        assert not p.locator('.mc-row').count()
        assert not errors,errors
        # Every new message, including unrelated prose and original files,
        # must use the same live channel. Only Muse decides what to apply.
        import base64
        state['reply']='正在生成。\n\n风路过窗台。'
        extras.clear()
        state.update(job='pending',stream='ok')
        n=len(posts)
        restore_job('生成一只3秒钟的钓鱼的猫','video')
        p.wait_for_selector('.mc-progress')
        p.fill('.mc textarea','写一首爱情小诗')
        assert '补充到当前对话' in p.locator('.mc-bar [data-act=send]').get_attribute('title')
        p.press('.mc textarea','Enter')
        attachments=[dict(name=name,mimeType=mime,buffer=b'original'+bytes([i]))
                     for i,(name,mime) in enumerate([('衣服.png','image/png'),('a.mp4','video/mp4'),
                        ('a.wav','audio/wav'),('a.pdf','application/pdf'),('notes.md','text/markdown')])]
        p.set_input_files('.mc input[type=file]',attachments)
        p.fill('.mc textarea','  换这件衣服。\n镜头再近一点  ')
        p.press('.mc textarea','Enter')
        p.set_input_files('.mc input[type=file]',attachments[-1])
        p.click('.mc-bar .send')
        # File metadata is also rendered as small text. Only top-level status
        # lines indicate that an acknowledgement is still outstanding.
        p.wait_for_function("document.querySelectorAll('.mc-follow').length===3&&!document.querySelector('.mc-follow>small')",timeout=9000)
        assert len(posts)==n and p.is_visible('.mc-progress')
        assert p.locator('.mc-follow .mc-file small').count()>=1
        assert [x['text'] for x in extras]==['写一首爱情小诗','  换这件衣服。\n镜头再近一点  ','']
        assert state['last_channel']=='/studio-chat/test-media/append-files'
        assert [f['name'] for f in extras[1]['files']]==[a['name'] for a in attachments]
        for file,a in zip(extras[1]['files'],attachments):
            assert base64.b64decode(file['data'].split(',')[1])==a['buffer']
        assert extras[2]['files']==extras[1]['files'][-1:]
        assert not p.locator('.mc-strip>div').count()
        state['legacy']=True
        p.set_input_files('.mc input[type=file]',attachments[-1])
        p.fill('.mc textarea','使用这份文件')
        p.press('.mc textarea','Enter')
        p.locator('.mc-follow>small').filter(has_text='重启').get_by_role('button').click()
        assert p.input_value('.mc textarea')=='使用这份文件'
        assert p.locator('.mc-strip>div').count()==1 and len(extras)==3
        p.locator('.mc-strip>div button').last.click()
        p.fill('.mc textarea','')
        state.pop('legacy')
        state['job']='completed'
        p.wait_for_selector('.mc-progress',state='detached',timeout=6000)
        assert p.locator('.mc-row').last.locator('a[download][href$=".mp4"]').count()==1
        assert '风路过窗台' in p.locator('.mc-row').last.inner_text()
        assert len(posts)==n
        state.pop('reply')
        p.get_by_role('button',name='视频已就绪 · 查看作品').click()
        assert not p.is_visible('.mc-ready-link')
        extras.clear()
        p.once('dialog',lambda d:d.accept())
        p.click('.mc [data-act=menu]')
        p.click('.mc [data-act=clear]')
        p.wait_for_selector('.mc-empty')
        # Manual resend creates a new turn, preserving the failed turn and any unsent draft.
        state.update(stream='unconfirmed',job='unconfirmed')
        p.set_input_files('.mc input[type=file]',[
            dict(name='a.png',mimeType='image/png',buffer=b'first'),
            dict(name='b.png',mimeType='image/png',buffer=b'second')])
        original=ask('生成一段5秒9:16视频，两人相遇')
        p.wait_for_selector('.mc-receipt button')
        assert original[0]=='/studio-chat/turn' and len(original[1]['files'])==2
        assert p.locator('.mc-row').count()==1
        p.reload()
        p.wait_for_selector('.mc-receipt button')
        state['job']='completed'
        state['stream']='ok'
        assert ask('你好')[0].endswith('/studio-chat/turn')
        assert p.locator('.mc-receipt span').inner_text()=='未确认送达'
        p.fill('.mc textarea','未发送的草稿')
        count=len(posts)
        state['stream']='clip'
        p.locator('.mc-receipt button').click()
        p.locator('.mc-row:last-child').get_by_text('续拍',exact=True).wait_for()
        assert len(posts)==count+1 and posts[-1][1]['files']==original[1]['files'] and posts[-1][1]['messages'][-1]==original[1]['messages'][-1] and p.input_value('.mc textarea')=='未发送的草稿'
        assert p.locator('.mc-receipt').count()==1
        state['stream']='unconfirmed'
        ask('这条消息没有得到确认')
        p.wait_for_selector('.mc-row:last-child .mc-receipt button')
        assert p.locator('.mc-receipt').count()==2
        state['stream']='ok'
        assert ask('早上好')[0].endswith('/studio-chat/turn')
        assert p.locator('.mc-receipt').count()==2
        assert not errors,errors
        state['job']='local_timeout'
        restore_job('生成一段5秒视频','video')
        p.wait_for_selector('.mc-row:last-child .mc-receipt button')
        p.reload()
        p.wait_for_selector('.mc-row:last-child .mc-receipt button')
        assert '本地' in p.locator('.mc-row:last-child .mc-receipt span').get_attribute('title')
        state['job']='pending'
        state['question']=dict(id='question-id',text='背景选什么颜色？',options=['浅蓝色','杏黄色'])
        extras.clear()
        before=len(posts)
        restore_job('生成一张小船的图片')
        p.wait_for_selector('.mc-live-reply .mc-choices')
        assert '等待你选择' in p.inner_text('.mc-row:last-child')
        p.fill('.mc textarea','另一个草稿')
        with p.expect_request('**/studio-chat/test-media/continue'):
            p.locator('.mc-live-reply .mc-choices button').first.click()
        p.wait_for_selector('.mc-answered [aria-pressed=true]')
        state['job']='final'
        p.wait_for_function("document.querySelector('.mc-row:last-child img')?.naturalWidth===1254",timeout=6000)
        assert len(extras)==1 and extras[0]['question']=='question-id' and extras[0]['text']=='浅蓝色'
        assert p.input_value('.mc textarea')=='另一个草稿' and len(posts)==before
        p.reload()
        p.wait_for_selector('.mc-answered [aria-pressed=true]:disabled')
        assert not errors and len(posts)==before and len(extras)==1,errors
        # File-only submit must bypass dictation, omit stale history,
        # retain duplicate names and render a pure-widget response.
        state['originals']=True
        p.fill('.mc textarea','')
        p.set_input_files('.mc input[type=file]',[{'name':'表.csv','mimeType':'text/csv','buffer':v} for v in (b'one',b'two')])
        p.click('.mc [data-act=send].send')
        p.wait_for_selector('.mc-row:last-child .mc-file')
        path,body=posts[-1]
        assert path=='/studio-chat/turn' and body['messages']==[dict(role='user',content='')]
        assert [base64.b64decode(v['data'].split(',')[1]) for v in body['files']]==[b'one',b'two']
        p.reload()
        p.wait_for_selector('.mc-row:last-child .mc-file')
        card=p.locator('.mc-row:last-child .mc-file').first
        assert card.locator('td').first.inner_text()=='apple, red' and not card.locator('img').count()
        assert p.locator('.mc-row:last-child .mc-file').last.locator('td').last.inner_text()=='4'
        card.click()
        p.locator('.mc-reader button[aria-label="引用"]').click()
        path,body=ask('这张表里有几个苹果？')
        assert path=='/studio-chat/turn' and body['files'][0]['name']=='统计.csv'
        assert body['messages'][-1]['content'].endswith('这张表里有几个苹果？')
        p.keyboard.press('Control+k')
        p.locator('.mc-filters').get_by_text('文件',exact=True).click()
        p.fill('.mc-search input','统计.csv')
        assert '统计.csv' in p.inner_text('.mc-hits')
        p.keyboard.press('Escape')
        before=len(posts)
        p.evaluate('''()=>{
          const original=window.fetch;
          window.fetch=(url,opts)=>String(url).endsWith('/studio-chat/capabilities')?
            new Promise((ok,no)=>{window.checkingFiles=true;
              opts.signal.addEventListener('abort',()=>no(opts.signal.reason))}):original(url,opts)
        }''')
        p.set_input_files('.mc input[type=file]',{'name':'abort.csv','mimeType':'text/csv','buffer':b'cancel'})
        p.press('.mc textarea','Enter')
        p.wait_for_function('window.checkingFiles===true')
        p.click('.mc [data-act=send]')
        p.locator('.mc-row:last-child').get_by_text('已停止',exact=False).wait_for()
        assert len(posts)==before
        assert not errors,errors
        print('OK',root.name,len(posts))
        b.close()


if __name__=='__main__':
    run(Path(__file__).resolve().parents[1])
