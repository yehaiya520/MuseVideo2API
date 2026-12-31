"""Browser comparison of native bubble spans, order, choices and late revisions."""
from pathlib import Path
import sys
import tempfile
from continuation_test import synth
from types import SimpleNamespace
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import reply_stream as rs
import reply_widgets as rw

def user(text):return f'<div data-message-author-role="user">{text}</div>'
def reply(text):return f'<div data-message-author-role="assistant">{text}</div>'
def markup():
    return (user('对照')+reply('<p>🎉一次 一次 <strong style="font-weight:600">一次</strong> <em>斜体</em>。</p>'
        '<p>保留 **原样** 和 \x60符号\x60，<a href="https://example.org/a">链接</a><a href="javascript:alert(2)">危险</a></p>')
        +'<div data-testid="hatch-chat-attachment-presentation-video"><video src="/1.mp4"></video></div>'
        +reply('<p>一次</p><ol start="3"><li>标题</li><li><code>abc.doc</code></li></ol><blockquote>引用</blockquote>')
        +'<div data-testid="hatch-chat-attachment-presentation-video"><video src="/1.mp4"></video></div>'
        +reply('<pre><code>&lt;img onerror=attack&gt;\n  a = 1</code></pre>'))
def test_open_stream(browser,live):
    p=browser.new_page(viewport=dict(width=1180,height=850))
    p.set_default_timeout(5000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    def serve(route):
        path=urlsplit(route.request.url).path
        if path.startswith('/studio/'):
            file=root/'public'/(path.split('/')[-1] or 'index.html')
            if file.is_file():return route.fulfill(path=str(file))
        return route.fulfill(json=dict(media=[],tasks=[],accounts=[],paths={},config={}))
    p.route('**/*',serve)
    p.add_init_script(r"""
        const real=window.fetch;
        window.sends=[];
        window.fetch=(url,opts)=>{
          const path=new URL(url,location.href).pathname;
          if(path==='/studio-chat/turn'){
            const body=new ReadableStream({start(c){
              const put=t=>c.enqueue(new TextEncoder().encode('data: '+t+'\n\n'));
              window.pushReply=a=>put(JSON.stringify({choices:[{delta:a}]}));
              window.doneReply=()=>{put('[DONE]');c.close()}
            }});
            return Promise.resolve(new Response(body,{headers:{'Content-Type':'text/event-stream'}}))
          }
          if(path.endsWith('/continue')){
            window.sends.push([path,JSON.parse(opts.body)]);
            return Promise.resolve(Response.json({ok:true}))
          }
          return real(url,opts)
        }
    """)
    p.goto('http://127.0.0.1:18610/studio/')
    p.click('[data-t=chat]')
    p.wait_for_selector('.mc [data-act=send]:enabled')
    p.fill('.mc textarea','先发')
    p.press('.mc textarea','Enter')
    p.wait_for_function("typeof window.pushReply==='function'")
    p.evaluate("pushReply({content:'任务',mv_activity:{account:'demo',channel:'live'}})")
    p.wait_for_selector('.mc-row:not(.mine) .mc-text')
    info=dict(layout=live['layout'],bubbles=live['texts'],account='demo')
    p.evaluate("a=>pushReply({mv_activity:a})",info)
    p.wait_for_selector('.mc-choices button')
    assert p.locator('.mc-native-item').count()==6
    assert p.locator('.mc-native code').inner_text()=='id-7'
    assert p.locator('.mc-native .mc-choices button').last.is_disabled()
    p.fill('.mc textarea','未提交的草稿')
    p.locator('.mc-native .mc-choices button').first.press('Enter')
    p.wait_for_function('sends.length===1')
    p.evaluate("a=>pushReply({mv_activity:a})",info)
    p.wait_for_selector('.mc-native .mc-choices button[aria-pressed=true]:disabled')
    assert p.locator('.mc textarea').input_value()=='未提交的草稿'
    path,msg=p.evaluate('sends[0]')
    assert path=='/studio-chat/live/continue' and msg['text']=='甲' and 'files' not in msg
    p.evaluate("doneReply()")
    p.wait_for_selector('.mc-row:last-child .mc-actions')
    assert p.locator('.mc-native .mc-choices').count()==1
    assert p.evaluate("sends.length")==1 and not errors,errors
    p.close()


def test(pw):
    browser=pw.chromium.launch(channel='msedge',headless=True)
    page=browser.new_page()
    class Page:
        def js(self,s,**kwargs):return page.evaluate(s)
    owner=SimpleNamespace(page=Page(),current_acc_id='demo')
    # Exercise a real browser blob larger than the legacy 24 MiB
    # batch. The named poster is the only playback action we can activate.
    with tempfile.TemporaryDirectory() as folder:
        page.route('https://local.test/**',lambda r:r.fulfill(body='<html></html>',content_type='text/html'))
        page.goto('https://local.test/')
        page.set_content("""<div role=dialog><h1>素材任务</h1><div style="display:flex">
           <div><button class="items-start" aria-selected="true">生成视频</button></div>
           <section style="width:500px"><h2>生成视频</h2><p>文件 <code>take.mp4</code></p>
           <button class="hatch-chat-groupable-bubble" aria-label="播放视频other.mp4"><img></button>
           <button class="hatch-chat-groupable-bubble" aria-label="播放视频take.mp4"><img></button></section></div></div>""")
        page.evaluate("""()=>{
          window.hits=[];
          document.querySelectorAll('section button').forEach((b,i)=>b.onclick=()=>{
            hits.push(i);
            const v=document.createElement('video');
            v.src=URL.createObjectURL(new Blob(['0000ftyp',new Uint8Array(25*1024*1024)],{type:'video/mp4'}));
            b.replaceWith(v)
          })
        }""")
        monitor=rw.Monitor(SimpleNamespace(page=Page(),cfg=SimpleNamespace(media_dir=folder)),'素材任务')
        monitor.open=True
        monitor.last={'title':'素材任务'}
        for i in range(18):
            monitor.sample(final=True)
            if monitor.details.get(0,{}).get('assets'):break
        assert page.evaluate('hits')==[1]
        clip=monitor.details[0]['assets'][0]
        assert clip['kind']=='video' and clip['bytes']==25*1024*1024+8
        assert 'blob:' not in str(monitor.details)
        assert (Path(folder)/'task-previews'/clip['url'].split('/')[-1]).stat().st_size==clip['bytes']
        page.goto('about:blank')
    page.set_content(markup())
    snap=rs.reply_snapshot(owner.page,['对照'])
    assert 'layout' in snap,snap
    assert snap['layout']['order']==[['text',0],['video',0],['text',1],['video',0],['text',2]]
    # A slower first video may be downloaded after the second. Card
    # positions must follow the source DOM, including intentional repeats.
    cards=[dict(src='/a.mp4',poster=''),dict(src='/b.mp4',poster='')]
    out=rs.TurnVideos(cards[::-1])
    sequence=[['text',0],['video',0],['video',1],['video',0]]
    sample=dict(layout=dict(order=sequence),videoKeys=cards)
    assert out.layout(sample)['order']==[['text',0],['video',1],['video',0],['video',1]]
    assert '/a.mp4' not in str(out.layout(sample))
    assert rs.TurnVideos(cards[1:]).layout(sample)['order']==[['text',0],['video',-1],['video',0],['video',-1]]
    assert sample['layout']['order'][1]==['video',0]
    text=snap['texts']
    assert len(text)==3 and 'javascript:' not in str(snap)
    turn=SimpleNamespace(key='对照',posted=[],engine=owner,channel=SimpleNamespace(hashes=set()),monitor=rw.Monitor(owner,'对照'))
    listener=rs.Inbox(turn,snap,None)
    page.evaluate("document.querySelector('strong').outerHTML='一次'")
    from unittest.mock import patch
    with patch.object(rs,'chat_cards',return_value=[]):
        listener.sample()
        listener.sample()
    assert listener.revision==1 and 'layout' in listener.update and 'bubbles' not in listener.update
    assert listener.update['layout']!=snap['layout']
    page.set_content(user('对照')+reply('A<button aria-disabled="false">方案一</button><button aria-disabled="false">方案二</button>')+reply('其他'))
    question=rs.reply_snapshot(owner.page,['对照'])
    assert question['texts']==['A','其他'] and question['layout']['choices']==[0]
    # Later user sends must not evict earlier options. Keep equal choices
    # distinct and ignore hidden/tool controls. Render before the stream ends.
    choices='<div data-copy-exclude><button>甲</button><button aria-disabled="true">乙</button></div>'
    prose='<p>任务 <code>id-7</code></p><ol>'+''.join(f'<li><strong>第{i}项</strong> 内容</li>' for i in range(6))+'</ol>'
    page.set_content(user('先发')+reply(prose+choices+'<button hidden>隐藏</button>')+user('再发')+
                     reply('补充'+choices))
    sample=rs.reply_snapshot(owner.page,['先发','再发'])
    assert sample['layout']['controls']==[dict(target=i,options=['甲','乙'],disabled=[False,True]) for i in range(2)]
    assert sample['layout']['choices']==[0,1]
    assert all('甲' not in t and '乙' not in t for t in sample['texts'])
    assert sum(m[2]=='item' for m in sample['layout']['styles'][0])==6
    page.set_content(user('先发')+reply(prose+choices))
    live=rs.reply_snapshot(owner.page,['先发'])
    test_open_stream(browser,live)

    assert not rs.reply_snapshot(owner.page,['别人的内容'])
    page.set_content(user('对照')+
        '<a data-message-author-role="assistant" href="https://example.org"><div aria-hidden="true">EX</div>'
        '<p style="font-weight:600">示例网站</p><p>example.org</p></a>'+
        reply('<p>套餐提示</p><button data-pel-click="text_with_button_click" aria-disabled="false">升级</button>'))
    linked=rs.reply_snapshot(owner.page,['对照'])
    assert linked['layout']['cards'][0]['href']=='https://example.org/'
    assert linked['layout']['cards'][1]['labels']==['升级']
    assert not linked['layout']['choices']
    assert not any(w['kind']=='choices' for w in page.evaluate(rw.scope(rw.INSPECT,['对照'])))
    assert 'question' not in rs.ordered_receipts(owner.page,['对照'])[0]
    page.set_content(user('对照')+reply('<p>普通</p><p style="font-weight:600">普通</p>')+reply('普通'))
    weights=rs.reply_snapshot(owner.page,['对照'])
    assert weights['layout']['styles'][0] and not weights['layout']['styles'][1]
    with tempfile.TemporaryDirectory() as tmp:
        clip=synth(Path(tmp)/"a.mp4",size="320x240",seconds=2).read_bytes()
    errors=[]
    p=browser.new_page(viewport=dict(width=1180,height=860))
    p.on('pageerror',lambda e:errors.append(str(e)))
    def serve(route):
        request=route.request
        path=urlsplit(request.url).path
        if path.startswith('/studio/'):
            f=root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():return route.fulfill(path=str(f))
        if path=='/v1/media/a.mp4':return route.fulfill(content_type='video/mp4',body=clip)
        if path=='/studio-chat/turn':
            import json
            info=dict(account='demo',closed=True,video={'url':'/v1/media/a.mp4'},layout=snap['layout'],bubbles=text)
            return route.fulfill(json={'choices':[{'message':{'content':'\n\n'.join(text),'mv_activity':info}}]})
        return route.fulfill(json=dict(media=[],tasks=[],accounts=[],paths={},config={}))
    p.route('**/*',serve)
    p.goto('http://127.0.0.1:18610/studio/')
    p.click('[data-t=chat]')
    p.wait_for_selector('.mc [data-act=send]:enabled')
    p.fill('.mc textarea','对照')
    p.press('.mc textarea','Enter')
    for width in (1180,410):
        row=p.locator('.mc-row:last-child .mc-body')
        expect(row.locator('.mc-rich')).to_have_count(3)
        assert row.locator('.mc-rich').all_inner_texts()==text,(row.locator('.mc-rich').all_inner_texts(),text)
        gap=row.locator('.mc-native').first.evaluate('''e=>{
            const r=document.createRange();r.selectNodeContents(e);
            const top=e.getBoundingClientRect().top;
            const lines=[...r.getClientRects()].filter(v=>v.width>2&&v.height>10);
            return Math.round(lines.at(-1).top-lines[0].top)
        }''')
        if width==1180:assert 29<=gap<=31,gap
        assert row.locator('.mc-rich strong').all_inner_texts()==['一次']
        assert row.locator('strong').evaluate("s=>[s.previousSibling.textContent,getComputedStyle(s).fontWeight]")==['🎉一次 一次 ','600']
        expect(row.locator('em')).to_have_text('斜体')
        assert row.locator('.mc-rich a').count()==1
        assert row.locator('a').first.get_attribute('href')=='https://example.org/a'
        assert not row.locator('img').count()
        assert row.locator('.mc-native-item').evaluate_all("els=>els.map(e=>e.dataset.marker)")==['3.','4.']
        print(width,row.evaluate('e=>[...e.children].map(c=>[c.tagName,c.className])'))
        assert row.locator('video,.mc-rich').evaluate_all("els=>els.map(e=>e.tagName)")==['DIV','VIDEO','DIV','VIDEO','DIV']
        assert row.evaluate('el=>el.scrollWidth<=el.clientWidth+2')
        if width==1180:
            p.set_viewport_size(dict(width=410,height=800))
            p.reload()
            if not p.locator('.mc').is_visible():p.locator('[data-t=chat]').evaluate('e=>e.click()')
    # A follow-up can appear after a partial reply and before a later
    # delivery. Preserve its transport identity on reload, not its caption.
    page.set_content(user('对照')+reply('正在准备')+user('继续')+reply('已送达'))
    nested=rs.reply_snapshot(owner.page,['对照','继续'])
    projected=rs.TurnVideos().layout(nested,['mid'])
    assert projected['order']==[['text',0],['follow','mid'],['text',1]]
    p.evaluate("""async data=>{
        const db=await new Promise(ok=>{let q=indexedDB.open('mv-main-conversation',1);q.onsuccess=()=>ok(q.result)});
        let tx=db.transaction('turns','readwrite');
        tx.objectStore('turns').put({time:100,prompt:'对照',account:'demo',kind:'chat',replyFormat:3,
          answer:'正在准备\\n\\n已送达',layout:data,bubbles:['正在准备','已送达'],attachments:[],
          followups:[{text:'继续',state:'sent',id:'mid',account:'demo'}],moods:[{id:'mid',text:'❤️'}]});
        await new Promise(ok=>tx.oncomplete=ok);db.close()
    }""",projected)
    p.reload()
    if not p.locator('.mc').is_visible():p.locator('[data-t=chat]').evaluate('e=>e.click()')
    expect(p.locator('#turn-100-0 .mc-follow .mc-mood')).to_have_text('❤️',timeout=2000)
    expect(p.locator('.mc-follow')).to_have_count(1)
    assert p.locator('#turn-100-0 .mc-body > :is(.mc-native,.mc-follow)').all_text_contents()==['正在准备','继续❤️','已送达']
    p.evaluate("""async data=>{
        const db=await new Promise(ok=>{let q=indexedDB.open('mv-main-conversation',1);q.onsuccess=()=>ok(q.result)});
        let tx=db.transaction('turns','readwrite');
        tx.objectStore('turns').put({time:200,prompt:'卡片',kind:'chat',replyFormat:3,account:'demo',
          answer:data.texts.join('\\n\\n'),bubbles:data.texts,layout:data.layout,attachments:[]});
        await new Promise(ok=>tx.oncomplete=ok);db.close()
    }""",linked)
    p.reload()
    if not p.locator('.mc').is_visible():p.locator('[data-t=chat]').evaluate('e=>e.click()')
    card=p.locator('#turn-200-0 .mc-site-card')
    expect(card).to_have_attribute('href','https://example.org/',timeout=2000)
    expect(card).to_have_attribute('rel','noopener noreferrer')
    assert card.inner_text()==linked['texts'][0],(card.inner_text(),linked['texts'])
    assert card.evaluate('e=>e.offsetHeight===64&&e.scrollWidth<=e.clientWidth+1')
    expect(p.locator('#turn-200-0 .mc-site-action')).to_have_text('升级')
    assert not p.locator('#turn-200-0 .mc-choices').count()
    assert not errors,errors
    browser.close()
    print('PASS native visual semantics, exact text, safe links, order, late formatting and reload')

with sync_playwright() as pw:test(pw)
