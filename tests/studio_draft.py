"""Workbench reload, reference ordering, incomplete draft and duplicate protection."""
from pathlib import Path
from urllib.parse import urlsplit
import sys
from playwright.sync_api import sync_playwright


def run(root, clip=None):
    posts, errors = [], []
    def serve(r):
        path=urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f=root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return r.fulfill(path=str(f))
        if path=='/v1/media/done.mp4' and clip:
            return r.fulfill(path=str(clip),content_type='video/mp4')
        if path=='/v1/videos':
            posts.append(r.request.post_data_json)
            return r.fulfill(json=dict(id='clip'))
        if path=='/v1/videos/clip':
            return r.fulfill(json=dict(status='completed',result=dict(url='/v1/media/done.mp4')))
        r.fulfill(json=dict(media=[],accounts=[],tasks=[],config={},paths={}))

    with sync_playwright() as pl:
        b=pl.chromium.launch(channel='chrome',headless=True)
        p=b.new_page(viewport=dict(width=1350,height=860))
        p.set_default_timeout(5000)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.route('**/*',serve)
        p.goto('http://127.0.0.1:18610/studio/')
        files=p.locator('#mvFiles')
        refs=p.locator('.mvref')
        go=p.locator('#mvGo')
        p.fill('#mvPrompt','让[图1]在[图2]前面')
        files.set_input_files([dict(name=f'{i}.png',mimeType='image/png',buffer=bytes([i])) for i in (1,2)])
        p.wait_for_selector('#mvGo:enabled')
        original=p.evaluate("JSON.parse(sessionStorage['mv.draft.v1']).keys")
        refs.first.get_by_role('button',name='后移').click()
        assert p.evaluate("JSON.parse(sessionStorage['mv.draft.v1']).keys")==original[::-1]
        p.select_option('#mvMode','frame')
        p.click('#mvMore summary')
        p.fill('#mvTimeout','120')
        p.fill('#mvExtra','保持构图')
        for _ in range(2):
            p.reload()
            p.wait_for_selector('#mvGo:enabled')
            assert refs.count()==2 and refs.first.get_attribute('title').startswith('2.png')
            assert p.input_value('#mvPrompt')=='让[图2]在[图1]前面'
            assert p.input_value('#mvMode')=='frame' and p.input_value('#mvTimeout')=='120'
            assert p.input_value('#mvExtra')=='保持构图'
        p.evaluate("""async ()=>{
            const db=await new Promise(ok=>{const r=indexedDB.open('mv-studio-drafts');r.onsuccess=()=>ok(r.result)});
            const tx=db.transaction('files','readwrite');tx.objectStore('files').clear();
            await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""")
        for _ in range(2):
            p.reload()
            p.wait_for_selector('.draftHint')
            go.click()
            assert not posts and '未恢复' in p.inner_text('#mvError')
        files.set_input_files(str(root/'public'/'nailong.png'))
        p.wait_for_selector('#mvGo:enabled')
        go.click()
        assert not posts and p.is_visible('.draftHint')
        p.reload()
        p.get_by_text('使用当前素材',exact=True).click()
        refs.first.get_by_role('button',name='移除').click()
        p.reload()
        assert not refs.count() and not p.is_visible('.draftHint')
        if clip:
            files.set_input_files([str(clip),str(clip)])
            p.wait_for_selector('#mvGo:enabled')
            p.fill('#mvPrompt','续拍5秒，保持主体和背景一致')
            p.select_option('#mvMode','extend')
            go.click()
            assert not posts and '只保留一段' in p.inner_text('#mvError')
            refs.last.get_by_role('button',name='移除').click()
            p.reload()
            p.wait_for_selector('#mvGo:enabled')
            assert p.input_value('#mvMode')=='extend'
            assert p.locator('.mvPlayMark').is_visible()
            p.locator('.mvref .thumb').click()
            p.wait_for_function("document.querySelector('#mvBody video')?.currentTime>0")
            p.keyboard.press('Escape')
            go.click()
            p.wait_for_function("document.querySelector('#mvView video')?.readyState>=1")
            p.wait_for_function("document.querySelector('#mvRecent .mvempty')!==null")
            assert p.is_visible('#mvView video')
            p.evaluate('window.mvRecent()')
            assert p.is_visible('#mvArt') and not p.is_visible('#mvView')
            assert len(posts)==1 and posts[0]['video_mode']=='extend'
            assert len(posts[0]['images'])==1 and posts[0]['duration']==5
        assert not errors,errors
        b.close()
        print('OK studio draft',root, bool(clip))


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1],
        Path(sys.argv[2]) if len(sys.argv)>2 else None)
