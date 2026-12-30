"""Exercise local chat attachments without uploading files or submitting jobs."""
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


def run(root, clip=None, capture=None):
    errors, posts = [], []

    def route(r):
        path = urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f = root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return r.fulfill(path=str(f))
        if r.request.method == 'POST':
            posts.append(path)
        r.fulfill(json=dict(tasks=[], accounts=[], config={}, paths={}, media=[]))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        p = browser.new_page(viewport=dict(width=1220, height=760))
        p.route('**/*', route)
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.set_default_timeout(5000)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc [data-act=send]:enabled')
        p.fill('.mc textarea', '保留当前草稿')
        files = p.locator('.mc input[type=file]')
        files.set_input_files(str(root/'public'/'nailong.png'))
        if clip:
            files.set_input_files(str(clip))
        else:
            # Create a playable local fixture in Chrome, without ffmpeg.
            files.evaluate("""async input=>{
                const c=document.createElement('canvas'), ctx=c.getContext('2d');
                const stream=c.captureStream(12), rec=new MediaRecorder(stream);
                const parts=[]; rec.ondataavailable=e=>parts.push(e.data);
                const done=new Promise(resolve=>rec.onstop=resolve);
                rec.start();
                for(let i=0;i<10;i++){
                    ctx.fillStyle=i%2?'navy':'teal';ctx.fillRect(0,0,300,150);
                    await new Promise(resolve=>setTimeout(resolve,100))
                }
                rec.stop();await done;stream.getTracks().forEach(t=>t.stop());
                const dt=new DataTransfer();
                dt.items.add(new File(parts,'test.webm',{type:'video/webm'}));
                input.files=dt.files;input.dispatchEvent(new Event('change'))
            }""")
        cards = p.locator('.mc-strip .mc-thumb')
        dialog = p.locator('.mc-attachment-preview[open]')
        assert cards.count()==2 and cards.first.locator('.mc-play-mark').count()==0
        assert cards.last.locator('.mc-play-mark').is_visible()
        p.wait_for_function("document.querySelector('.mc-strip video').readyState>=2")
        assert cards.evaluate_all('bs=>bs.every(b=>b.clientWidth===48 && b.clientHeight===48)')
        if capture:
            p.locator('.mc-box').screenshot(path=str(capture/'tray.png'))
        for width,height in [(1220,760),(390,740)]:
            p.set_viewport_size(dict(width=width,height=height))
            cards.first.click()
            if capture:
                dialog.screenshot(path=str(capture/f'image-{width}.png'))
            dialog.get_by_text('原尺寸').click()
            assert dialog.locator('img').evaluate('i=>i.clientWidth===i.naturalWidth && i.naturalWidth===1254')
            dialog.get_by_text('适应窗口').click()
            assert dialog.locator('img').evaluate('i=>i.clientWidth<=innerWidth && i.clientHeight<=innerHeight')
            p.keyboard.press('Escape')
            assert not dialog.count()
            cards.last.click()
            player = dialog.locator('video')
            p.wait_for_function("document.querySelector('.mc-attachment-preview video')?.currentTime>0.05")
            assert player.evaluate('v=>v.controls && !v.paused')
            player.evaluate('v=>v.pause()')
            assert dialog.is_visible()
            assert dialog.evaluate('d=>d.offsetWidth<=innerWidth && d.offsetHeight<=innerHeight')
            if capture:
                dialog.screenshot(path=str(capture/f'video-{width}.png'))
            playing = player.element_handle()
            playing.evaluate('v=>v.play()')
            dialog.get_by_role('button',name='关闭预览').click()
            p.wait_for_selector('.mc-attachment-preview',state='detached')
            assert playing.evaluate('v=>v.paused')
            assert cards.count()==2 and p.input_value('.mc textarea')=='保留当前草稿'
        # Reuse the saved attachment as a prior turn to exercise quoted videos.
        p.evaluate("""async ()=>{
            const db=await new Promise(resolve=>{
                const req=indexedDB.open('mv-main-conversation');
                req.onsuccess=()=>resolve(req.result)
            });
            const tx=db.transaction('turns','readwrite'), store=tx.objectStore('turns');
            const req=store.get('draft:'+sessionStorage['mv.chat.tab']);
            req.onsuccess=()=>store.put({time:Date.now(),prompt:'历史视频',kind:'chat',
                answer:'收到',attachments:[req.result.refs[1]]});
            await new Promise(resolve=>tx.oncomplete=resolve);
            db.close()
        }""")
        p.reload()
        cards.last.wait_for()
        cards.first.press('Enter')
        dialog.wait_for()
        p.mouse.click(2,2)
        assert not dialog.count()
        p.locator('.mc-strip [aria-label^="移除"]').first.click()
        assert cards.count()==1 and cards.locator('video').count()==1
        cards.first.press('Space')
        dialog.locator('video').wait_for()
        p.keyboard.press('Escape')
        p.locator('.mc-strip [aria-label^="移除"]').click()
        assert not dialog.count() and not cards.count()
        p.locator('.mc-row.mine').get_by_role('button',name='回复',exact=True).click()
        p.locator('.mc-quote .mc-thumb').click()
        p.wait_for_function("document.querySelector('.mc-attachment-preview video')?.currentTime>0.05")
        p.keyboard.press('Escape')
        p.get_by_role('button',name='取消引用',exact=True).click()
        assert not p.is_visible('.mc-quote')
        files.set_input_files(dict(name='bad.png',mimeType='image/png',buffer=b'bad'))
        cards.first.click()
        dialog.get_by_text('图片无法显示',exact=False).wait_for()
        p.keyboard.press('Escape')
        assert p.input_value('.mc textarea')=='保留当前草稿'
        assert not errors and not posts,(errors,posts)
        browser.close()
        print('OK chat attachment preview', root, clip or 'WebM')


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1],
        Path(sys.argv[2]) if len(sys.argv)>2 else None,
        Path(sys.argv[3]) if len(sys.argv)>3 else None)
