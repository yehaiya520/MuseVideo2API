"""Exercise both Muse avatars and interrupted transitions in an isolated browser."""
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def run(root, channel='chrome'):
    errors = []

    def route(req):
        path = urlsplit(req.request.url).path
        if path.startswith('/studio/'):
            f = root / 'public' / (path.split('/')[-1] or 'index.html')
            if f.is_file():
                return req.fulfill(path=str(f))
        req.fulfill(json=dict(tasks=[], media=[], accounts=[], config={}, paths={}))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel, headless=True)
        p = browser.new_page(viewport=dict(width=1170, height=860), color_scheme='light',
                             reduced_motion='no-preference')
        p.route('**/*', route)
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.set_default_timeout(5000)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc-poses-ready')
        p.evaluate("""() => {
          window.stats = {overlaps:0, entering:false, leaving:false};
          const head=document.querySelector('.mc-head');
          const visible=e=>e && e.getClientRects().length && getComputedStyle(e).visibility==='visible'
                              && +getComputedStyle(e).opacity>0;
          requestAnimationFrame(function check(){
            if (visible(head) && visible(document.querySelector('.mc-side')) &&
                visible(document.querySelector('.mc-profile'))) stats.overlaps++;
            if(head.getAnimations().length)stats[head.inert?'leaving':'entering']=true;
            requestAnimationFrame(check);
          });
        }""")
        disc = p.locator('.mc-avatar .mc-disc')
        avatar = p.locator('.mc-avatar')
        portrait = p.locator('.mc-portrait')
        close = p.locator('.mc-side-close')
        black, white = 'rgb(0, 0, 0)', 'rgb(255, 255, 255)'

        def check(side, color):
            (portrait if side else disc).wait_for()
            p.wait_for_function("""() => ['.mc-head','.mc-side','.mc-profile'].every(s=>
                !document.querySelector(s)?.getAnimations().length)""")
            assert avatar.is_visible() != side and portrait.is_visible() == side
            assert avatar.get_attribute('aria-expanded') == str(side).lower()
            assert not p.locator('.mc-detail[open]').count()
            target = portrait if side else disc
            assert target.evaluate('e=>getComputedStyle(e).backgroundColor') == color
            assert target.locator('img').evaluate('e=>e.naturalWidth>0')

        check(False, white)
        assert disc.locator('.mc-figure').evaluate('e=>getComputedStyle(e).animationName') == 'mc-breathe'
        p.emulate_media(color_scheme='dark')
        p.wait_for_selector('html[data-theme=dark]')
        check(False, black)
        disc.click()
        check(True, black)
        assert portrait.locator('.mc-gaze').evaluate('e=>getComputedStyle(e).animationName') == 'mc-look'
        p.emulate_media(color_scheme='light')
        p.wait_for_selector('html[data-theme=light]')
        check(True, white)
        close.click()
        check(False, white)
        assert avatar.evaluate('e=>document.activeElement===e')
        p.locator('.mc-avatar>span').click()
        check(True, white)
        close.click()
        check(False, white)
        p.set_viewport_size(dict(width=390, height=780))
        for pose in ['audio', 'video', 'research', 'work']:
            p.evaluate("""pose=>{
               document.querySelector('.mc').dataset.mascot=pose;
               const w=document.querySelector('.mc-working');
               w.hidden=false;w.textContent='正在检查参考资料和视频内容';
            }""", pose)
            assert pose in disc.locator('.mc-figure').evaluate("e=>getComputedStyle(e,'::after').clipPath")
        p.locator('.mc-working').click()
        check(True, white)
        close.click()
        check(False, white)
        avatar.press('Enter')
        check(True, white)
        p.evaluate("""()=>{
            document.querySelector('.mc-side-close').click();
            document.querySelector('.mc-shortcuts button').click();
        }""")
        check(True, white)
        assert p.evaluate("localStorage.getItem('mv.side')") == 'open'
        close.click()
        check(False, white)
        p.evaluate("""()=>{
            document.querySelector('.mc-avatar').click();
            document.querySelector('.mc-side-close').click();
        }""")
        check(False, white)
        stats = p.evaluate('stats')
        assert stats == dict(overlaps=0, entering=True, leaving=True), stats
        p.emulate_media(reduced_motion='reduce')
        disc.click()
        assert not avatar.is_visible() and portrait.is_visible()
        assert portrait.locator('.mc-figure').evaluate('e=>getComputedStyle(e).animationName') == 'none'
        close.click()
        assert avatar.is_visible() and not portrait.is_visible()
        assert not errors, errors
        browser.close()
        print('PASS', channel, 'theme, avatar, name, working text, keyboard, interrupted motion, single logo')


if __name__ == '__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1],
        sys.argv[2] if len(sys.argv)>2 else 'chrome')
