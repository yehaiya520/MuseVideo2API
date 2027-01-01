"""Exercise real pointer events and capture outgoing originals without contacting Muse."""
import base64
from pathlib import Path
import sys
import tempfile
import time
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from continuation_test import synth


def run(root, clip, live=False):
    errors, posts = [], []
    def route(r):
        path = urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f = root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                if live:return r.continue_()
                return r.fulfill(path=str(f))
        if path.endswith('/capabilities'):return r.fulfill(json=dict(original_files=True))
        if path=='/studio-chat/main':
            assert r.request.post_data_json==dict(account='demo',cursor=None,manual=False)
            return r.fulfill(status=409,json={})
        if r.request.method=='POST':posts.append((path,r.request.post_data_json))
        r.fulfill(json=dict(tasks=[], accounts=[], config={}, paths={}, media=[], ok=True))

    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge' if live else 'chrome',headless=True)
        p=browser.new_page(viewport=dict(width=1220,height=770))
        p.route('**/*',route)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.set_default_timeout(5000)
        p.add_init_script(r"""
          const orig=window.fetch;
          window.fetch=(url,opts)=>{
            if(!String(url).endsWith('/studio-chat/turn'))return orig(url,opts);
            window.sent=JSON.parse(opts.body);
            if(window.rejection){
              const {source,message}=window.rejection;
              const delta={mv_activity:{account:'demo',not_sent:true,closed:true,attachment_source:source},content:''};
              const events=[{choices:[{delta}]},{error:{message}}];
              return Promise.resolve(new Response(events.map(e=>'data: '+JSON.stringify(e)+'\n\n').join(''),
                {headers:{'content-type':'text/event-stream'}}))
            }
            return Promise.resolve(new Response(new ReadableStream({start(c){
              const delta={mv_activity:{account:'demo',channel:'stream'},content:'收到'};
              c.enqueue(new TextEncoder().encode('data: '+JSON.stringify({choices:[{delta}]})+'\n\n'));
              window.end=()=>{c.enqueue(new TextEncoder().encode('data: [DONE]\n\n'));c.close()}
            }}),{headers:{'content-type':'text/event-stream'}}))
          }
        """)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc [data-act=send]:enabled')
        tray=p.locator('.mc-strip')
        chips=tray.locator(':scope > div')
        files=p.locator('.mc input[type=file]')
        dialog=p.locator('.mc-attachment-preview[open]')
        img=dict(name='A.png',mimeType='image/png',buffer=(root/'public/nailong.png').read_bytes())
        movie=dict(name='B.mp4',mimeType='video/mp4',buffer=clip.read_bytes())
        notes=dict(name='C.txt',mimeType='text/plain',buffer=b'first')
        sound=dict(name='D.wav',mimeType='audio/wav',buffer=b'RIFF')
        twin=dict(notes,buffer=b'second')
        def order(*expected):
            assert not errors and not dialog.count(),errors
            assert chips.evaluate_all('cs=>cs.map(c=>c.title)')==[x['name'] for x in expected]
        def point(i):
            b=chips.nth(i).locator(':scope > :first-child').bounding_box()
            return b['x']+b['width']/2,b['y']+b['height']/2
        def drag(i,j,cancel=False):
            start,end=point(i),point(j)
            p.mouse.move(*start)
            p.mouse.down()
            p.mouse.move(*end,steps=8)
            if cancel:p.keyboard.press('Escape')
            p.mouse.up()
            p.wait_for_timeout(50)
        def wait_until(expression):
            # Playwright wait_for_function uses eval, blocked by desktop CSP.
            deadline = time.monotonic() + 5
            while not p.evaluate(expression):
                if time.monotonic() > deadline:
                    raise AssertionError(expression)
                p.wait_for_timeout(40)
        def verify(payload,expected):
            assert [(a['name'],base64.b64decode(a['data'].split(',')[1])) for a in payload['files']]==[
                (f['name'],f['buffer']) for f in expected]
        # An actual native rejection and a local preflight failure both
        # preserve the draft for re-edit. Neither is assistant Markdown.
        for source,message in [('muse','图片太大，无法附加。请试试较小的副本。'),('local','输入框附件发生变化。')]:
            p.evaluate('v=>window.rejection=v',dict(source=source,message=message))
            if source=='muse':
                p.fill('.mc textarea','保留原文')
                files.set_input_files([movie,img,img])
            p.locator('.mc [data-act=send]').click()
            expected=message if source=='muse' else '工作台 · 消息未发送。'+message
            row=p.locator('.mc-row[id$="-0"]').last
            expect(row.locator('.mc-hint[role=status]')).to_have_text(expected)
            assert not row.locator('.mc-text').count()
            verify(p.evaluate('window.sent'),[movie,img,img])
            row.get_by_text('重新编辑',exact=True).click()
            order(movie,img,img)
            assert p.input_value('.mc textarea')=='保留原文'
        for _ in range(3):chips.first.locator('button[aria-label^="移除"]').click()
        p.evaluate('delete window.rejection;delete window.sent')
        p.fill('.mc textarea','原样发送')
        files.set_input_files([img,movie,notes,sound])
        order(img,movie,notes,sound)
        # Dragging back to the same slot, leaving the tray, losing focus
        # and dragging from the remove button must not activate either action.
        for case in ('return','outside','blur','remove','right'):
            x,y=point(0)
            if case=='remove':
                b=chips.first.get_by_role('button',name='移除 A.png').bounding_box()
                x,y=b['x']+b['width']/2,b['y']+b['height']/2
            mouse='right' if case=='right' else 'left'
            p.mouse.move(x,y);p.mouse.down(button=mouse)
            p.mouse.move(*point(2),steps=5)
            if case=='blur':p.evaluate("window.dispatchEvent(new Event('blur'))")
            if case=='outside':p.mouse.move(x+125,y-110)
            if case=='return':p.mouse.move(x,y)
            p.mouse.up(button=mouse)
            p.wait_for_timeout(30)
            assert not tray.locator('.moving').count()
            order(img,movie,notes,sound)
        drag(0,2)
        order(movie,notes,img,sound)
        drag(0,3)
        order(notes,img,sound,movie)
        drag(3,0,True)
        order(notes,img,sound,movie)
        # A short mouse wobble is a click. Playback must still work after moving.
        x,y=point(1)
        p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+3,y+1);p.mouse.up()
        dialog.locator('img').wait_for()
        p.keyboard.press('Escape')
        p.mouse.click(*point(3))
        wait_until("document.querySelector('.mc-attachment-preview video')?.currentTime>0")
        p.keyboard.press('Escape')
        drag(2,0)
        order(sound,notes,img,movie)
        drag(1,3)
        order(sound,img,movie,notes)
        chips.nth(2).locator('.mc-thumb').press('Alt+ArrowLeft')
        order(sound,movie,img,notes)
        chips.first.get_by_role('button',name='移除 D.wav').click()
        order(movie,img,notes)
        files.set_input_files([twin])
        drag(3,1)
        order(movie,twin,img,notes)
        p.wait_for_timeout(200)
        p.reload()
        expect(chips).to_have_count(4)
        order(movie,twin,img,notes)
        assert p.input_value('.mc textarea')=='原样发送' and not posts and not p.evaluate('!!window.sent')
        p.locator('.mc [data-act=send]').click()
        wait_until('!!window.sent')
        verify(p.evaluate('window.sent'),[movie,twin,img,notes])
        files.set_input_files([sound,img])
        drag(0,1)
        order(img,sound)
        with p.expect_response(lambda r:r.url.endswith('/append-files')):
            p.locator('.mc [data-act=send]').click()
        assert len(posts)==1 and posts[0][0].endswith('/append-files')
        verify(posts[0][1],[img,sound])
        p.evaluate('window.end()')
        p.wait_for_selector('.mc-row:last-child[id$="-0"]')
        p.set_viewport_size(dict(width=390,height=750))
        p.evaluate("document.documentElement.dataset.theme='dark'")
        many=[dict(notes,name=f'{i}-文件.txt') for i in range(10)]
        files.set_input_files(many)
        tray.evaluate('e=>e.scrollLeft=0')
        b=tray.bounding_box()
        p.mouse.move(*point(0));p.mouse.down()
        p.mouse.move(b['x']+b['width']-2,b['y']+20,steps=5)
        wait_until("(()=>{const e=document.querySelector('.mc-strip');return e.scrollLeft>0&&e.scrollLeft+e.clientWidth>=e.scrollWidth-1})()")
        p.mouse.up()
        order(*many[1:],many[0])
        p.mouse.move(*point(9));p.mouse.down()
        p.mouse.move(b['x']+2,b['y']+20,steps=6)
        wait_until("document.querySelector('.mc-strip').scrollLeft===0")
        p.mouse.up()
        order(*many)
        assert not errors and len(posts)==1
        browser.close()
        print('PASS mixed drag order, cancel, click/play, keyboard, remove, reload, duplicate names, send, follow-up, edge scroll')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(__file__).resolve().parents[1],synth(Path(tmp)/'movie.mp4',size='160x160',seconds=1),'--live' in sys.argv)
