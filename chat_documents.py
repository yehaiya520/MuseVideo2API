"""Bounded text extraction for chat attachments, without writing user files to disk."""
import io
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

MAX_FILE = 40 * 1024 * 1024
MAX_TEXT = 24000


def extract(data, kind):
    if kind == 'pdf':
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 80:
            raise ValueError
        for page in reader.pages:
            yield page.extract_text()
    elif kind == 'docx':
        with zipfile.ZipFile(io.BytesIO(data)) as doc:
            info = doc.getinfo('word/document.xml')
            if info.file_size > 8 * 1024 * 1024:
                raise ValueError
            xml = doc.read(info)
        if b'<!DOCTYPE' in xml.upper() or b'\0' in xml:
            raise ValueError
        ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        for paragraph in ElementTree.fromstring(xml).iter(ns + 'p'):
            yield ''.join(n.text or '' for n in paragraph.iter(ns + 't'))


def body(data, kind):
    lines, size = [], 0
    for part in extract(data, kind):
        line = part.strip()
        if not line:
            continue
        size += len(line) + 1
        if size > MAX_TEXT:
            raise OverflowError
        lines.append(line)
    return '\n'.join(lines)


def attach_documents(app, auth):
    from fastapi import Depends, HTTPException, Request
    from starlette.concurrency import run_in_threadpool
    import threading

    gate = threading.BoundedSemaphore(2)

    @app.post('/studio-document/{kind}', include_in_schema=False)
    async def document(kind: str, request: Request, _=Depends(auth)):
        if kind not in ('pdf', 'docx'):
            raise HTTPException(400, '不支持的文档类型。')
        if not gate.acquire(False):
            raise HTTPException(429, '正在读取其他文档，请稍后再试。')
        try:
            data = bytearray()
            async for chunk in request.stream():
                if len(data) + len(chunk) > MAX_FILE:
                    raise HTTPException(413, '文档不能超过 40 MiB。')
                data.extend(chunk)
            try:
                proc = await run_in_threadpool(
                    subprocess.run, [sys.executable, '-I', str(Path(__file__).resolve()), kind],
                    input=bytes(data), capture_output=True, timeout=12,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            except subprocess.TimeoutExpired:
                raise HTTPException(422, '文档解析超时，请分段上传。')
            if proc.returncode == 2:
                raise HTTPException(422, '文档正文超过 24000 字，请分段上传。')
            if proc.returncode or not proc.stdout.strip():
                raise HTTPException(422, '无法提取正文。请确认文件未加密，PDF 不超过 80 页。扫描件请上传页面截图。')
            return {'text': proc.stdout.decode('utf-8')}
        finally:
            gate.release()


if __name__ == '__main__':
    try:
        sys.stdout.buffer.write(body(sys.stdin.buffer.read(), sys.argv[1]).encode('utf-8'))
    except OverflowError:
        sys.exit(2)
    except Exception:
        sys.exit(1)
