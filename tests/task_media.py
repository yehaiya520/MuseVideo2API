"""Exercise real playback and navigation from the workbench, without a Muse account."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from io import BytesIO
from pathlib import Path
import sys
import time
import wave
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


@contextmanager
def origin(clip):
    # Browser downloads bypass page.route. Serve just the test MP4 on loopback.
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != '/v1/media/film.mp4':
                return self.send_error(404)
            data = clip.read_bytes()
            headers = {'Accept-Ranges':'bytes'}
            requested = self.headers.get('range')
            if requested:
                start, end = requested.split('=')[1].split('-')
                first, last = int(start), min(int(end) if end else len(data)-1,len(data)-1)
                headers['Content-Range'] = f'bytes {first}-{last}/{len(data)}'
                data = data[first:last+1]
            headers['Content-Length'] = str(len(data))
            self.send_response(206 if requested else 200)
            self.send_header('Content-Type', 'video/mp4')
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            try:
                self.wfile.write(data)
            except ConnectionError:
                pass

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()
            worker.join()


def run(root, clip, capture=None):
    sound = BytesIO()
    with wave.open(sound, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(bytes(160000))
    command = 'cd ~/workspace/video-projects/scene-01 && ffmpeg -y -v error -ss 17 -i audio16k.wav -t 10 seg17.wav'
    text = '[0.00-1.00] 风声\n[1.00-3.00] 天亮了\n[3.00-7.00] 太阳出来了\n[7.00-10.00] 上山吧'
    steps = ['已开始', '委托子代理生成视频', '已完成', '子智能体 01', '创建第1集视频素材',
             '提取并转录音频 seg17.wav', '读取帧 1.jpg', '读取帧 1.jpg', '读取帧 9.jpg']
    images = [dict(kind='image', url=f'/v1/media/frame{i}.png') for i in range(7)]
    unsafe = [dict(kind='image', url=u) for u in ['https://example.org/bad.png', 'javascript:alert(1)',
              '/v1/media/%2e%2e%2fsecret', '/studio/index.html']]
    def info(i, body, assets=()):
        return dict(index=i, label=steps[i], body=body, assets=list(assets))
    report = ('在 `~/workspace/video-projects/scene-01` 目录下执行了 FFmpeg 音频分割和转录。\n\n'
              '命令：\n\nbash\n\n```\n'+command+'\n```\n结果：\n'
              '- FFmpeg 成功创建了 `seg17.wav`，时长 10 秒。\n'
              '- 转录脚本处理 `seg17.wav`，语言识别为中文。\n'
              '- 转录文本（10 秒）包括：\n```\n'+text+'\n```\n- 命令退出码为 0，操作完成。')
    details = [info(2, '第1集视频已完成。', images[:5]+unsafe),
               info(4, '生成第1集视频\n\n结果：\n- 状态 `ok`\n- 文件类型：视频\n- 路径：`workspace/film.mp4`'),
               info(5, report, [dict(kind='audio', url='/v1/media/audio.wav')]),
               info(6, '第一次检查', images[:1]), info(7, '第二次检查', images[1:2]),
               info(8, '此帧已过期', [dict(kind='image', url='/v1/media/missing.png')])]
    task = dict(id='film', prompt='生成第1集视频', kind='video', created_at=time.time(),
                status='completed', result={'url':'/v1/media/film.mp4'}, account='12345678abcdef',
                mv_activity=dict(title='生成第1集视频', steps=steps, details=details, assets=images[4:]))
    errors, external = [], []
    def serve(route):
        u = urlsplit(route.request.url)
        if u.hostname != '127.0.0.1':
            external.append(u.hostname)
            return route.abort()
        path = u.path
        if path.startswith('/studio/'):
            f = root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return route.fulfill(path=str(f))
        if path == '/v1/media/film.mp4':
            return route.continue_()
        if path == '/v1/media/audio.wav':
            return route.fulfill(content_type='audio/wav', body=sound.getvalue())
        if path.endswith('missing.png'):
            return route.fulfill(status=404)
        if path.endswith('.png'):
            return route.fulfill(content_type='image/svg+xml', body='<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"><rect width="320" height="180" fill="#735b56"/></svg>')
        route.fulfill(json=dict(tasks=[task], accounts=[], media=[], paths={}, config={}))
    with origin(clip) as base, sync_playwright() as pw:
        b = pw.chromium.launch(channel='msedge', headless=True)
        p = b.new_page(viewport=dict(width=1152,height=740), color_scheme='dark',
                       permissions=['clipboard-read','clipboard-write'])
        p.set_default_timeout(5000)
        p.route('**/*', serve)
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.goto(base+'/studio/')
        p.click('[data-t=chat]')
        if not p.locator('.mc-side').is_visible():
            p.locator('.mc-shortcuts button').first.click()
        p.locator('.mc-task').first.click()
        assert p.inner_text('.mc-summary h2')=='摘要'
        assert p.locator('.mc-tiles.image .mc-tile').count()==4
        assert p.inner_text('.mc-tiles b')=='+4'
        assert p.locator('.mc-tiles.video video').count()==1
        p.locator('.mc-tiles.image button').last.click()
        assert p.get_attribute('.mc-film img','src').endswith('frame0.png')
        p.click('.mc-next')
        assert p.get_attribute('.mc-film img','src').endswith('frame1.png')
        p.keyboard.press('ArrowLeft')
        p.click('.mc-back')
        assert p.get_attribute('.mc-film img','src').endswith('frame6.png')
        p.keyboard.press('Escape')
        assert p.is_visible('.mc-detail') and p.is_visible('.mc-side')
        def pick(label):
            p.locator('.mc-step-label').filter(has_text=label).first.click()
        pick(steps[1])
        assert not p.locator('.mc-gallery').count()
        pick(steps[4])
        assert p.locator('.mc-report li').count()==3 and p.is_visible('.mc-tiles.video')
        assert p.inner_text('.mc-origin-note')=='本轮成片'
        p.click('.mc-tiles.video button')
        p.wait_for_function("document.querySelector('.mc-film video')?.currentTime > 0")
        p.click('.mc-toggle')
        assert p.eval_on_selector('.mc-film video','e=>e.paused')
        p.click('.mc-hud button')
        assert p.eval_on_selector('.mc-film video','e=>e.muted')
        p.locator('.mc-hud input').evaluate("e=>{e.value=500;e.dispatchEvent(new Event('input'))}")
        p.wait_for_function("Math.abs(document.querySelector('.mc-film video').currentTime-2)<0.3")
        p.click('.mc-dots')
        with p.expect_download() as out:
            p.click('.mc-film-menu a')
        assert out.value.path().read_bytes()==clip.read_bytes()
        p.keyboard.press('Escape')
        p.click('.mc-exit')
        assert p.inner_text('.mc-summary h2')==steps[4]
        pick(steps[5])
        assert p.locator('.mc-tiles').count()==0 and p.locator('.mc-command').count()==2
        assert p.locator('.mc-command .cmd').first.inner_text()=='cd'
        assert p.locator('.mc-command pre').last.inner_text()==text
        assert p.locator('.mc-command pre').first.inner_text()==command
        if capture:
            p.screenshot(path=str(capture/'task-shot-audio.png'))
        p.locator('.mc-command button').first.click()
        assert p.evaluate('navigator.clipboard.readText()')==command
        with p.expect_download() as out:
            p.locator('.mc-command button').last.click()
        assert out.value.path().read_text(encoding='utf8')==text
        p.eval_on_selector('.mc-summary audio', 'a=>a.play()')
        p.wait_for_function("document.querySelector('.mc-summary audio').currentTime>0")
        p.locator('.mc-step-label').filter(has_text=steps[6]).last.click()
        assert '第二次检查' in p.inner_text('.mc-summary')
        assert p.get_attribute('.mc-tiles img','src').endswith('frame1.png')
        pick(steps[8])
        p.click('.mc-lost')
        p.wait_for_selector('.mc-screen>button')
        p.click('.mc-exit')
        # A historical record has the final file but no step narrative.
        details[1]['body']=''
        task['result']['bytes']=clip.stat().st_size
        p.keyboard.press('Escape')
        p.reload()
        p.click('[data-t=chat]')
        p.locator('.mc-task').first.click()
        pick(steps[4])
        p.wait_for_function("document.querySelector('.mc-facts')?.innerText.includes('分辨率')")
        facts=p.inner_text('.mc-facts')
        assert '本机文件信息' in facts and f'{clip.stat().st_size:,} 字节' in facts and '4 秒' in facts
        p.set_viewport_size(dict(width=360,height=640))
        p.emulate_media(color_scheme='light')
        p.wait_for_selector('.mc-mobile-sub')
        pick(steps[5])
        assert p.is_visible('.mc-steps .mc-command')
        assert p.eval_on_selector('.mc-steps','e=>e.scrollWidth<=e.clientWidth')
        p.keyboard.press('Escape')
        assert p.is_visible('.mc-side') and not external and not errors, (external,errors)
        b.close()
    print('PASS task gallery, step isolation, navigation, media controls, code, downloads and compact layout')


if __name__=='__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv)>3 else None)
