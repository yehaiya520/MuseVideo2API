"""Start both layouts with disposable state and compare their HTTP and UI output."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

import requests
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import host
import studio_update as update
from sync_runtime import runtime_files, differences


@contextmanager
def service(local, desktop, engine, port, files):
    root = local/("MuseVideo2API" if desktop else "source")
    root.mkdir(parents=True)
    if not desktop:
        shutil.copy2(ROOT/"setup_studio.py", root)
    server = local/"Muse2API" if desktop else root/".local"
    target = server/"muse2api-main"
    target.mkdir(parents=True)
    for path in [*engine.glob("*.py"), engine/"version.json", engine/"admin.html", engine/"LICENSE"]:
        if path.is_file():
            shutil.copy2(path, target)
    for name in update.SHARED:
        (root/name).parent.mkdir(exist_ok=True)
        (root/name).write_bytes(files[name])
    if not desktop:
        (root/"requirements.txt").write_bytes(files["requirements.txt"])
    assert not list(differences(root, files))
    (root/"public"/"obsolete.js").write_text("obsolete")
    assert host.deployment(root, local, Path(sys.executable))[:2] == (server, root if desktop else server)
    env = {k: v for k,v in os.environ.items() if not k.startswith("MUSE2API_") and k != "PYTHONPATH"}
    env.update(LOCALAPPDATA=str(local), MV_LOCAL_PORT=str(port), PYTHONUTF8="1")
    base = f"http://127.0.0.1:{port}"
    with (local/"test.log").open("wb") as log, requests.Session() as client:
        client.trust_env = False
        proc = subprocess.Popen([sys.executable, root/"host.py", "serve"], cwd=root, env=env,
                                stdout=log, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            for _ in range(150):
                if proc.poll() is not None:
                    state = root if desktop else server
                    raise RuntimeError((state/"service.log").read_text("utf8")[-1000:])
                try:
                    info = client.get(base+"/studio-id", timeout=1).json()
                    break
                except requests.ConnectionError:
                    time.sleep(.1)
            else:
                raise AssertionError("host startup timeout")
            assert info["app"] == hashlib.sha256(str(root).lower().encode()).hexdigest()[:24]
            assert info["studio"] == update.VERSION and info["delivery"] == "v2", info
            assert client.get(base+"/studio/").content == files["public/index.html"]
            for name in update.SHARED:
                if name.startswith("public/"):
                    response = client.get(base+"/studio/"+name[7:], timeout=3)
                    assert response.content == files[name], name
            assert client.get(base+"/studio/obsolete.js").status_code == 404
            token = secrets.token_urlsafe(32)
            (server/"ticket.sha256").write_text(hashlib.sha256(token.encode()).hexdigest())
            headers = {"Origin":base, "X-Launch":token}
            assert client.post(base+"/desktop/session", headers={"X-Launch":token}).status_code == 403
            session = client.post(base+"/desktop/session", headers=headers)
            assert session.ok
            assert client.post(base+"/desktop/session", headers=headers).status_code == 403
            client.headers["Authorization"] = "Bearer " + session.json()["key"]
            for path in ("/admin/accounts", "/admin/tasks", "/studio-service", "/admin/media"):
                assert client.get(base+path, timeout=5).ok, path
            yield base
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=8)


def snapshots(browser, base):
    # Keep ports, data and browser deterministic. Serve all UI bytes over real HTTP.
    def route(r):
        if urlsplit(r.request.url).path.startswith("/studio/"):
            return r.continue_()
        return r.fulfill(json=dict(media=[], tasks=[], accounts=[], paths={}, config={},
                                   studio=update.VERSION, delivery="v2", ffmpeg=True,
                                   instance="test", managed=True, api_key="fixture"))
    page = browser.new_page(viewport={"width":1440,"height":884}, color_scheme="light")
    page.set_default_timeout(6000)
    page.route("**/*", route)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    pages = {}
    try:
        page.goto(base+"/studio/")
        page.wait_for_selector("#mvOnline.ok")
        page.add_style_tag(content="*,*::before,*::after{animation:none!important;transition:none!important}")
        page.evaluate("document.fonts.ready")
        for width in (1440,390):
            page.set_viewport_size({"width":width,"height":884})
            for name in ("studio","chat","pool","cookie","tasks","media","docs","settings"):
                page.locator("[data-t="+name+"]").evaluate("e=>e.click()")
                page.wait_for_selector("#studioMain" if name=="studio" else "#tab-"+name)
                page.wait_for_timeout(180)
                controls = page.evaluate("""() => Array.from(document.querySelectorAll(
                    'button, input, textarea, select, a')).filter(e=>e.getClientRects().length)
                    .map(e=>[e.tagName,e.id,e.type,e.title,e.getAttribute('aria-label'),e.innerText])""")
                shot = page.screenshot(animations="disabled", caret="hide")
                pages[width,name] = (page.inner_text("body"),controls,hashlib.sha256(shot).hexdigest())
        assert not errors, errors
        return pages
    finally:
        page.close()


def check_consistency_guidance():
    # The five dimensions are the project contract for both deployments.
    policy = ROOT/"MUSE_NATIVE_CONSISTENCY.md"
    principle = ("一致性原则：始终保持本软件与官方原生Muse两者在功能实现上的一致性、数据内容的一致性、"
                 "交互方式的一致性、界面控件的一致性和版面样式的一致性。")
    assert principle in policy.read_text("utf8")
    for name in ("AGENTS.md", "README.md", "docs/NATIVE_PLAN.md",
                 "docs/NATIVE_ACCEPTANCE.md", "docs/NATIVE_REVIEW.md"):
        path = ROOT/name
        contents = path.read_text("utf8")
        link = Path(os.path.relpath(policy, path.parent)).as_posix()
        assert f"]({link})" in contents and principle in contents and "必读" in contents, name


def check_source_tree():
    if not (ROOT/".git").exists():
        return
    tracked = subprocess.check_output(["git", "ls-files", "-z"],cwd=ROOT).decode("utf8")
    allowed = {".py",".js",".css",".html",".svg",".ico",".png",".md",".cmd"}
    exceptions = {"LICENSE",".gitattributes",".gitignore","requirements.txt"}
    for name in tracked.split("\0"):
        if name and name not in exceptions:
            path = Path(name)
            assert path.suffix in allowed and (len(path.parts)==1 or
                path.parts[0] in {"docs","public","tests"}), f"Review non-source file {name}"
    assert set(update.SHARED) <= set(tracked.split("\0"))


def run(engine):
    check_consistency_guidance()
    check_source_tree()
    files = runtime_files()
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        local = Path(temp).resolve()
        (local/"backend").mkdir()
        (local/"runtime").mkdir()
        assert host.deployment(local,None,Path(sys.executable)) == (local/"backend",local,local/"runtime")
        port = 65535
        while port > 64935:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0))
                port = sock.getsockname()[1]
        browser = pw.chromium.launch(channel="chrome",headless=True,
            args=["--disable-gpu", "--disable-partial-raster", "--num-raster-threads=1"])
        try:
            with service(local/"a",False,engine,port,files) as url:
                a = snapshots(browser,url)
            with service(local/"b",True,engine,port,files) as url:
                b = snapshots(browser,url)
            for i,kind in enumerate(("text","controls","pixels")):
                diff = [key for key in a if a[key][i]!=b[key][i]]
                assert not diff,(kind,diff)
            print(f"{len(files)-1} shared files, {len(a)} identical page renders, session and API checks passed")
        finally:
            browser.close()


if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
