"""Check or migrate a stopped Windows desktop install from this source tree."""
import argparse
import hashlib
import os
from pathlib import Path
import socket

import studio_update as updater

ROOT = Path(__file__).resolve().parent


def runtime_files(root=ROOT):
    expected = {p.name for p in root.glob("*.py")} - {"setup_studio.py", "sync_runtime.py"}
    expected.update(p.relative_to(root).as_posix() for p in (root/"public").rglob("*") if p.is_file())
    mismatch = expected.symmetric_difference(updater.SHARED)
    if mismatch or len(expected) != len(updater.SHARED):
        raise ValueError(f"运行文件清单与源码不符 {sorted(mismatch)}")
    files = {}
    for name in (*updater.SHARED, "requirements.txt"):
        path = root/name
        if path.resolve() != path:
            raise ValueError(f"不能使用链接文件 {name}")
        data = path.read_bytes()
        if name.endswith(".py"):
            compile(data, name, "exec")
        files[name] = data
    return files


def differences(target, files):
    for name in updater.SHARED:
        path = target/name
        if not path.is_file() or path.resolve() != path:
            yield name
        elif hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(files[name]).digest():
            yield name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="备份并同步已停止的本机桌面版")
    args = parser.parse_args()
    local = Path(os.environ["LOCALAPPDATA"]).resolve()
    target = local/"MuseVideo2API"
    if (target == ROOT or not (target/"host.py").is_file() or target.resolve() != target
            or (target/"setup_studio.py").exists() or (target/".local").exists()
            or not (local/"Muse2API"/"muse2api-main"/"app.py").is_file()):
        parser.error("未找到独立的本机桌面安装目录。")
    files = runtime_files()
    changed = list(differences(target, files))
    if changed and args.apply:
        for port in {18610, int(os.getenv("MV_LOCAL_PORT", "18610"))}:
            with socket.socket() as guard:
                try:
                    guard.bind(("127.0.0.1", port))
                except OSError:
                    parser.error(f"端口 {port} 已占用。请在后台服务停止后同步。")
        backup = updater.install(target, target, files, desktop=True)
        print("已备份到", target/backup)
        changed = list(differences(target, files))
    if changed:
        raise SystemExit("文件缺失或不一致\n" + "\n".join(changed))
    print(f"{updater.VERSION} · {len(updater.SHARED)} 个运行文件 SHA-256 全部一致")


if __name__ == "__main__":
    main()
