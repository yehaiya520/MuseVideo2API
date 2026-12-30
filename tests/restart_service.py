"""Exercise the real restart endpoint, Uvicorn shutdown and the settings control."""
from pathlib import Path
import asyncio
import secrets
import socket
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright
import requests
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import studio_update


def run(capture=None):
    key = secrets.token_urlsafe(24)
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    base = 'http://127.0.0.1:' + str(port)
    client = requests.Session()
    client.trust_env = False
    auth_header = {'Authorization': 'Bearer ' + key}
    headers = dict(auth_header, Origin=base)
    tasks = []
    engine = SimpleNamespace(GEN_LOCK=threading.Lock(), ACCOUNT_POOL=SimpleNamespace(busy_accounts=set()),
                             store=SimpleNamespace(list_tasks=lambda limit: tasks[:limit]))
    writing, release, done = threading.Event(), threading.Event(), threading.Event()
    servers = []
    drain_cancelled = threading.Event()

    def auth(request: Request):
        if request.headers.get('authorization') != auth_header['Authorization']:
            raise HTTPException(401)

    def serve():
        while not done.is_set():
            app = FastAPI()
            studio_update.attach_updates(app, engine, auth, ROOT, state, base)

            @app.post('/write')
            def write():
                writing.set()
                release.wait(10)

            app.mount('/studio', StaticFiles(directory=ROOT/'public', html=True))
            server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
            if not servers:
                # Windows can reset a client during close, leaving wait_closed
                # pending even though Uvicorn has no connections or jobs.
                drain = server._wait_tasks_to_complete
                async def stalled_drain():
                    await drain()
                    try:
                        await asyncio.sleep(18)
                    except asyncio.CancelledError:
                        drain_cancelled.set()
                        raise
                server._wait_tasks_to_complete = stalled_drain
            app.state.studio_server = server
            servers.append(server)
            marker = state/'mv-restart'
            before = marker.read_bytes() if marker.exists() else None
            server.run()
            if not marker.exists() or before == marker.read_bytes():
                return
            time.sleep(.4)

    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp)
        worker = threading.Thread(target=serve, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if servers and servers[0].started:
                    break
                time.sleep(.05)
            def status():
                r = client.get(base+'/studio-service', headers=headers, timeout=4)
                r.raise_for_status()
                return r.json()

            initial = status()['instance']
            url = base+'/studio-service/restart?expected='+initial
            def post(h=headers):
                return client.post(url, headers=h, timeout=5).status_code
            assert post({}) == 401
            assert post(dict(auth_header, Origin='https://example.org')) == 403
            assert post(auth_header) == 403
            tasks.extend([dict(status='completed')]*510 + [dict(status='queued')])
            assert status()['busy'] and post() == 409
            tasks.clear()
            with engine.GEN_LOCK:
                assert post() == 409
            engine.ACCOUNT_POOL.busy_accounts.add('task')
            assert post() == 409
            engine.ACCOUNT_POOL.busy_accounts.clear()
            pending = threading.Thread(target=lambda: client.post(base+'/write', timeout=12))
            pending.start()
            assert writing.wait(3) and post() == 409
            release.set()
            pending.join(5)
            marker = state/'mv-restart'
            marker.mkdir()
            assert post() == 503 and not status()['restarting']
            marker.rmdir()
            assert status()['instance'] == initial and not status()['busy']
            errors, sends = [], []

            lost = False
            def route(r):
                path = urlsplit(r.request.url).path
                if path.startswith('/studio/') or path.startswith('/studio-service'):
                    if r.request.method == 'POST':
                        sends.append(path)
                        if lost:
                            # The click succeeded, but the client never sees its response.
                            assert r.fetch().status == 200
                            return r.abort()
                    return r.continue_()
                return r.fulfill(json=dict(media=[], tasks=[], accounts=[], paths={}, config={}, studio='test'))

            with sync_playwright() as pw:
                b = pw.chromium.launch(channel='chrome', headless=True)
                p = b.new_page(viewport={'width':1260,'height':830},color_scheme='light')
                p.set_default_timeout(9000)
                p.route('**/*',route)
                p.on('pageerror',lambda e: errors.append(str(e)))
                p.goto(base+'/studio/')
                p.evaluate("v=>localStorage.setItem('muse2api_key',v)",key)
                p.click('[data-t=chat]')
                p.fill('.mc textarea','保留这条草稿')
                p.click('[data-t=settings]')
                card = p.locator('#mvService')
                button = p.locator('#mvRestart')
                p.wait_for_selector('#mvService[data-state=ok]')
                def shot(name):
                    if capture:
                        capture.mkdir(parents=True,exist_ok=True)
                        p.screenshot(path=str(capture/(name+'.png')))
                shot('light')
                tasks.append({'status':'processing'})
                button.click()
                p.wait_for_selector('#mvService[data-state=busy]')
                assert not sends and len(servers)==1
                tasks.clear()
                p.evaluate('window.beforeRestart=true')
                button.evaluate('e=>{e.click();e.click()}')
                p.wait_for_selector('#mvService[data-state=pending]')
                assert button.is_disabled()
                p.get_by_text('已重启',exact=True).wait_for(timeout=15000)
                assert sends==['/studio-service/restart'] and len(servers)==2
                assert drain_cancelled.is_set()
                assert status()['instance']!=initial and post()==409
                assert p.evaluate('window.beforeRestart')
                p.emulate_media(color_scheme='dark')
                shot('dark')
                p.set_viewport_size({'width':375,'height':760})
                assert card.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
                shot('compact')
                p.set_viewport_size({'width':1260,'height':830})
                p.click('[data-t=chat]')
                assert p.input_value('.mc textarea')=='保留这条草稿'
                p.click('[data-t=settings]')
                lost=True
                button.click()
                p.get_by_text('已重启',exact=True).wait_for(timeout=15000)
                assert len(sends)==2 and len(servers)==3
                p.route('**/studio-service',lambda r:r.fulfill(status=404,json={'detail':'Not Found'}))
                button.click()
                p.get_by_text('待启用',exact=True).wait_for()
                button.click()
                assert len(sends)==2
                p.unroute('**/studio-service')
                button.click()
                p.get_by_text('运行中',exact=True).wait_for()
                assert len(sends)==2 and not errors,errors
                b.close()
            # A task arriving during a release download must keep the old server alive.
            offered = {"available":True, "tag":"v3.0.0"}
            update_url = base+"/studio-update?tag=v3.0.0"
            def update():
                return client.post(update_url, headers=headers, timeout=5)
            def during_download(tag):
                tasks.append({"status":"pending"})
                return {}
            with patch.object(studio_update,"latest",return_value=offered), \
                 patch.object(studio_update,"download",side_effect=during_download), \
                 patch.object(studio_update,"install") as install:
                assert update().status_code == 409 and not install.called
                assert not status()["restarting"]
                tasks.clear()
            def installed(*args):
                marker.write_text("test-upgrade")
                return "test-backup"
            with patch.object(studio_update,"latest",return_value=offered), \
                 patch.object(studio_update,"download",return_value={}), \
                 patch.object(studio_update,"install",side_effect=installed):
                previous = status()["instance"]
                assert update().json()["backup"] == "test-backup"
                for _ in range(100):
                    if len(servers) == 4 and servers[-1].started:
                        break
                    time.sleep(.05)
                assert status()["instance"] != previous
        finally:
            done.set()
            release.set()
            if servers:
                servers[-1].should_exit=True
            worker.join(5)
            client.close()
        assert not worker.is_alive()
        print('Restart verified: auth, origin, queue, chat, write guard, failure recovery, new instance and draft')


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else None)
