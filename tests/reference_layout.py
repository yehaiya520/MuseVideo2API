"""Render sent references with real Files and browser codecs. No Muse requests."""
import base64
import io
from pathlib import Path
import sys
import wave
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def run(browser, clip, touch=False):
    errors, follows, posts = [], [], []
    page = browser.new_page(viewport=dict(width=1550, height=950), has_touch=touch)
    page.set_default_timeout(6000)
    page.on('pageerror', lambda e: errors.append(str(e)))

    def serve(route):
        req = route.request
        path = urlsplit(req.url).path
        if path.startswith('/studio/'):
            f = ROOT/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return route.fulfill(path=str(f))
        if path == '/studio-chat/capabilities':
            return route.fulfill(json=dict(original_files=True))
        if path.endswith('/append-files'):
            follows.append(req.post_data_json)
            return route.fulfill(json={'ok': True})
        if path == '/studio-chat/turn':
            posts.append(path)
        route.fulfill(json=dict(media=[], tasks=[], accounts=[], paths={}, config={}))

    page.route('**/*', serve)
    page.add_init_script(r"""
      const fetchOriginal=window.fetch;
      window.fetch=(url,opts)=>{
        if(!String(url).endsWith('/studio-chat/turn'))return fetchOriginal(url,opts);
        window.posted=JSON.parse(opts.body);
        return Promise.resolve(new Response(new ReadableStream({start(c){
          window.emit=delta=>c.enqueue(new TextEncoder().encode('data: '+
            (delta?JSON.stringify({choices:[{delta}]}):'[DONE]')+'\n\n'))
        }}),{headers:{'content-type':'text/event-stream'}}))
      }
    """)
    page.goto('http://127.0.0.1:18610/studio/')
    page.click('[data-t=chat]')
    page.wait_for_selector('.mc [data-act=send]:enabled')

    def picture(w,h,color):
        data = page.evaluate("""([w,h,color])=>{
          const c=document.createElement('canvas');c.width=w;c.height=h;
          const g=c.getContext('2d');g.fillStyle=color;g.fillRect(0,0,w,h);
          return c.toDataURL().split(',')[1]
        }""", [w,h,color])
        return dict(name='same.png', mimeType='image/png', buffer=base64.b64decode(data))

    a, b, c = picture(360,640,'coral'), picture(400,600,'green'), picture(360,640,'blue')
    wide = picture(800,400,'indigo')
    movie = dict(name='clip.mp4', mimeType='video/mp4', buffer=clip.read_bytes())
    text = dict(name='script.txt', mimeType='text/plain', buffer=b'original script')
    audio = io.BytesIO()
    with wave.open(audio, 'wb') as w:
        w.setparams((1, 2, 8000, 0, 'NONE', ''))
        w.writeframes(bytes(16000))
    sound = dict(name='sound.wav', mimeType='audio/wav', buffer=audio.getvalue())
    original = [movie,a,b,c]
    mixed = [wide,sound,a,movie,b,text,c,movie,a,movie]

    def send(files, title):
        page.set_input_files('.mc input[type=file]', files)
        page.fill('.mc textarea', title)
        page.press('.mc textarea', 'Enter')

    def verify_payload(request, files):
        assert [x['name'] for x in request['files']] == [x['name'] for x in files]
        for x, raw in zip(request['files'],files):
            assert base64.b64decode(x['data'].split(',')[1]) == raw['buffer']

    def dimensions(gallery):
        return gallery.evaluate("""g=>{
          const rect=e=>e.getBoundingClientRect();
          const rows=[...g.children], bounds=rect(g), msg=rect(g.nextElementSibling);
          const details=rows.map(r=>[...r.querySelectorAll('.mc-ref-item')].map(i=>{
            const b=rect(i), v=i.querySelector('img,video');
            if(b.left<bounds.left-1||b.right>bounds.right+1||i.scrollWidth>b.width+1||!b.height)
              throw Error('reference overflow '+i.ariaLabel);
            if(v?.tagName==='IMG'&&Math.abs(v.width/v.height-v.naturalWidth/v.naturalHeight)>.03)
              throw Error('stretched image');
            return [Math.round(b.width),Math.round(b.height)]
          }));
          if(rows.some((r,i)=>i&&rect(r).top-rect(rows[i-1]).bottom<3.99)
            ||msg.top<bounds.bottom+3.99||Math.abs(msg.right-bounds.right)>1)
            throw Error('misaligned rows or prompt');
          return details
        }""")

    def ready(gallery):
        gallery.scroll_into_view_if_needed()
        expect(gallery.locator('img').first).to_be_visible()
        gallery.evaluate("""g=>Promise.all([...g.querySelectorAll('img')].map(i=>i.decode()))""")

    if touch:
        page.set_viewport_size(dict(width=390,height=950))
        send(mixed,'检查触屏操作')
        page.wait_for_function('!!window.emit')
        verify_payload(page.evaluate('window.posted'), mixed)
        if page.is_visible('.mc-side'):
            page.click('.mc-side-close')
        group = page.locator('.mc-row.mine .mc-refs')
        ready(group)
        assert [len(row) for row in dimensions(group)] == [3,2,2,1,2]
        expect(group.locator('audio')).to_have_js_property('controls',True)
        group.locator('.mc-ref-row.video .mc-thumb').last.tap()
        page.locator('.mc-attachment-preview [aria-label="关闭预览"]').tap()
        group.get_by_role('button',name='素材 3 操作').tap()
        group.locator(':popover-open').get_by_text('修改',exact=True).tap()
        assert page.input_value('#mcMode') == 'image'
        expect(page.locator('.mc-quote img')).to_have_js_property('naturalWidth',360)
        assert not errors and not posts, (errors,posts)
        page.close()
        return

    send(original,'三图和一段视频')
    page.wait_for_function('!!window.emit')
    verify_payload(page.evaluate('window.posted'), original)
    page.evaluate("""()=>{emit({mv_activity:{account:'demo',channel:'stream'}});emit({content:'收到'})}""")
    primary = page.locator('.mc-row.mine .mc-body > .mc-refs').first
    ready(primary)
    expected = [[[96,170],[113,170],[96,170]],[[220,140]]]
    assert dimensions(primary) == expected, dimensions(primary)
    assert primary.evaluate("""g=>{
      const message=g.nextElementSibling.getBoundingClientRect();
      return [...g.querySelectorAll('img,video')].map(el=>{
        const r=el.getBoundingClientRect();
        return [Math.round(r.left-message.right),Math.round(r.top-message.top),getComputedStyle(el).objectFit]
      })
    }""") == [[-518,-318,'contain'],[-344,-318,'contain'],[-170,-318,'contain'],[-220,-144,'cover']]
    with page.expect_response(lambda r:r.url.endswith('/append-files')):
        send(mixed,'补充参考材料')
    verify_payload(follows[0],mixed)
    page.evaluate(r"""id=>{
      emit({mv_activity:{account:'demo',ack:{id,state:'sent'}}});
      emit({content:'\n\n补充收到'});emit()
    }""", follows[0]['id'])
    page.wait_for_function("document.querySelector('.mc-row:last-child')?.id.endsWith('-0')")
    follow = page.locator('.mc-follow .mc-refs')
    ready(follow)
    assert [len(row) for row in dimensions(follow)] == [3,2,2,1,2]
    page.reload()
    page.wait_for_selector('.mc [data-act=send]:enabled')
    ready(primary)
    ready(follow)
    assert dimensions(primary) == expected
    assert follow.locator('.mc-ref-item').count() == 10
    expect(follow.locator('audio')).to_have_js_property('controls',True)
    expect(follow.locator('.mc-file')).to_contain_text('original script')
    assert primary.locator('.mc-ref-item').evaluate_all("els=>els.map(e=>e.ariaLabel)") == [
        '素材 2 · same.png','素材 3 · same.png','素材 4 · same.png','素材 1 · clip.mp4']
    for theme in ('light','dark'):
        page.evaluate("v=>document.documentElement.dataset.theme=v",theme)
        for width in (320,390,900,1220,1550):
            page.set_viewport_size(dict(width=width,height=950))
            dimensions(primary)
            dimensions(follow)
            assert page.evaluate("document.body.scrollWidth<=innerWidth && document.querySelector('.mc-feed').scrollWidth<=document.querySelector('.mc-feed').clientWidth+1")
    if not page.is_visible('.mc-side'):
        page.click('.mc-avatar')
    page.wait_for_selector('.mc-side')
    dimensions(primary)
    dimensions(follow)
    page.click('.mc-side-close')
    primary.locator('img').nth(1).locator('..').click()
    preview = page.locator('.mc-attachment-preview')
    expect(preview.locator('img')).to_have_js_property('naturalWidth',400)
    preview.get_by_text('原尺寸').click()
    expect(preview.locator('.mc-attachment-stage')).to_have_class('mc-attachment-stage actual')
    page.keyboard.press('Escape')
    target = primary.get_by_role('group',name='素材 3 · same.png')
    target.locator('.mc-ref-more').focus()
    page.keyboard.press('Enter')
    with page.expect_download() as info:
        target.get_by_text('下载',exact=True).click()
    assert info.value.path().read_bytes() == b['buffer']
    target.hover()
    target.locator('.mc-ref-more').click()
    target.get_by_text('引用',exact=True).click()
    expect(page.locator('.mc-quote img')).to_have_js_property('naturalWidth',400)
    primary.get_by_role('button',name='播放视频 clip.mp4').click()
    page.wait_for_function("document.querySelector('.mc-attachment-preview video')?.currentTime>.08")
    preview.get_by_text('取当前帧').click()
    expect(page.locator('.mc-strip img')).to_have_count(1)
    expect(preview).to_have_count(0)
    # Older messages may intentionally reference a single file more than once.
    page.evaluate("""async()=>{
      const db=await new Promise(ok=>{const req=indexedDB.open('mv-main-conversation');req.onsuccess=()=>ok(req.result)});
      const tx=db.transaction('turns','readwrite'), store=tx.objectStore('turns');
      const records=store.getAll();
      records.onsuccess=()=>{
        const [clip,img]=records.result[0].attachments;
        store.put({time:Date.now()+1000,kind:'chat',prompt:'重复素材',answer:'收到',
          attachments:[clip,clip,img,img,img,img]});
      };
      await new Promise((ok,fail)=>{tx.oncomplete=ok;tx.onabort=fail});
      db.close();
    }""")
    page.reload()
    page.wait_for_selector('.mc [data-act=send]:enabled')
    repeated=page.locator('.mc-row.mine .mc-body > .mc-refs').last
    ready(repeated)
    assert [len(row) for row in dimensions(repeated)] == [2,2,2]
    repeated.evaluate("""async gallery=>{
      const [v1,v2]=gallery.querySelectorAll('video');
      if(v1.src!==v2.src)throw Error('Fixture must use one shared File');
      await new Promise(ok=>{v2.onseeked=ok;v2.currentTime=1.25})
    }""")
    second=repeated.locator('.video .mc-ref-item').last
    second.hover()
    second.locator('.mc-ref-more').click()
    second.get_by_text('取当前帧',exact=True).click()
    expect(page.locator('.mc-strip img').last).to_have_attribute('alt','画面-1.25s.png')
    assert not errors and not posts, (errors,posts)
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel='chrome', headless=True)
        run(chrome, Path(sys.argv[1]))
        run(chrome, Path(sys.argv[1]), touch=True)
        chrome.close()
    print('PASS reference layout, history, streaming follow-up, originals and tools')
