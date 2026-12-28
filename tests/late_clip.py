"""Exercise the actual local recovery route and browser on a disposable loopback server."""
from pathlib import Path
import time
import socket
import tempfile
import threading
from types import SimpleNamespace

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright

from continuation_test import synth
import continuation as c

app = FastAPI()


def auth(authorization: str = Header('')):
    if authorization != 'Bearer demo':
        raise HTTPException(401)


@app.get('/readyz')
def ready():
    return {'accounts': 0}


@app.get('/admin/{path:path}')
def empty(path: str):
    return dict(media=[], tasks=[], accounts=[])


def exercise(base, folder):
    orig=synth(folder/'white.mp4','white',seconds=5)
    new=synth(folder/'blue.mp4','blue',seconds=5)
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',headless=True,args=['--mute-audio'])
        p=b.new_page(viewport=dict(width=1320,height=850))
        p.set_default_timeout(12000)
        errors=[];posts=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('request',lambda r:posts.append(r.url.split('?')[0]) if r.method=='POST' else None)
        assert p.request.post(base+'/studio-join').status==401
        p.add_init_script("localStorage.setItem('muse2api_key','demo')")
        p.goto(base+'/studio/')
        p.wait_for_selector('#onboard')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc [data-act=send]:enabled')

        p.set_input_files('.mc input[type=file]',str(orig))
        p.evaluate("""async ()=>{
        const db=await new Promise(ok=>{const req=indexedDB.open('mv-main-conversation');req.onsuccess=()=>ok(req.result)});
        const tx=db.transaction('turns','readwrite');const s=tx.objectStore('turns');const blob=(await new Promise(ok=>{const x=s.getAll();x.onsuccess=()=>ok(x.result)}))[0].refs[0].file;s.clear();
        s.put({time:Date.now(),kind:'video',params:{video_mode:'extend',duration:5},prompt:'帆船缓缓向右滑行，金色波光从船头掠过。',attachments:[{kind:'video',name:'白帆.mp4',file:blob}],error:'等待续拍超时'});
        await new Promise(ok=>tx.oncomplete=ok);db.close();sessionStorage.removeItem('mv.chat.options')
        }""")
        p.reload()
        posts.clear()
        for part in (orig,new):
            with p.expect_file_chooser() as f:p.get_by_text('本机补拼',exact=True).click()
            with p.expect_response(lambda r:'/studio-join' in r.url,timeout=25000) as resp:f.value.set_files(str(part))
            print('response',resp.value.status)
            if part==orig:
                assert resp.value.status==422
                p.wait_for_selector('.mc-alert:not(:empty)')
            else:assert resp.value.ok
        p.locator('.mc-row:last-child').filter(has_text='本机合片 10 秒').wait_for()
        p.reload()
        p.get_by_text('回看接点',exact=True).click()
        limit=time.monotonic()+10
        while p.eval_on_selector('.mc-row:last-child video','v=>v.currentTime<=5'):
            assert time.monotonic()<limit,'Playback stopped before the join'
            p.wait_for_timeout(100)
        p.eval_on_selector('.mc-row:last-child video','v=>v.pause()')

        with p.expect_download() as dl:p.locator('.mc-row:last-child a[download]').click()
        result=dl.value.path()
        assert c.verify(result,10,True) and c.contains_original(orig,result,5)
        assert len(posts)==2 and all('/studio-join' in u for u in posts) and not errors,(posts,errors)
        print('full video recovered, seek, reload and download verified; no quota calls',result.stat().st_size)
        b.close()


def run():
    with tempfile.TemporaryDirectory() as tmp, socket.socket() as sock:
        folder = Path(tmp)
        media = folder/'media'
        media.mkdir()
        c.attach_recovery(SimpleNamespace(app=app, auth=auth, CFG=SimpleNamespace(media_dir=media),
                                          media_url=lambda name: '/v1/media/'+name))
        app.mount('/v1/media', StaticFiles(directory=media))
        app.mount('/studio', StaticFiles(directory=Path(__file__).resolve().parents[1]/'public', html=True))
        sock.bind(('127.0.0.1',0))
        server = uvicorn.Server(uvicorn.Config(app,log_level='error'))
        worker = threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            assert server.started
            exercise('http://127.0.0.1:'+str(sock.getsockname()[1]),folder)
            assert len(list(media.iterdir())) == 1
        finally:
            server.should_exit = True
            worker.join(5)


if __name__ == '__main__':
    run()
