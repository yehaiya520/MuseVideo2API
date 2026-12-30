"""Prompt copy uses the complete task value even when its cell is abbreviated."""
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def run(captures=None):
    prompts = ['  让图2男人自然融入图1场景，保持原本的光影，镜头向前移动。🌙\n  "雨后" & <灯光>  ',
               '云海之上的日出', '慢慢拉远镜头，保持构图', '   ']
    prompts += [f'画面 {n} · ' + '街道灯光'*80 for n in range(4,13)]
    records = [dict(id=f'task_{i+1:020d}',kind=('video','image','chat')[i%3],
                    prompt=text, created_at=1700000000-i,account='demo-abcd1234',
                    status=('completed','processing','failed')[i%3]) for i,text in enumerate(prompts)]
    errors = []
    def serve(route):
        path=urlsplit(route.request.url).path
        if path.startswith('/studio/'):
            return route.fulfill(path=str(ROOT/'public'/(path.split('/')[-1] or 'index.html')))
        if route.request.method != 'GET':
            errors.append(route.request.method)
        if path=='/admin/tasks':
            return route.fulfill(json={'tasks':records})
        route.fulfill(json=dict(media=[],accounts=[],tasks=[],config={},paths={}))

    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport=dict(width=1680,height=960),device_scale_factor=1.5,
                              color_scheme='dark')
        page.set_default_timeout(5000)
        page.route('**/*',serve)
        page.on('pageerror',lambda e: errors.append(str(e)))
        if captures:
            page.context.grant_permissions(['clipboard-read','clipboard-write'])
        else:
            # Routine regressions must not change a developer's clipboard.
            page.add_init_script("""Object.defineProperty(navigator,'clipboard',{value:{
                async writeText(s){window.saved=s}, async readText(){return window.saved}
            }})""")
        page.goto('http://127.0.0.1:18610/studio/')
        page.click('[data-t=tasks]')
        buttons=page.get_by_role('button', name='复制提示词', exact=True)
        expect(buttons).to_have_count(len(prompts)-1)
        assert page.locator('#taskBody .ellip').first.evaluate('e=>e.scrollWidth>e.clientWidth')
        assert not page.locator('#taskBody .ellip *').count()
        def check(text):
            expect(page.locator('#taskBody .task-copy.copied')).to_have_count(1)
            assert page.evaluate('navigator.clipboard.readText()').replace('\r\n','\n') == text

        def shot(name):
            if captures:
                start=page.locator('#tab-tasks thead th').first.bounding_box()
                end=page.locator('#taskBody tr').nth(1).locator('td').nth(3).bounding_box()
                page.screenshot(path=str(captures/(name+'.png')),clip={
                    'x':start['x']-1,'y':start['y']-1,'width':end['x']+end['width']-start['x']+1,
                    'height':end['y']+end['height']-start['y']+1})

        page.wait_for_timeout(350)
        shot('task-dark')
        buttons.first.focus()
        page.keyboard.press('Enter')
        check(prompts[0])
        page.evaluate('renderTasks()')
        expect(buttons.first).to_be_focused()
        expect(buttons.first).to_have_class('task-copy copied')
        page.mouse.move(0,0)
        page.wait_for_timeout(260)
        shot('task-copied')
        buttons.nth(1).click()
        check(prompts[1])
        page.fill('#taskSearch','拉远')
        expect(buttons).to_have_count(1)
        buttons.first.click()
        check(prompts[2])
        page.fill('#taskSearch','')
        page.click('#taskSortBtn')
        buttons.first.click()
        check(prompts[-1])
        page.select_option('#taskPageSize','10')
        page.click('#taskPagerBtns [aria-label="下一页"]')
        buttons.last.click()
        check(prompts[0])
        page.click('#taskSortBtn')
        page.emulate_media(color_scheme='light',reduced_motion='reduce')
        page.mouse.move(0,0)
        expect(page.locator('#taskBody .copied')).to_have_count(0)
        shot('task-light')
        for width in (1680,1280,960,768,390,320):
            page.set_viewport_size(dict(width=width,height=900))
            buttons.first.scroll_into_view_if_needed()
            assert page.evaluate("""()=>{
              const btn=document.querySelector('.task-copy'), rect=btn.getBoundingClientRect();
              return document.body.scrollWidth<=innerWidth && rect.width>=28 &&
                btn.previousElementSibling.getBoundingClientRect().right<=rect.left &&
                btn.closest('td').nextElementSibling.getBoundingClientRect().left>=rect.right
            }"""),width
        page.evaluate("""()=>{
            navigator.clipboard.writeText=async()=>{throw Error('denied')};
            document.execCommand=cmd=>{window.fallback=document.activeElement.value;return cmd==='copy'}
        }""")
        buttons.first.click()
        expect(buttons.first).to_have_class('task-copy copied')
        assert page.evaluate('window.fallback') == prompts[0]
        expect(buttons.first).to_be_focused()
        page.evaluate("document.execCommand=()=>false")
        buttons.nth(1).click()
        expect(page.locator('#notice')).to_contain_text('复制失败')
        expect(page.locator('#taskBody .copied')).to_have_count(0)
        assert page.evaluate('getSelection().toString()') == prompts[1]
        assert not errors,errors
        browser.close()
        print('PASS prompt fidelity, filtering, pagination, refresh, keyboard, clipboard fallback and layouts')


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
