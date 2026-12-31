"""Verify the appearance switch in a browser without contacting any services."""
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def run(root, capture=None):
    errors = []
    url = 'http://127.0.0.1:18610/studio/'
    if capture:
        capture.mkdir(parents=True, exist_ok=True)

    def serve(route):
        path = urlsplit(route.request.url).path
        if path.startswith('/studio/'):
            file = root / 'public' / (path.split('/')[-1] or 'index.html')
            if file.is_file():
                return route.fulfill(path=str(file))
        if path == '/studio-chat/turn':
            msg = dict(content='你想选哪种色调？',
                       mv_widgets=[dict(kind='choices', options=['晨光', '暮色'])])
            return route.fulfill(json={'choices': [{'message': msg}]})
        route.fulfill(json=dict(media=[], tasks=[], accounts=[], paths={}, config={}))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True)
        ctx = browser.new_context(viewport=dict(width=1440, height=900),
                                  color_scheme='light', reduced_motion='reduce')
        ctx.route('**/*', serve)
        ctx.set_default_timeout(5000)
        p = ctx.new_page()
        p.on('pageerror', lambda error: errors.append(str(error)))
        p.goto(url)

        def check(mode, theme):
            p.wait_for_function('theme => document.documentElement.dataset.theme === theme', arg=theme)
            assert p.locator('#mvAppearance [aria-checked=true]').get_attribute('value') == mode
            assert p.locator('#mvAppearance [tabindex="0"]').count() == 1

        def surface(selector, theme):
            item = p.locator(selector).first
            item.wait_for()
            rgb = item.evaluate(r"e => getComputedStyle(e).backgroundColor.match(/\d+/g).map(Number)")
            assert len(rgb) == 3 and (max(rgb) < 90 if theme == 'dark' else min(rgb) > 220), (selector, theme, rgb)

        def shot(name):
            if capture:
                p.screenshot(path=str(capture / (name + '.png')), animations='disabled')

        check('system', 'light')
        p.click('[data-t=settings]')
        panel = p.locator('#mvAppearance')
        assert panel.get_by_role('radio').count() == 3
        panel.get_by_role('radio', name='跟随系统').press('ArrowLeft')
        check('dark', 'dark')
        p.reload()
        check('dark', 'dark')
        other = ctx.new_page()
        other.goto(url)
        other.wait_for_selector('html[data-theme=dark]')
        p.emulate_media(color_scheme='dark')
        for mode in ('light', 'dark'):
            p.click('[data-t=settings]')
            panel.locator(f'[value={mode}]').click()
            check(mode, mode)
            other.wait_for_selector(f'html[data-theme={mode}]')
            surface('.mv-theme-row', mode)
            shot('settings-' + mode)
            p.click('[data-t=studio]')
            surface('.composer', mode)
            shot('studio-' + mode)
            p.click('[data-t=chat]')
            p.wait_for_selector('.mc [data-act=send]:enabled')
            surface('.mc', mode)
            surface('.mc-box', mode)
            if mode == 'light':
                p.fill('.mc textarea', '请为帆船短片选个色调')
                p.press('.mc textarea', 'Enter')
                p.wait_for_selector('.mc-choices button')
                p.fill('.mc textarea', '保留这份草稿')
            # Reproduce scrolling away from the latest reply. In both
            # themes hover and press must stay opaque and keep the hit area
            # fixed. Clicking must still return to the latest message.
            feed = p.locator('.mc-feed')
            feed.evaluate("""e=>{
                const gap=document.createElement('div');
                gap.id='jump-test-gap';gap.style.height='1800px';
                e.prepend(gap);e.scrollTop=e.scrollHeight
            }""")
            feed.evaluate('e=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>{e.scrollTop=0;ok()})))')
            jump = p.locator('.mc-jump')
            jump.wait_for()
            def jump_color():
                color = jump.evaluate('e=>getComputedStyle(e).backgroundColor')
                assert color.startswith('rgb('), (mode, color)
                return color
            initial, bounds = jump_color(), jump.bounding_box()
            jump.hover()
            hovered = jump_color()
            assert hovered != initial and jump.bounding_box() == bounds
            p.mouse.down()
            assert jump_color() != hovered and jump.bounding_box() == bounds
            p.mouse.up()
            jump.wait_for(state='hidden')
            assert feed.evaluate('e=>e.scrollHeight-e.scrollTop-e.clientHeight<3')
            p.locator('#jump-test-gap').evaluate('e=>e.remove()')
            surface('.mc-text:has(.mc-choices)', mode)
            assert p.input_value('.mc textarea') == '保留这份草稿'
            if not p.is_visible('.mc-side'):
                p.locator('.mc-head').click()
            surface('.mc-side', mode)
            shot('chat-' + mode)
            for tab in ('tasks', 'media', 'pool', 'cookie', 'docs'):
                p.click(f'[data-t={tab}]')
                surface('body', mode)
                for el in p.locator('#operations :is(.tblwrap,.stat):visible').all():
                    light = el.evaluate(r"e=>Number(getComputedStyle(e).backgroundColor.match(/\d+/)[0])>150")
                    assert light == (mode == 'light'), (tab, mode)
        other.close()
        p.click('[data-t=settings]')
        panel.get_by_role('radio', name='黑色背景').press('End')
        check('system', 'dark')
        p.emulate_media(color_scheme='light')
        check('system', 'light')
        for width in (390, 320):
            p.set_viewport_size(dict(width=width, height=800))
            assert panel.evaluate('e=>e.scrollWidth<=e.clientWidth && e.getBoundingClientRect().right<=innerWidth')
            shot(f'mobile-{width}')
        p.evaluate("localStorage.setItem('mv.theme', 'invalid')")
        p.reload()
        check('system', 'light')
        p.evaluate("""() => {
            const set = Storage.prototype.setItem;
            Storage.prototype.setItem = function(k,v) {
                if(k==='mv.theme') throw new Error('disabled');
                return set.call(this,k,v);
            };
        }""")
        p.locator('#mvAppearance [value=dark]').evaluate('e => e.click()')
        check('dark', 'dark')
        assert '仅本页生效' in panel.text_content()
        assert not errors, errors
        browser.close()
        print('PASS appearance modes, surfaces, persistence, keyboard, OS and tab synchronization')


if __name__ == '__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1],
        Path(sys.argv[2]) if len(sys.argv)>2 else None)
