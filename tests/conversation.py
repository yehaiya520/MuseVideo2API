"""Isolated browser tests. All endpoints intercepted, no account or credits."""
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
import json, sys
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
    posts, errors, polls, extras = [], [], [], []
    state={'job':'completed', 'stream':'ok', 'missing':False}
    def route(r):
        path = urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f = root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return r.fulfill(path=str(f))
        if path=='/studio-document/pdf':
            if r.request.post_data_buffer==b'bad':
                return r.fulfill(status=422,json={'detail':'无法提取正文'})
            assert r.request.post_data_buffer==b'document'
            return r.fulfill(json={'text':'文档里的船是白色的'})
        if path.startswith('/studio-media/') and state['job']=='rotated':
            return r.fulfill(json=dict(channel='next-media',account='B',status='继续绘制',
                steps=['继续绘制'],carried=[x['id'] for x in extras[:2]],
                acks=[dict(id=x['id'],state='sent') for x in extras[2:]]))
        if path.startswith('/studio-media/') and state['job'] in ('pending','final','stale'):
            return r.fulfill(json=dict(channel='test-media',account='A',status='绘制白帆船',
                steps=['已开始','绘制白帆船'],details=[dict(index=1,label='绘制白帆船',body='正在描绘白帆。')],
                acks=[dict(id=x['id'],state='sent') for x in extras]))
        if path in ('/studio-chat/test-media/continue','/studio-chat/next-media/continue'):
            state['last_channel']=path
            extras.append(r.request.post_data_json)
            return r.fulfill(json=dict(queued=True))
        if r.request.method == 'POST':
            posts.append((path, r.request.post_data_json))
            if path.endswith('/completions'):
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
            return r.fulfill(content_type='image/png',body=b'asset')
        if path.startswith('/v1/'):
            polls.append(path)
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
            p.wait_for_selector('.mc-row:last-child .mc-actions')
            return posts[-1]
        assert ask('湖里有什么？')[0].endswith('completions')
        assert ask('然后呢？')[1]['messages'][1]['role']=='assistant'
        if capture:p.screenshot(path=str(capture/'chat-test.png'))
        assert ask('生成一张小船的图片')[0].endswith('images/tasks')
        p.reload()
        enter()
        assert ask('改成水彩风格')[1]['images'][0].startswith('data:image/')
        assert ask('让它动起来，生成5秒视频')[1]['duration']==5
        assert 'duration' not in ask('生成视频，第 5 秒转场')[1]
        assert ask('生成一段12秒视频')[1]['duration']==12
        assert ask('把天空换成晚霞')[1]['video_mode']=='edit'
        p.locator('.mc-row:last-child').get_by_text('续拍',exact=True).click()
        extension=ask('镜头转向远山')[1]
        assert extension['video_mode']=='extend' and 'duration' not in extension
        assert ask('续拍5秒，不要改变人物和场景')[1]['video_mode']=='extend'
        assert ask('先不要续拍，给我两条建议')[0].endswith('completions')
        assert ask('生成视频，画面比例9：16')[1]['aspect_ratio']=='9:16'
        assert 'aspect_ratio' not in ask('生成视频，时间定在11:15')[1]
        n=len(posts)
        p.fill('.mc textarea','生成一段31秒视频')
        p.press('.mc textarea','Enter')
        p.locator('.mc-alert').filter(has_text='4 到 30 秒').wait_for()
        assert n==len(posts)
        p.fill('.mc textarea','')
        p.click('.mc [data-act=tools]')
        restore=p.get_by_role('button',name='恢复自动引用',exact=True)
        for target in ['auto','chat']:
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
        p.fill('.mc textarea','分析上一张图，为什么要生成视频？')
        assert '.png' in p.get_attribute('#mcOmit','title')
        path,data=ask(p.input_value('.mc textarea'))
        assert path.endswith('completions') and data['messages'][-1]['content'][1]['image_url']['url'].startswith('data:image/')
        p.fill('.mc textarea','上一段视频里的船是什么颜色？')
        assert '.mp4' in p.get_attribute('#mcOmit','title')
        p.click('#mcOmit')
        assert len(ask(p.input_value('.mc textarea'))[1]['messages'][-1]['content'])==1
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
        assert data['duration']==9 and data['aspect_ratio']=='3:4' and len(data['images'])==1
        p.set_input_files('.mc input[type=file]',{'name':'note.pdf','mimeType':'application/pdf','buffer':b'document'})
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        p.fill('.mc textarea','总结附件')
        p.press('.mc textarea','Enter')
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert '文档里的船是白色的' in posts[-1][1]['messages'][-1]['content'][0]['text']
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
        p.fill('.mc textarea','生成一张白帆船的图片')
        n=len(posts)
        p.press('.mc textarea','Enter')
        p.wait_for_selector('.mc-progress')
        p.fill('.mc textarea','接下来再讨论')
        assert p.is_enabled('.mc-bar .send')
        p.press('.mc textarea','Enter')
        p.fill('.mc textarea','背景清晨')
        p.click('.mc-bar .send')
        p.wait_for_function("document.querySelectorAll('.mc-follow').length===2&&!document.querySelector('.mc-follow small')",timeout=6000)
        assert [x['text'] for x in extras]==['接下来再讨论','背景清晨']
        p.fill('.mc textarea','下一条草稿')
        p.reload()
        p.wait_for_selector('.mc-progress')
        p.wait_for_selector('.mc.mc-poses-ready[data-mascot=video]')
        assert p.input_value('.mc textarea')=='下一条草稿'
        assert p.locator('.mc-follow').count()==2 and not p.locator('.mc-follow small').count()
        state['job']='stale'
        p.locator('.mc-progress').filter(has_text='已换号').wait_for(timeout=6000)
        p.fill('.mc textarea','换号后增加水面倒影')
        p.press('.mc textarea','Enter')
        assert len(extras)==2
        state['job']='rotated'
        p.wait_for_function("document.querySelectorAll('.mc-follow').length===3&&!document.querySelector('.mc-follow small')",timeout=9000)
        assert len(extras)==3 and state['last_channel']=='/studio-chat/next-media/continue'
        state['job']='completed'
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert len(posts)==n+1 and polls[-1]==polls[-2]
        state['missing']=True
        p.fill('.mc textarea','把上一张图改成海报')
        p.press('.mc textarea','Enter')
        p.locator('.mc-row:last-child').get_by_text('引用的原作品已不可用',exact=False).wait_for()
        assert len(posts)==n+1
        state.update(job='failed',missing=False)
        ask('画一张竹林')
        assert '素材格式无效' in p.inner_text('.mc-row:last-child')
        p.locator('.mc-row:last-child').get_by_text('重新编辑',exact=True).click()
        assert p.input_value('.mc textarea')=='画一张竹林'
        state['job']='offline'
        p.press('.mc textarea','Enter')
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
        p.click('.mc-avatar')
        assert '竹林' in p.inner_text('.mc-detail-head')
        p.keyboard.press('Escape')
        state['job']='final'
        p.locator('.mc-row a[download][href*="bamboo"]').wait_for(timeout=6000)
        p.locator('.mc-task').filter(has_text='竹影交付').wait_for()
        assert not p.locator('.mc-follow small').count()
        assert extras[-1]['text']=='保留林间薄雾'
        state['job']='completed'
        p.click('.mc-side-close')
        assert len(posts)==n
        state['job']='unpublished'
        ask('画一张留白山水画')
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
        p.fill('.mc textarea','请总结这份文件')
        p.press('.mc textarea','Enter')
        p.locator('.mc-row:last-child').get_by_text('无法提取正文').wait_for()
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
        path,body=ask('续接此公仔后续的动作，让公仔坐下，然后把衣服再穿上')
        assert path=='/v1/videos' and body['video_mode']=='extend'
        assert len(body['images'])==1 and body['images'][0].startswith('data:video/')
        assert '项目 825' in body['prompt'] and '坐下' in body['prompt']
        assert '已换号' in p.inner_text('.mc-row:last-child')
        assert '本机合片 15 秒' in p.inner_text('.mc-row:last-child')
        state['job']='quota'
        ask('续拍5秒，保持绿色眼睛')
        assert '视频额度不足' in p.inner_text('.mc-row:last-child')
        p.locator('.mc-row:last-child').get_by_text('重新编辑',exact=True).click()
        assert p.input_value('#mcMode')=='extend' and p.locator('.mc-strip>div').count()==1
        state['job']='extended'
        assert ask(p.input_value('.mc textarea'))==posts[-2]
        p.click('.mc-pin')
        p.locator('.mc-memory input[type=checkbox]').check()
        p.fill('.mc-memory textarea','')
        p.get_by_text('保存设置',exact=True).click()
        _,data=ask('如何续拍视频？')
        assert len(data['messages'])==1 and '825' not in str(data)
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
        p.click('.mc-file:not(.mc-space)')
        assert not p.locator('.mc-reader img').count()
        assert p.locator('.mc-reader h1').inner_text()=='春日散步'
        with p.expect_download() as download:
            p.click('.mc-reader a')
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
        p.click('.mc-choices button:first-child')
        assert p.input_value('.mc textarea')=='保留草稿'
        p.fill('.mc textarea','')
        with p.expect_request(lambda r:r.method=='POST'):
            p.click('.mc-choices button:first-child')
        p.wait_for_selector('.mc-row:last-child .mc-actions')
        assert '去海边' in str(posts[-1]) and '可选回复' in str(posts[-1])
        p.reload()
        p.wait_for_selector('.mc-choices button[aria-pressed=true]:disabled')
        assert p.locator('.mc-player audio').count()==1
        assert p.locator('.mc-row:last-child>time').get_attribute('datetime')
        # Supply one step at a time, as a live Muse stream would.
        p.set_viewport_size({'width':1440,'height':850})
        if not p.is_visible('.mc-profile'):
            p.locator('.mc-shortcuts button').first.click()
        p.evaluate(r"""()=>{
          const original=window.fetch;
          window.fetch=(url,opts)=>{
            if(!String(url).endsWith('/chat/completions'))return original(url,opts);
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
        for label,pose,pos in [('创建清单','work','0% 0%'),('查阅视频资料','research','100% 0%'),
                               ('录制语音','audio','0% 100%'),('剪辑视频','video','100% 100%')]:
            p.evaluate('label=>window.simulateStep(label)',label)
            p.wait_for_selector('.mc.mc-poses-ready[data-mascot='+pose+']')
            assert label in p.inner_text('.mc-working')==p.inner_text('.mc-wire')
            for selector in ['.mc-avatar','.mc-portrait']:
                assert p.is_visible(selector)
                assert p.eval_on_selector(selector,"e=>getComputedStyle(e,'::after').backgroundPosition")==pos
        p.click('.mc [data-act=send]')
        p.wait_for_selector('.mc[data-mascot]',state='detached')
        assert not p.is_visible('.mc-working')
        assert '已停止' in p.inner_text('.mc-row:last-child')
        # A slow document parser must be cancelled before any upstream request.
        p.evaluate("""()=>{
            const fetchBefore=window.fetch;
            window.fetch=(url,opts)=>{
                if(!String(url).endsWith('/studio-document/pdf'))return fetchBefore(url,opts);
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
        assert ask('恢复后能正常对话吗？')[0].endswith('/completions')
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
        print('OK',root.name,len(posts))
        b.close()


if __name__=='__main__':
    run(Path(__file__).resolve().parents[1])
