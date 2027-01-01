"""Drive real composer, SSE, acknowledgements, interrupted history and reload."""
from pathlib import Path
import tempfile
from continuation_test import synth
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def run(p):
    errors, sends, stops = [], [], []
    late = {}
    with tempfile.TemporaryDirectory() as tmp:
        clip=synth(Path(tmp)/'late.mp4', size='160x160', seconds=1).read_bytes()
    p.set_default_timeout(4500)
    p.on('pageerror', lambda e: errors.append(str(e)))

    def serve(route):
        req = route.request
        path = urlsplit(req.url).path
        if path.startswith('/studio/'):
            f = ROOT/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return route.fulfill(path=str(f))
        if path=='/studio-chat/capabilities':
            return route.fulfill(json=dict(native_turn=True,original_files=True,quota_handoff=True))
        if path=='/v1/media/late.mp4':
            return route.fulfill(content_type='video/mp4',body=clip)
        if path.endswith('/stop'):
            stops.append(path)
            return route.fulfill(json=dict(requested=True,listening=True))
        if path=='/studio-chat/inbox':
            return route.fulfill(json=dict(account='demo',revision=int(bool(late)),changes=late))
        if path.endswith('/continue'):
            sends.append(req.post_data_json)
            return route.fulfill(json={'ok': True})
        return route.fulfill(json=dict(media=[], tasks=[], accounts=[], paths={}, config={}))

    p.route('**/*', serve)
    p.add_init_script(r"""
      const original = window.fetch;
      window.fetch=(url,opts)=>{
        if(!String(url).endsWith('/studio-chat/turn'))return original(url,opts);
        window.posted=JSON.parse(opts.body);
        return Promise.resolve(new Response(new ReadableStream({start(c){
          window.emit=delta=>c.enqueue(new TextEncoder().encode('data: '+
            (delta?JSON.stringify({choices:[{delta}]}):'[DONE]')+'\n\n'))
        }}),{headers:{'content-type':'text/event-stream'}}))
      }
    """)
    p.goto('http://127.0.0.1:18610/studio/')
    p.click('[data-t=chat]')
    p.wait_for_selector('.mc [data-act=send]:enabled')

    def send(text, follow=False):
        p.fill('.mc textarea', text)
        if follow:
            with p.expect_response(lambda res: res.url.endswith('/continue')):
                p.press('.mc textarea', 'Enter')
            assert sends[-1]['text'] == text
            return sends[-1]['id']
        p.evaluate('window.emit=null')
        p.press('.mc textarea', 'Enter')
        p.wait_for_function('!!window.emit')
        info(channel='stream')

    def emit(**kwargs):
        p.evaluate('d=>window.emit(d)', kwargs or None)

    def info(**kwargs):
        emit(mv_activity={'account': 'demo', **kwargs})

    def check(*texts):
        bubbles = p.locator('.mc-row:nth-last-child(-n+2) .mc-text')
        expect(bubbles).to_have_text(list(texts), timeout=2300)
        assert bubbles.all_text_contents() == list(texts)
        # Measure in one browser frame. An acknowledgement can replace the
        # entire live fragment between resolving a locator and reading boxes.
        rects = p.wait_for_function("""texts=>{
          const els=[...document.querySelectorAll('.mc-row:nth-last-child(-n+2) .mc-text')];
          if(els.length!==texts.length||els.some((e,i)=>e.textContent!==texts[i]))return false;
          const boxes=els.map(e=>e.getBoundingClientRect());
          return boxes.every(b=>b.height>0)&&boxes.map(b=>[b.top,b.bottom,b.right])
        }""",arg=list(texts)).json_value()
        assert all(a[1] <= b[0] for a,b in zip(rects, rects[1:])), rects
        for i, text in enumerate(texts):
            if text.startswith('补充'):
                assert abs(rects[i][2]-rects[0][2]) < 2, rects
        assert not errors, errors

    def done():
        emit()
        p.wait_for_function("document.querySelector('.mc-row:last-child')?.id.endsWith('-0')")

    def reload():
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')

    send('原请求')
    emit(content='收到\n\n保留标题')
    send_id=send('补充清除标题', True)
    check('原请求','收到\n\n保留标题','补充清除标题')
    info(ack={'id':send_id, 'state':'sent'})
    emit(content='\n\n已更正')
    check('原请求','收到\n\n保留标题','补充清除标题','已更正')
    second=send('补充修改颜色',True)
    info(ack={'id':second, 'state':'sent'})
    emit(content='\n\n已更正')
    order=[['text',0],['text',1],['follow',send_id],['text',2],['follow',second],['text',3]]
    info(bubbles=['收到','保留标题','已更正','已更正'],layout=dict(order=order,styles=[[],[],[],[]]))
    expected=['原请求','收到','保留标题','补充清除标题','已更正','补充修改颜色','已更正']
    check(*expected)
    info(closed=True,bubbles=[],layout=None)
    done()
    check(*expected)
    reload()
    check(*expected)

    p.set_viewport_size(dict(width=410,height=820))
    send('第二轮')
    first=send('补充前置',True)
    emit(content='第一行')
    f=send('补充甲',True)
    g=send('补充乙',True)
    emit(content='\n\n第二行')
    check('第二轮','补充前置','第一行','补充甲','补充乙','第二行')
    # Authoritative page order can differ from the local click position.
    order=[['follow',first],['text',0],['follow',f],['text',1],['follow',g]]
    info(bubbles=['第一行','第二行'],layout=dict(order=order,styles=[[],[]]),
         acks=[dict(id=i,state='sent') for i in [first,f,g]])
    expected=['第二轮','补充前置','第一行','补充甲','第二行','补充乙']
    check(*expected)
    reload()
    check(*expected)
    reload()
    check(*expected)

    send('修订')
    emit(content='初稿')
    f=send('补充要求',True)
    info(ack=dict(id=f,state='sent'))
    emit(mv_replace='全新内容')
    check('修订','补充要求','全新内容')
    info(bubbles=['全新内容'],layout=dict(order=[['text',0],['follow',f]],styles=[[]]))
    check('修订','全新内容','补充要求')
    info(account='other',assignment=dict(attempt=2,account='other'))
    emit(content='其他账号的回复')
    done()
    check('修订','补充要求','其他账号的回复')
    assert len(sends)==6 and not errors, (len(sends),errors)
    p.set_viewport_size(dict(width=1350,height=860))
    send('仍在制作')
    info(thread='same-page')
    emit(content='已开始')
    follow=send('补充说明',True)
    info(ack={'id':follow,'state':'sent'})
    check('仍在制作','已开始','补充说明')
    if not p.locator('.mc-current').is_visible():
        p.click('.mc-avatar')
    with p.expect_response(lambda res:res.url.endswith('/stop')):
        p.locator('.mc-current button[title=停止本次回复],.mc-current button[aria-label=停止本次回复]').first.click()
    info(stopped=True,closed=True)
    info(closed=True,inbox='x'*32)
    done()
    assert len(stops)==1
    send('继续')
    body=p.evaluate('window.posted')
    assert body['previous_account']=='demo' and body['previous_thread']=='same-page'
    assert body['previous_send']=='补充说明' and body['messages'][-1]['content']=='继续'
    info(thread='same-page')
    emit(content='正在核对')
    done()
    late.update(videos=[dict(url='/v1/media/late.mp4')])
    expect(p.locator('.mc-row video')).to_have_count(1)
    assert '已开始' in p.locator('.mc-row:has(video)').inner_text()
    assert not p.locator('.mc-row:last-child video').count()
    reload()
    expect(p.locator('.mc-row video')).to_have_count(1)
    assert len(sends)==7 and not errors, (len(sends),errors)
    print('PASS sidebar stop, same-thread continue, late video, no double send')
    late.clear()
    # Preserve a real SSE binding across reload, then re-edit a historical
    # preflight failure that predates the explicit notSent bit.
    send('甲'*600+'乙')
    info(account='second',thread='transferred',proof='a'*64)
    emit(content='请补图')
    done()
    failed=p.evaluate("""async()=>{
      const db=await new Promise(ok=>{const q=indexedDB.open('mv-main-conversation');q.onsuccess=()=>ok(q.result)});
      const tx=db.transaction('turns','readwrite'),store=tx.objectStore('turns');
      const q=store.openCursor(null,'prev');
      const prev=await new Promise(ok=>q.onsuccess=()=>ok(q.result.value));
      const time=prev.time+1;
      const attachments=['a','b','c'].map(s=>({kind:'image',name:s+'.png',file:new File([s],s+'.png',{type:'image/png'})}));
      store.add({time,previousTime:prev.time,since:prev.since,account:prev.account,attachments,
        kind:'chat',prompt:'',instruction:'',params:{},events:[],
        error:'内部错误: 未能核对原 Muse 会话，消息未发送。请检查原对话后重试。'});
      await new Promise(ok=>tx.oncomplete=ok);db.close();return time
    }""")
    reload()
    status=p.locator(f'#turn-{failed}-0')
    expect(status.locator('.mc-hint[role=status]')).to_contain_text('未能核对')
    assert not status.locator('.mc-text').count()
    status.get_by_text('重新编辑').click()
    p.locator('.mc [data-act=send]').click()
    p.wait_for_function('!!window.posted')
    body=p.evaluate('window.posted')
    assert body['previous_account']=='second' and body['previous_thread']=='transferred'
    assert body['previous_proof']=='a'*64 and 'previous_send' not in body
    assert body['messages']==[dict(role='user',content='')]
    assert [f['name'] for f in body['files']]==['a.png','b.png','c.png']
    assert [f['data'].split(',')[-1] for f in body['files']]==['YQ==','Yg==','Yw==']
    info(account='second',thread='transferred')
    emit(content='收到')
    done()
    assert not errors, errors
    print('PASS historical preflight retry, long prompt, thread proof, 3 ordered files without caption')
    print('PASS live follow-up positions, native reconciliation, duplicate text, recovery, revision and owner switch')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        run(browser.new_page(viewport=dict(width=1180,height=860)))
        browser.close()
