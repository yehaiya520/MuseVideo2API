"""MuseVideo2API release updater. Never install anything into the service tree."""
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from fastapi import Depends, HTTPException, Request

VERSION = "2.4.0"
SLUG = "yehaiya520/MuseVideo2API"
API = "https://api.github.com/repos/" + SLUG
RELEASES = "https://github.com/" + SLUG + "/releases"
SHARED = ("studio_update.py", "random_prompt.py", "chat_documents.py", "continuation.py", "reply_stream.py", "reply_widgets.py", "delivery.py", "public/conversation.css",
          "public/conversation.js", "public/mark.ico", "public/mark.svg", "public/nailong.png", "public/nailong-work.png",
          "public/studio.js", "public/studio.css", "public/landscape.js", "public/upgrade.js")
SOURCE = ("public/atelier.css", "public/index.html", "public/navigation.js", "host.py")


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


def download(tag, desktop):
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
        for name in SHARED + (() if desktop else SOURCE) + ("requirements.txt",):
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
    deps = files.pop("requirements.txt")
    if not desktop and deps.splitlines() != (root / "requirements.txt").read_bytes().splitlines():
        raise ValueError("依赖发生变化，请通过新版安装包更新")
    if set(files) != set(SHARED + (() if desktop else SOURCE)):
        raise ValueError("文件清单不匹配")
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
            (state / "mv-restart").write_text(backup.name, encoding="ascii")
        except Exception:
            for name in reversed(changed):
                os.replace(backup / name, root / name)
            raise
    return backup.name


def attach_updates(app, upstream, auth, root, state, address, desktop=False):
    # Only this process is affected. Leave the external service on disk untouched.
    upstream._check_update_sync = lambda *a, **kw: {}
    app.router.routes[:] = [r for r in app.router.routes if not
                            getattr(r, "path", "").startswith(("/admin/update/", "/admin/repo/"))]
    app.openapi_schema = None
    lock = threading.Lock()

    def active():
        return upstream.GEN_LOCK.locked() or any(
            t.get("status") in ("queued", "processing", "running", "in_progress")
            for t in upstream.store.list_tasks(500))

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
            if active():
                raise HTTPException(409, "请等待任务结束后更新。")
            files = download(tag, desktop)
            if active():
                raise HTTPException(409, "检测到新任务，已暂停更新。")
            backup = install(root, state, files, desktop)
        except Exception as exc:
            lock.release()
            if isinstance(exc, HTTPException):
                raise
            raise HTTPException(502, "工作台更新失败，未切换版本。请核对发布包和网络。") from exc

        def restart():
            time.sleep(1)
            while active():
                time.sleep(2)
            os._exit(0)

        threading.Thread(target=restart, daemon=True).start()
        return {"backup": backup, "tag": tag}
