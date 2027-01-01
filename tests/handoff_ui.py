"""Browser replay of desktop chat handoff, original owner and pending followups."""
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
errors=[]
owners=['11110abc09fe','22220abc09fe']
posts=[]
def serve(route):
    r=route.request
    path=urlsplit(r.url).path
    if path.startswith('/studio/'):
        file=root/'public'/(path.split('/')[-1] or 'index.html')
        if file.is_file():return route.fulfill(path=str(file))
    if path.startswith('/v1/media/') and path.endswith('.mp4'):
        return route.fulfill(content_type='video/mp4',body=clip)
    if path=='/studio-chat/main':
        assert r.post_data_json['account'] in owners and not r.post_data_json['manual']
        return route.fulfill(status=409,json={})
    if r.method=='POST':
        posts.append((path,r.post_data_json))
        return route.fulfill(json={'queued':True})
    route.fulfill(json=dict(media=[],tasks=[],accounts=[dict(id=k,label=v,enabled=True,essential_ok=True)
        for k,v in zip(owners,['晨光','湖面'])],paths={},config={}))

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='msedge',headless=True)
    p=browser.new_page(viewport=dict(width=1540,height=920))
    p.set_default_timeout(6000)
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.route('**/*',serve)
    p.goto('http://127.0.0.1:18610/studio/')
    p.click('[data-t=chat]')
    p.wait_for_selector('.mc [data-act=send]:enabled')
    def fake_stream():
        p.evaluate(r"""()=>{
      const orig=window.fetch,enc=new TextEncoder();
      window.fetch=(url,opts)=>{
        if(!String(url).endsWith('/studio-chat/turn'))return orig(url,opts);
        window.requests=(window.requests||0)+1;
        window.latest=JSON.parse(opts.body);
        return Promise.resolve(new Response(new ReadableStream({start(c){
          window.push=d=>c.enqueue(enc.encode('data: '+JSON.stringify({choices:[{delta:d}]})+'\n\n'));
          window.finish=()=>{c.enqueue(enc.encode('data: [DONE]\n\n'));c.close()}
        }}),{headers:{'content-type':'text/event-stream'}}))
      }
    }""")
    fake_stream()
    def send(t):
        p.fill('.mc textarea',t)
        p.press('.mc textarea','Enter')
    def event(**info):
        p.evaluate('d=>push({mv_activity:d})',info)
    def assign(i,**kw):
        k=owners[i]
        event(account=k,step='正在接续任务' if i else '正在准备工作区',
              assignment=dict(account=k,attempt=i+1,quota=i,at=1710500000+i),**kw)
    def sent(n):
        for _ in range(100):
            if len(posts)>=n:break
            p.wait_for_timeout(20)
        assert len(posts)==n,(n,posts,errors)
        return posts[-1][1]['id']
    send('接续验收')
    p.wait_for_function('window.requests===1')
    assign(0)
    event(account=owners[0],channel='a',title='第一轮旧状态',steps=['已开始','生成前检查'],
          details=[dict(index=1,label='生成前检查',body='原账号步骤')])
    # A waiting reminder belongs below the live task, never over the composer.
    notice=p.locator('.mc-profile .mc-wire + .mc-wait-notice')
    def layout():
        # Measure layout independently of the whole workbench's entrance animation.
        return p.locator('.mc-profile button,.mc-rail,.mc-box').evaluate_all(
            'els=>els.map(e=>[e.offsetLeft,e.offsetTop,e.offsetWidth,e.offsetHeight])')
    before=layout()
    event(waiting=True,status='正在读取 media 工具命名空间')
    event(waiting=True)
    expect(notice).to_have_text('工作台 · 仍在等待 Muse，消息接收保持开启')
    expect(p.locator('.mc-wait-notice')).to_have_count(1)
    expect(p.locator('.mc-wire')).to_have_text('正在读取 media 工具命名空间')
    assert layout()==before
    assert notice.evaluate("""el=>{
        const n=el.getBoundingClientRect(),wire=el.previousElementSibling.getBoundingClientRect();
        return n.top>=wire.bottom && n.bottom<document.querySelector('.mc-rail').getBoundingClientRect().top
    }""")
    p.click('.mc-side-close')
    p.locator('.mc-avatar').wait_for()
    event(waiting=True)
    expect(p.locator('.mc-dock .mc-wait-notice')).to_have_count(0)
    p.click('.mc-avatar')
    expect(notice).to_be_visible()
    p.evaluate("push({content:'A 的未完成文字'})")
    send('追发一')
    a=sent(1)
    event(account=owners[0],acks=[dict(id=a,state='sent')])
    event(moods=[dict(id='',text='🎉'),dict(id=a,text='👍🏽')])
    expect(p.locator(':is(.mc-row.mine,.mc-follow.mine) .mc-mood')).to_have_text(['🎉','👍🏽'])
    expect(p.locator('.mc-follow .mc-mood')).to_have_text('👍🏽')
    send('回执未知')
    b=sent(2)
    event(account=owners[0],acks=[dict(id=b,state='posted')])
    send('尚在队列')
    q=sent(3)
    event(account=owners[0],collecting=True)
    event(account=owners[0],closed=True)
    event(account=owners[0],official_notice='消息额度已耗尽')
    event(account=owners[0],handoff=True,step='额度不足，正在交接任务')
    send('正在换号时追加')
    assign(1,unsent=[q])
    event(account=owners[1],channel='b',carried=[a])
    c=sent(5)
    expect(p.locator(':is(.mc-row.mine,.mc-follow.mine) .mc-mood')).to_have_count(0)
    assert [path for path,_ in posts]==['/studio-chat/a/continue']*3+['/studio-chat/b/continue']*2
    assert posts[3][1]['id']==q and posts[4][1]['text']=='正在换号时追加'
    event(account=owners[1],acks=[dict(id=k,state='sent') for k in [q,c]])
    p.evaluate("()=>{push({content:'已完成接续验收'});finish()}")
    p.locator('.mc-row:last-child').filter(has_text='已完成接续验收').wait_for()
    expect(p.locator('.mc-wait-notice')).to_have_count(0)
    assert p.evaluate('requests')==1
    def check():
        body=p.locator('.mc-list').inner_text()
        assert body.count('已完成接续验收')==1 and 'A 的未完成文字' not in body,body
        assert '已换号继续同一任务' in body and '送达未确认' in body,body
        p.locator('.mc-task').filter(has_text='接续验收').first.click()
        expect(p.locator('.mc-steps')).to_contain_text('已分配账号(1) · 晨光 · '+owners[0])
        expect(p.locator('.mc-steps')).to_contain_text('切换账号(2) · 湖面 · '+owners[1])
        expect(p.locator('.mc-steps')).to_contain_text('生成前检查')
        p.locator('.mc-steps button').filter(has_text='生成前检查').click()
        expect(p.locator('.mc-summary')).to_contain_text('原账号步骤')
        expect(p.locator('.mc-summary')).to_contain_text(owners[0])
        assert body.count('消息额度已耗尽')==1
        p.keyboard.press('Escape')
    check()
    p.reload()
    p.click('[data-t=chat]')
    p.locator('.mc-row:last-child').filter(has_text='已完成接续验收').wait_for()
    check()
    assert not errors,errors
    print('A10: same turn, followups, full owners, sidebar and reload passed')
    fake_stream()
    # Hold the HTTP result across an SSE handoff. A closed channel rejected
    # the message before acceptance; a network failure gives no such proof.
    for phase,status in [('before',409),('after',409),('file',409),('after',503)]:
        posts.clear()
        p.evaluate(r"""()=>{const request=window.fetch;let once=true;
          window.fetch=(url,opts)=>{
            if(!once||!String(url).includes('/studio-chat/old/'))return request(url,opts);
            once=false;
            window.oldData=JSON.parse(opts.body);
            return new Promise(ok=>{window.respond=status=>ok(new Response(
              JSON.stringify({detail:'这轮对话已经结束。'}),{status,headers:{'content-type':'application/json'}}))})
          };
          window.requests=0;window.oldData=null
        }""")
        send('迟到回执 '+phase+str(status))
        p.wait_for_function('window.requests===1')
        assign(0)
        event(account=owners[0],channel='old')
        if phase=='file':
            p.set_input_files('.mc input[type=file]',dict(name='补充.txt',mimeType='text/plain',buffer=b'original'))
        send('补充文件要求')
        p.wait_for_function('!!window.oldData')
        if phase=='before':
            p.evaluate('s=>respond(s)',status)
            p.wait_for_timeout(80)
        event(account=owners[0],handoff=True)
        assign(1)
        event(account=owners[1],channel='new')
        marker='新账号已开始回复 '+phase+str(status)
        p.evaluate('text=>push({content:text})',marker)
        p.locator('.mc-row:last-child').filter(has_text=marker).wait_for()
        if phase!='before':p.evaluate('s=>respond(s)',status)
        if status==409:
            k=sent(1)
            endpoint='append-files' if phase=='file' else 'continue'
            assert posts[0]==('/studio-chat/new/'+endpoint,p.evaluate('oldData'))
            if phase=='file':assert posts[0][1]['files'][0]['data'].endswith('b3JpZ2luYWw=')
            event(account=owners[1],acks=[dict(id=k,state='sent')])
        event(account=owners[1],channel='new')
        result='验收完毕 '+phase+str(status)
        p.evaluate("text=>{push({content:text});finish()}",result)
        p.locator('.mc-row:last-child').filter(has_text=result).wait_for()
        assert len(posts)==int(status==409),posts
        assert not errors,errors
    print('P2: certified rejection before and after handoff retried once, ambiguous HTTP failure held')
    posts.clear()
    p.evaluate('window.requests=0')
    send('最后收件期间')
    p.wait_for_function('requests===1')
    assign(0)
    event(account=owners[0],channel='finishing')
    event(account=owners[0],collecting=True)
    event(account=owners[0],closed=True)
    send('在主流结束前发来')
    send('这是第二条')
    p.fill('.mc textarea','原草稿不要动')
    p.evaluate("()=>{push({content:'先前结果'});finish()}")
    p.wait_for_function('requests===2')
    assert p.evaluate('latest.messages.at(-1).content')=='在主流结束前发来'
    assert p.evaluate('latest.previous_account')==owners[0]
    assign(0)
    event(account=owners[0],channel='fresh')
    late=sent(1)
    assert posts[0][0]=='/studio-chat/fresh/continue' and posts[0][1]['text']=='这是第二条'
    event(account=owners[0],acks=[dict(id=late,state='sent')],task_state='进行中')
    p.evaluate("()=>{push({content:'正在生成'});finish()}")
    p.locator('.mc-row:last-child').filter(has_text='正在生成').wait_for()
    assert p.input_value('.mc textarea')=='原草稿不要动'
    assert p.locator('.mc-task').filter(has_text='在主流结束前发来').first.get_attribute('data-state')=='进行中'
    assert not errors and p.evaluate('requests')==2 and len(posts)==1
    print('Late sends survived final collection in order, no duplicates, draft and running state preserved')
    from continuation_test import synth
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        clip=synth(Path(tmp)/'clip.mp4',size='320x240',seconds=2).read_bytes()
    # Completion of a subtask does not seal this stream. Keep the player and
    # the input channel alive even while the next clip is still being produced.
    posts.clear()
    p.evaluate('window.requests=0')
    send('分两段交付')
    p.wait_for_function('requests===1')
    assign(0)
    event(channel='segments',task_state='已完成',title='第一段已完成')
    p.evaluate("push({content:'后半段已生成，正在重试前半段。'})")
    first=dict(url='/v1/media/part.mp4',bytes=123)
    event(video=first)
    event(video=first)
    preview=p.locator('.mc-row:last-child video')
    expect(preview).to_have_count(1)
    assert preview.evaluate('async v=>{v.muted=true;await v.play();return v.videoWidth}')==320
    assert p.locator('.mc-current .mc-task-icon.active').is_visible()
    assert p.locator('.mc-current .mc-task').get_attribute('data-state')=='已完成'
    p.wait_for_function("document.querySelector('.mc-row:last-child video').currentTime>=0.25")
    preview.evaluate("v=>{v.pause();v.dataset.seen='yes'}")
    p.evaluate("push({content:'还有一段。'})")
    expect(p.locator('.mc-row:last-child .mc-text')).to_contain_text('还有一段。')
    assert p.locator('.mc-row:last-child video[data-seen=yes]').count()==1
    send('保存这两段')
    f=sent(1)
    event(acks=[dict(id=f,state='sent')])
    event(video=dict(url='/v1/media/final.mp4',bytes=456))
    p.evaluate("()=>{push({content:'已经发完。'});finish()}")
    expect(p.locator('.mc-row:last-child video')).to_have_count(2)
    expect(p.locator('.mc-current')).to_have_count(0)
    assert p.locator('.mc-row:last-child video').first.evaluate('v=>v.dataset.seen==="yes" && v.currentTime>=0.25')
    assert [v.get_attribute('src').split('/')[-1] for v in p.locator('.mc-row:last-child video').all()]==['part.mp4','final.mp4']
    assert not errors and p.evaluate('requests')==1 and len(posts)==1
    print('Partial delivery, live follow-up, multiple videos and terminal task badge passed')
    send('谢谢')
    p.wait_for_function('requests===2')
    assign(0)
    p.evaluate("push({content:'很高兴。\\n\\n很高兴。\\n\\n下次见。'})")
    event(closed=True,bubbles=['很高兴。','很高兴。\n\n下次见。'],moods=[dict(id='',text='🎉')])
    p.evaluate("finish()")
    expect(p.locator('.mc-row.mine').last.locator('.mc-mood')).to_have_text('🎉')
    expect(p.locator('.mc-row:last-child .mc-text')).to_have_text(['很高兴。','很高兴。 下次见。'],use_inner_text=True)
    assert not errors
    browser.close()
