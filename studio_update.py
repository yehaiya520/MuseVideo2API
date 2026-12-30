"""MuseVideo2API release updater. Never install anything into the service tree."""
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse

VERSION = "2.6.0"
SLUG = "yehaiya520/MuseVideo2API"
API = "https://api.github.com/repos/" + SLUG
RELEASES = "https://github.com/" + SLUG + "/releases"
# Legacy desktop installs have no requirements.txt. Pin their supported baseline too.
DEPENDENCIES_SHA256 = "c8944f9309bc34768b3722a24e3d4ba1cbbb1b35eae6462b7fff2d161b04bdf1"
SHARED = ("studio_update.py", "random_prompt.py", "chat_documents.py", "continuation.py", "reply_stream.py", "reply_widgets.py", "delivery.py", "public/conversation.css",
          "public/conversation.js", "public/mark.ico", "public/mark.svg", "public/nailong.png", "public/nailong-work.png",
          "public/studio.js", "public/studio.css", "public/landscape.js", "public/upgrade.js",
          "public/atelier.css", "public/index.html", "public/navigation.js", "host.py")


def read(url, limit=2_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": "MuseVideo2API/" + VERSION})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = r.read(limit + 1)
        if len(data) > limit:
            raise ValueError("文件过大")
        return data


def version(value):
    if not re.fullmatch(r"v?\d+\.\d+\.\d+", value):
        raise ValueError("版本格式错误")
    return tuple(map(int, value.lstrip("v").split(".")))


def transient(error):
    return not isinstance(error, urllib.error.HTTPError) or error.code in (403, 429, 500, 502, 503, 504)


def latest():
    try:
        tag = json.loads(read(API + "/releases/latest"))["tag_name"]
    except (urllib.error.URLError, TimeoutError) as error:
        if not transient(error):
            raise
        with urllib.request.urlopen(RELEASES + "/latest", timeout=15) as response:
            url = response.geturl()
        if not url.startswith(RELEASES + "/tag/"):
            raise ValueError("未能核对正式版来源")
        tag = url.removeprefix(RELEASES + "/tag/")
    return {"current": VERSION, "tag": tag, "available": version(tag) > version(VERSION)}


def release_asset(tag):
    # Public release assets remain accessible when the unauthenticated API is limited.
    name = "MuseVideo2API-" + tag + "-source.zip"
    url = RELEASES + "/download/" + tag + "/" + name
    digest, target = read(url + ".sha256", 256).decode("ascii").split()
    if target != name or not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("发布包校验记录异常")
    data = read(url, 32_000_000)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("发布包校验失败")
    return data


def download(tag):
    version(tag)
    expected = None
    try:
        sha = json.loads(read(API + "/commits/" + tag))["sha"]
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("无效发布记录")
        tree = json.loads(read(API + "/git/trees/" + sha + "?recursive=1"))
        expected = {f["path"]: f["sha"] for f in tree["tree"] if f["mode"] == "100644"}
    except (urllib.error.URLError, TimeoutError) as error:
        if not transient(error):
            raise
        data, prefix = release_asset(tag), tag
    else:
        data = read("https://codeload.github.com/" + SLUG + "/zip/" + sha, 32_000_000)
        prefix = sha
    files = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in SHARED + ("requirements.txt",):
            entry = archive.getinfo("MuseVideo2API-" + prefix + "/" + name)
            if not 0 < entry.file_size <= 4_000_000:
                raise ValueError("文件大小异常")
            content = archive.read(entry)
            blob = b"blob %d\0" % len(content) + content
            if expected is not None and hashlib.sha1(blob).hexdigest() != expected[name]:
                raise ValueError("发布文件校验失败")
            if name.endswith(".py"):
                compile(content, name, "exec")
            files[name] = content
    if ('VERSION = "' + tag.lstrip("v") + '"').encode() not in files["studio_update.py"].splitlines():
        raise ValueError("发布版本不匹配")
    return files


def install(root, state, files, desktop):
    if set(files) != {*SHARED, "requirements.txt"}:
        raise ValueError("文件清单不匹配")
    deps = files["requirements.txt"]
    if (hashlib.sha256(deps.replace(b"\r\n", b"\n")).hexdigest() != DEPENDENCIES_SHA256
            or (not desktop and deps.splitlines() != (root / "requirements.txt").read_bytes().splitlines())):
        raise ValueError("依赖发生变化，请通过新版源码更新")
    files = {name: files[name] for name in SHARED}
    backup = Path(tempfile.mkdtemp(prefix="mv-backup-", dir=state))
    with tempfile.TemporaryDirectory(dir=state) as work:
        changed = []
        for name, data in files.items():
            dest = root / name
            if dest.resolve() != dest or not dest.is_file():
                raise ValueError("安装路径检查失败")
            for folder in (backup, Path(work)):
                (folder / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(dest, backup / name)
            (Path(work) / name).write_bytes(data)
        try:
            for name in files:
                os.replace(Path(work) / name, root / name)
                changed.append(name)
            for name, data in files.items():
                if hashlib.sha256((root / name).read_bytes()).digest() != hashlib.sha256(data).digest():
                    raise ValueError("安装后校验失败")
            (state / "mv-restart").write_text(backup.name, encoding="ascii")
        except Exception:
            for name in reversed(changed):
                os.replace(backup / name, root / name)
            raise
    return backup.name


class _RestartGate:
    """Count entire write requests including streamed responses, across tabs."""
    def __init__(self, app, gate):
        self.app = app
        self.gate = gate

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] in ("HEAD", "GET", "OPTIONS")
                or scope["path"] == "/studio-service/restart"):
            return await self.app(scope, receive, send)
        with self.gate["guard"]:
            closing = self.gate["closing"]
            if not closing:
                self.gate["writers"] += 1
        if closing:
            return await JSONResponse({"detail": "后台正在重启，请稍后重试。"}, 503)(scope, receive, send)
        try:
            return await self.app(scope, receive, send)
        finally:
            with self.gate["guard"]:
                self.gate["writers"] -= 1


