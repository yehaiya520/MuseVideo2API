"""Exercise the preview transport using a real MP4, local images and a mutable library."""
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def run(clip, captures=None):
    errors = []
    def entry(name, stamp):
        return dict(name=name, kind='video' if name.endswith('.mp4') else 'image', mtime=stamp, bytes=1024)
    video = 'a9219357c6014e839305c7a4f8be851d.mp4'
    media = [entry('first.png',1),entry(video,4),entry('old.mp4',2),entry('frame.png',3),
             entry('front.png',5),entry('latest.png',6),entry('ignored.wav',7)]
    def serve(route):
        path = urlsplit(route.request.url).path
        if path.startswith('/studio/'):
            return route.fulfill(path=str(ROOT/'public'/(path.split('/')[-1] or 'index.html')))
        if path == '/admin/media':
            return route.fulfill(json=dict(media=media))
        if path.startswith('/v1/media/'):
            if path.endswith('.mp4'):
                return route.fulfill(path=str(clip),content_type='video/mp4')
            return route.fulfill(path=str(ROOT/'public/nailong.png'))
        route.fulfill(json=dict(accounts=[],tasks=[],config={},paths={},studio='test',delivery='v2',ffmpeg=True))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome',headless=True)
        page = browser.new_page(viewport=dict(width=1680,height=1030), color_scheme='dark')
        page.set_default_timeout(5000)
        page.route('**/*',serve)
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto('http://127.0.0.1:18610/studio/')
        prev, nxt, latest = [page.locator('#mv'+key) for key in ('Prev','Next','Latest')]
        def check(name, position):
            expect(page.locator('#mvInfo')).to_have_text(name)
            expect(page.locator('#mvPosition')).to_have_text(position)
            expect(page.locator('#mvSave')).to_have_attribute('href','http://127.0.0.1:18610/v1/media/'+name)
            expect(page.locator('#mvTitle')).to_have_text('视频预览' if name.endswith('.mp4') else '图片预览')
        check('latest.png','6/6')
        prev.click()
        check('front.png','5/6')
        prev.click()
        check(video,'4/6')
        for theme in ('dark','light'):
            page.emulate_media(color_scheme=theme)
            page.wait_for_timeout(200)
            for width in (1680,1440,1280,1150,1024,920,840,768,480,390,320):
                page.set_viewport_size(dict(width=width,height=1030))
                assert page.evaluate("""() => {
                  const bar=document.querySelector('.mvtransport');
                  const items=[...bar.children].map(e=>e.getBoundingClientRect());
                  return document.body.scrollWidth<=innerWidth && bar.scrollWidth<=bar.clientWidth+1 &&
                    items.every((a,i)=>a.width && items.slice(i+1).every(b=>a.bottom<=b.top||a.right<=b.left))
                }"""), (theme,width)
                if captures and width in (1680,1280,920,390):
                    page.locator('.mvtransport').screenshot(path=str(captures/f'{theme}-{width}.png'))
        page.set_viewport_size(dict(width=1440,height=900))
        page.evaluate("window.playing=document.querySelector('#mvView video');playing.play()")
        page.wait_for_function('playing.currentTime>0')
        prev.focus()
        page.keyboard.press('Enter')
        check('frame.png','3/6')
        assert page.evaluate('playing.paused')
        page.click('#mvFull')
        expect(page.locator('#mvBody img')).to_be_visible()
        page.keyboard.press('Escape')
        page.click('#mvReuse')
        expect(page.locator('.mvref')).to_have_count(1)
        prev.click()
        prev.click()
        check('first.png','1/6')
        assert prev.is_disabled()
        nxt.focus()
        page.keyboard.press('ArrowRight')
        check('old.mp4','2/6')
        latest.click()
        check('latest.png','6/6')
        assert nxt.is_disabled()
        media.append(entry('new.mp4',9))
        latest.click()
        check('new.mp4','7/7')
        page.evaluate("window.lastVideo=document.querySelector('#mvView video')")
        latest.click()
        expect(latest).not_to_have_attribute('aria-busy','true')
        assert page.evaluate("lastVideo===document.querySelector('#mvView video')")
        page.click('#mvAll')
        page.locator('#mvBody .mvTile button[title="frame.png"]').click()
        check('frame.png','3/7')
        page.evaluate("""() => {
          window.originalFetch=window.fetch;
          window.fetch=(u,...args)=>u==='/admin/media'?new Promise(ok=>{
            window.finishList=()=>ok(originalFetch(u,...args))
          }):originalFetch(u,...args)
        }""")
        latest.click()
        page.wait_for_function('!!window.finishList')
        nxt.click()
        page.evaluate('window.fetch=originalFetch;finishList()')
        expect(latest).not_to_have_attribute('aria-busy','true')
        check(video,'4/7')
        page.route('**/admin/media',lambda r:r.abort())
        latest.click()
        expect(latest).not_to_have_attribute('aria-busy','true')
        check(video,'4/7')
        page.unroute('**/admin/media')
        media[:]=[entry('only.png',1)]
        page.evaluate('window.mvRecent()')
        check('only.png','1/1')
        assert prev.is_disabled() and nxt.is_disabled()
        media.append(entry('chat.png',12))
        page.evaluate('window.mvRecent()')
        check('chat.png','2/2')
        prev.click()
        media.append(entry('later.png',15))
        page.evaluate('window.mvRecent()')
        check('only.png','1/3')
        media.clear()
        page.evaluate('window.mvRecent()')
        assert not page.is_visible('#mvBrowse') and page.is_visible('#mvArt')
        assert not errors,errors
        browser.close()
        print('PASS preview controls, 22 layouts, mixed media, fresh results and concurrent selections')


if __name__=='__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2 else None)
