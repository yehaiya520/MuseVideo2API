"""Bootstrap the source distribution. Runtime files stay outside tracked code."""
from pathlib import Path
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".local"
ENGINE = STATE / "muse2api-main"
REVISION = "05343edb9cc556b00d2018c1ad539d434cac4ec6"
ARCHIVE = f"https://codeload.github.com/czg86389-hub/muse2api/zip/{REVISION}"
DIGEST = "f09e689e0e520c2afcaeae50c82c8627e788eaa756fecfb075ce7dfb28116a36"


def install_service():
    if ENGINE.exists():
        if not (ENGINE / "app.py").is_file() or not (ENGINE / "LICENSE").is_file():
            raise RuntimeError("服务目录不完整。请先备份 .local，勿覆盖已有数据。")
        return
    print("获取并校验独立的本机生成服务…", flush=True)
    with urllib.request.urlopen(ARCHIVE, timeout=90) as response:
        data = response.read(32 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("生成服务压缩包校验失败，已中止。")
    with tempfile.TemporaryDirectory(dir=STATE) as work:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            z.extractall(work)
        folder = Path(work) / ("muse2api-" + REVISION)
        for name in ["app.py", "engine.py", "LICENSE", "extension/manifest.json"]:
            if not (folder / name).is_file():
                raise RuntimeError("缺少服务文件 " + name)
        folder.rename(ENGINE)


def setup():
    if os.name != "nt" or sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise RuntimeError("请使用 Windows 64 位版 Python 3.12。")
    if sys.prefix == sys.base_prefix:
        raise RuntimeError("请双击 Start.cmd，使用隔离环境启动。")
    STATE.mkdir(exist_ok=True)
    deps = ROOT / "requirements.txt"
    marker = Path(sys.prefix) / ".studio-deps"
    digest = hashlib.sha256(deps.read_bytes()).hexdigest()
    if not marker.exists() or marker.read_text() != digest:
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                        "-r", str(deps)], check=True)
        marker.write_text(digest)
    install_service()
    import imageio_ffmpeg
    ffmpeg = Path(sys.executable).with_name("ffmpeg.exe")
    if not ffmpeg.exists() and not shutil.which("ffmpeg"):
        shutil.copyfile(imageio_ffmpeg.get_ffmpeg_exe(), ffmpeg)
    subprocess.run([sys.executable, str(ROOT / "host.py"), *sys.argv[1:]], check=True)


if __name__ == "__main__":
    setup()