def attach_updates(app, upstream, auth, root, state, address, desktop=False):
    # Only this process is affected. Leave the external service on disk untouched.
    upstream._check_update_sync = lambda *a, **kw: {}
    app.router.routes[:] = [r for r in app.router.routes if not
                            getattr(r, "path", "").startswith(("/admin/update/", "/admin/repo/"))]
    app.openapi_schema = None
    lock = threading.Lock()
    instance = secrets.token_hex(16)
    gate = {"guard": threading.Lock(), "writers": 0, "closing": False}
    app.add_middleware(_RestartGate, gate=gate)

    def active():
        return upstream.GEN_LOCK.locked() or any(
            t.get("status") in ("queued", "pending", "processing", "running", "in_progress")
            for t in upstream.store.list_tasks(limit=sys.maxsize))

    def working():
        pool = getattr(upstream, "ACCOUNT_POOL", None)
        return active() or bool(getattr(pool, "busy_accounts", None))

    @app.get("/studio-service", include_in_schema=False)
    def service(_=Depends(auth)):
        return JSONResponse({"instance": instance,
                             "managed": hasattr(app.state, "studio_server"),
                             "busy": bool(gate["writers"] or working()),
                             "restarting": gate["closing"]}, headers={"Cache-Control": "no-store"})

    @app.post("/studio-service/restart", include_in_schema=False)
    def restart_service(request: Request, expected: str, _=Depends(auth)):
        if not request.client or request.client.host != "127.0.0.1" or request.headers.get("origin") != address:
            raise HTTPException(403, "请从本机工作台重启服务。")
        if expected != instance:
            raise HTTPException(409, "后台服务已切换，请重新检查状态。")
        server = getattr(app.state, "studio_server", None)
        if server is None:
            raise HTTPException(409, "请先通过 MuseVideo2API 启动器打开工作台。")
        if not lock.acquire(False):
            raise HTTPException(409, "已有更新或重启正在进行。")
        try:
            # Close admission before checking the engine. A second tab cannot
            # slip a new generation between the idle check and shutdown.
            with gate["guard"]:
                if gate["writers"]:
                    raise HTTPException(409, "正在处理请求，请结束后再重启。")
                gate["closing"] = True
            if working():
                raise HTTPException(409, "还有任务或账号操作正在进行，请结束后再重启。")
            # The supervisor only relaunches after a clean exit AND a changed
            # marker. Preserve the existing updater's backup and version files.
            (state / "mv-restart").write_text("restart-" + instance, encoding="ascii")
        except Exception as exc:
            with gate["guard"]:
                gate["closing"] = False
            lock.release()
            if isinstance(exc, HTTPException):
                raise
            raise HTTPException(503, "无法准备重启，后台仍在运行。请检查本机服务目录。") from exc
        # Windows can leave asyncio.Server.wait_closed() pending after a
        # connection reset. Only bound the drain once writes and jobs are
        # excluded. Uvicorn still invokes the normal engine shutdown hook.
        if server.config.timeout_graceful_shutdown is None:
            server.config.timeout_graceful_shutdown = 5
        server.should_exit = True
        return {"instance": instance, "restarting": True}

    @app.get("/studio-update", include_in_schema=False)
    def check(_=Depends(auth)):
        try:
            return latest()
        except Exception as exc:
            raise HTTPException(502, "无法读取 MuseVideo2API 正式版，请检查 GitHub 连接。") from exc

    @app.post("/studio-update", include_in_schema=False)
    def apply(tag: str, request: Request, _=Depends(auth)):
        if request.headers.get("origin") != address or request.client.host != "127.0.0.1":
            raise HTTPException(403)
        if not lock.acquire(False):
            raise HTTPException(409, "更新正在进行")
        try:
            info = latest()
            if not info["available"] or tag != info["tag"]:
                raise HTTPException(409, "版本已变化，请重新检查。")
            server = getattr(app.state, "studio_server", None)
            if server is None:
                raise HTTPException(409, "请通过工作台启动器打开后更新。")
            if working():
                raise HTTPException(409, "请等待任务结束后更新。")
            files = download(tag)
            # This POST owns one writer slot. Exclude other writers before replacing files.
            with gate["guard"]:
                if gate["writers"] != 1:
                    raise HTTPException(409, "正在处理其他请求，请稍后再更新。")
                gate["closing"] = True
            if working():
                raise HTTPException(409, "检测到新任务，已暂停更新。")
            backup = install(root, state, files, desktop)
        except Exception as exc:
            with gate["guard"]:
                gate["closing"] = False
            lock.release()
            if isinstance(exc, HTTPException):
                raise
            raise HTTPException(502, "工作台更新失败，未切换版本。请核对发布包和网络。") from exc

        if server.config.timeout_graceful_shutdown is None:
            server.config.timeout_graceful_shutdown = 5
        server.should_exit = True
        return {"backup": backup, "tag": tag}
