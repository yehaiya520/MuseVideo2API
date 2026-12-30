"""Browser recovery tests. Never connect to Muse or submit paid jobs."""
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


def run(root):
    failures, posts = [], []
    def serve(r):
        path=urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f=root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():return r.fulfill(path=str(f))
        if r.request.method=='POST':
            posts.append(path)
            return r.fulfill(json=dict(id='job-1'))
        if path=='/v1/videos/job-1':
            return r.fulfill(json=dict(status='completed',result=dict(url='/v1/media/clip.mp4')))
        r.fulfill(json=dict(media=[],tasks=[],accounts=[],paths={},config={}))

    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',headless=True)
        p=b.new_page(viewport=dict(width=1400,height=800))
        p.set_default_timeout(4500)
        p.on('pageerror',lambda e:failures.append(str(e)))
        p.route('**/*',serve)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc [data-act=send]:enabled')
        p.evaluate(r"""()=>{
            const original=window.fetch;
            window.fetch=(url,opts)=>{
              if(!String(url).endsWith('/studio-chat/turn'))return original(url,opts);
              const chunks=[{content:'草案'}, {mv_replace:'最终修订'}, {content:'，保留这一句。'}];
              return Promise.resolve(new Response(new ReadableStream({start(c){
                c.enqueue(new TextEncoder().encode(chunks.map(delta=>'data: '+
                  JSON.stringify({choices:[{delta}]})+'\n\n').join('')))
              }}),{headers:{'content-type':'text/event-stream'}}))
            }
        }""")
        p.fill('.mc textarea','写一份计划')
        p.press('.mc textarea','Enter')
        p.get_by_text('最终修订，保留这一句。',exact=True).first.wait_for()
        p.fill('.mc textarea','等本轮结束再发')
        for _ in range(2):
            p.reload()
            p.wait_for_selector('.mc [data-act=send]:enabled')
            message=p.locator('.mc-row:last-child').inner_text()
            assert '最终修订，保留这一句。' in message and '草案' not in message and '中断' in message,message
            assert p.input_value('.mc textarea')=='等本轮结束再发'
            assert not posts
        # Fail storage after the server accepted a task. Tracking must continue.
        p.click('[data-t=studio]')
        p.evaluate("""()=>{
          const write=Storage.prototype.setItem;
          Storage.prototype.setItem=function(key,value){
            if(key==='mv.job'||(key.startsWith('mv.active.')&&JSON.parse(value).id))
              throw new DOMException('full','QuotaExceededError');
            return write.call(this,key,value)
          }
        }""")
        p.fill('#mvPrompt','生成一段清晨的湖面视频')
        p.click('#mvGo')
        p.locator('#mvStatus').filter(has_text='已完成').wait_for()
        assert posts==['/v1/videos'] and not failures,(posts,failures)
        b.close()
        print('OK recovery',root)


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1])
