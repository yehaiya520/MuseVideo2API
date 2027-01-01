"""End-to-end chat stress cases. All HTTP is intercepted, including media."""
from pathlib import Path
import sys
import os
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


def run(root):
    errors, posts = [], []
    stress=os.getenv('MV_TEST_STRESS')=='1'
    burst,history=(20000,3000) if stress else (2000,500)

    def serve(route):
        path=urlsplit(route.request.url).path
        if path.startswith('/studio/'):
            file=root/'public'/(path.split('/')[-1] or 'index.html')
            if file.is_file():
                return route.fulfill(path=str(file))
        if route.request.method=='POST':
            posts.append(path)
        route.fulfill(json=dict(media=[],tasks=[],accounts=[],paths={},config={}))

    with sync_playwright() as pl:
        b=pl.chromium.launch(channel='chrome',headless=True)
        p=b.new_page(viewport=dict(width=1180,height=820))
        p.set_default_timeout(7000)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.route('**/*',serve)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc [data-act=send]:enabled')
        p.evaluate(r"""burst=>{
          const orig=window.fetch,enc=new TextEncoder();
          const event=d=>'data: '+JSON.stringify({choices:[{delta:d}]})+'\r\n\r\n';
          // Windows wall clocks can repeat a millisecond or go backwards.
          const wall=Date.now();Date.now=()=>wall;
          window.calls=0;window.changes=0;
          new MutationObserver(records=>{
            for(const r of records)for(const n of r.addedNodes)
              if(n.classList?.contains('mc-text'))changes++
          }).observe(document.querySelector('.mc-list'),{childList:true,subtree:true});
          window.fetch=(url,opts)=>{
            if(!String(url).endsWith('/studio-chat/turn'))return orig(url,opts);
            calls++;
            if(calls===6)return Promise.resolve(new Response('{invalid',{headers:{'content-type':'application/json'}}));
            if(calls===7)return Promise.resolve(Response.json({error:{message:'上游拒绝原文'}}));
            return Promise.resolve(new Response(new ReadableStream({start(c){
              const send=s=>c.enqueue(enc.encode(s));
              if(calls===1){
                send(event({content:'旧版本'})+event({mv_replace:'终稿'})+event({content:'甲'}).repeat(burst)+'data: [DONE]\n\n'+event({content:'尾噪'}));
                // A proxy keeps the socket alive after the terminal event.
              }else if(calls===2){
                const bytes=enc.encode(event({content:'第一段😊'})+event({content:'，第二段。'})+'data: [DONE]');
                for(let i=0;i<bytes.length;i+=2)c.enqueue(bytes.slice(i,i+2));
                c.close()
              }else if(calls===3){
                send(event({content:'先保存这句'})+'data: {broken}\n\n');
                c.close()
              }else if(calls===4){
                send(event({content:'暂停前的最新内容'}));
                opts.signal.addEventListener('abort',()=>c.error(opts.signal.reason),{once:true})
              }else{
                send(event({content:'确认恢复'})+'data: [DONE]\n\n');c.close()
              }
            },cancel(){window.released=true}}),{headers:{'content-type':'text/event-stream'}}))
          }
        }""",burst)

        def send(text):
            p.fill('.mc textarea',text)
            p.press('.mc textarea','Enter')

        p.evaluate('window.t0=performance.now()')
        send('长回复')
        p.wait_for_selector('.mc-row:last-child .mc-rich')
        delay,changes=p.evaluate('[performance.now()-t0,changes]')
        print(f'burst {burst}: {delay:.0f} ms / {changes} DOM additions',flush=True)
        assert p.locator('.mc-rich').last.inner_text()=='终稿'+'甲'*burst
        assert changes<30 and delay<3000
        p.wait_for_function('window.released===true')
        send('跨字节')
        p.get_by_text('第一段😊，第二段。',exact=True).first.wait_for()
        send('异常回复')
        p.locator('.mc-row:last-child').filter(has_text='回复数据不完整').wait_for()
        assert '先保存这句' in p.locator('.mc-row').last.inner_text()
        send('请求停止')
        p.locator('.mc-row:last-child').filter(has_text='暂停前的最新内容').wait_for()
        p.click('.mc [data-act=send]')
        p.locator('.mc-row:last-child').filter(has_text='已停止接收回复').wait_for()
        assert '暂停前的最新内容' in p.locator('.mc-row').last.inner_text()
        send('正常输入')
        p.wait_for_selector('.mc-row:last-child .mc-rich')
        send('响应异常')
        p.locator('.mc-row:last-child').filter(has_text='回复格式异常').wait_for()
        send('上游反馈')
        p.locator('.mc-row:last-child').filter(has_text='上游拒绝原文').wait_for()
        assert p.evaluate('calls')==7
        assert p.evaluate("new Set([...document.querySelectorAll('.mc-row[id]')].map(e=>e.id)).size") == 14
        p.evaluate("""async size=>{
          const db=await new Promise(ok=>{const op=indexedDB.open('mv-main-conversation');op.onsuccess=()=>ok(op.result)});
          const tx=db.transaction('turns','readwrite'),s=tx.objectStore('turns');
          // IndexedDB can still hold an old file when the last removal was interrupted.
          s.put({time:'draft:'+sessionStorage['mv.chat.tab'],refs:[{kind:'image',name:'stale.png',url:'/v1/media/stale.png'}]});
          for(let i=1;i<=size;i++)s.put({time:i,kind:'chat',prompt:'历史提问 '+i+' 号',answer:'历史回复 '+i+' 号'});
          s.put({time:3001,kind:'video',prompt:'红字记录',error:'未确认送达',receipt:{state:'unconfirmed',text:'未确认送达'}});
          s.put({time:3002,kind:'chat',prompt:'补充测试',answer:'正文',followups:[{state:'unknown',text:'保留的追加内容'}]});
          s.put({time:3003,kind:'chat',prompt:'坏字段',answer:'有效正文',nativeHistory:[null],params:{},attachments:[null],widgets:[null]});
          await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""",history)
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        delay=p.evaluate('performance.now()')
        assert p.locator('#turn-3003-0').inner_text().find('有效正文')!=-1
        assert delay<5000
        assert p.locator('.mc-strip').is_hidden()
        assert p.get_by_text('上游拒绝原文',exact=True).count()==1
        p.keyboard.press('Control+k')
        p.wait_for_selector('.mc-search input')
        hits=p.locator('.mc-hits button')
        print(f'history recovery: {delay:.0f} ms / initial search nodes: {hits.count()}',flush=True)
        assert hits.count()==61
        p.click('.mc-hits .mc-more')
        assert hits.count()==121
        p.fill('.mc-search input','历史回复')
        assert hits.count()==61 and p.locator('.mc-hits').evaluate('el=>el.scrollTop')==0
        assert f'60 / {history}' in p.inner_text('.mc-search-count')
        p.set_viewport_size(dict(width=320,height=600))
        assert p.locator('.mc-search').evaluate('el=>el.scrollWidth<=el.clientWidth')
        p.set_viewport_size(dict(width=1180,height=820))
        for text,target in [('历史回复 1 号','1-0'),('历史提问 260 号','260-1'),(f'历史回复 {history} 号',f'{history}-0'),
                            ('未确认送达','3001-1'),('保留的追加内容','3002-1')]:
            if not p.locator('.mc-search input').count():
                p.keyboard.press('Control+k')
            p.fill('.mc-search input',text)
            assert hits.count()==1,(text,hits.count())
            hits.first.click()
            p.wait_for_selector('.mc-search',state='detached')
            visible=p.locator('#turn-'+target).evaluate('el=>{const r=el.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0}')
            assert visible,target
        assert not errors and not posts,(errors,posts)
        print('PASS incremental response, interruption, history and search')
        b.close()


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1])
