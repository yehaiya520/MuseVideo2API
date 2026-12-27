"""Offline UI smoke tests. No live service, credentials, or paid generation."""
from pathlib import Path
from urllib.parse import urlsplit
import sys
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
capture='--screenshots' in sys.argv
def run():
    posts=[]
    errors=[]
    def route(r):
        path=urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f=root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():return r.fulfill(path=str(f))
        if r.request.method=='POST':
            posts.append(r.request.post_data_json)
            return r.fulfill(json={'id':'demo'})
        if path=='/v1/videos/demo':
            return r.fulfill(json={'progress':40,'status':'processing','kind':'video','attempt':1})
        if path=='/readyz':return r.fulfill(json={'accounts':1})
        return r.fulfill(json={'media':[],'accounts':[],'tasks':[],'config':{},'paths':{},'queue_timeout':3600,'studio':'2.1.1','delivery':'v2','ffmpeg':True})
    with sync_playwright() as pl:
        b=pl.chromium.launch(channel='chrome',headless=True)
        c=b.new_context(viewport={'width':1440,'height':884})
        c.route('**/*',route)
        p=c.new_page()
        p.set_default_timeout(5000)
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.goto('http://127.0.0.1:18610/studio/')
        p.wait_for_selector('#mvOnline.ok')
        p.click('#mvUse')
        assert p.input_value('#mvPrompt')
        p.click('#mvBookmark')
        p.click('#mvPrompts')
        assert '我的收藏' in p.inner_text('.shelf')
        p.click('#mvClose')
        if capture:
            p.evaluate("document.querySelector('#notice').hidden=true")
            p.screenshot(path=str(root/'docs/studio.png'))
        for w in (1440,1024,768,390,320):
            p.set_viewport_size({'width':w,'height':884})
            for name in ('chat','pool','cookie','tasks','media','settings','docs','studio'):
                if w<=850:p.click('#navToggle')
                p.click('[data-t='+name+']')
                assert p.is_visible('#'+('studioMain' if name=='studio' else name))
                assert p.evaluate('document.body.scrollWidth')<=w,(name,w)
        p.set_viewport_size({'width':1440,'height':884})
        p.click('#mvPresets button[value="5"]')
        p.click('#mvGo')
        p.keyboard.press('Control+Enter')
        p.locator('#mvBusy b').filter(has_text='已收到').wait_for()
        p.reload()
        p.locator('#mvBusy b').filter(has_text='已收到').wait_for()
        assert len(posts)==1 and posts[0]['duration']==5 and 'aspect_ratio' not in posts[0]
        if capture:
            p.locator('.monitor').screenshot(path=str(root/'docs/progress.png'))
        assert not errors,errors
        print('40 viewport/page checks, prompt shelf, submit, reload and deduplication OK')
        b.close()
if __name__=='__main__':run()
