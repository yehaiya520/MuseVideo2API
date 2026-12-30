"""Offline UI smoke tests. No live service, credentials, or paid generation."""
from pathlib import Path
from urllib.parse import urlsplit
import sys
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
capture='--screenshots' in sys.argv
def run():
    posts=[]
    task={'progress':40,'status':'processing','kind':'video','attempt':1}
    statuses=['running','in_progress','queued','success','done','canceled','error']
    records=[dict(id=str(i),kind='video',status=v,prompt='demo '+v,created_at=100+i) for i,v in enumerate(statuses)]
    errors=[]
    def route(r):
        path=urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f=root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():return r.fulfill(path=str(f))
        if r.request.method=='POST':
            posts.append(r.request.post_data_json)
            return r.fulfill(json={'id':'demo'})
        if path=='/v1/videos/demo':
            return r.fulfill(json=task)
        if path=='/admin/tasks':return r.fulfill(json={'tasks':records})
        if path=='/readyz':return r.fulfill(json={'accounts':1})
        return r.fulfill(json={'media':[],'accounts':[],'tasks':[],'config':{},'paths':{},'queue_timeout':3600,'studio':'2.1.1','delivery':'v2','ffmpeg':True})
    with sync_playwright() as pl:
        b=pl.chromium.launch(channel='chrome',headless=True)
        c=b.new_context(viewport={'width':1440,'height':884})
        c.route('**/*',route)
        p=c.new_page()
        p.set_default_timeout(5000)
        p.on('pageerror',lambda e: errors.append(str(e)))
        p.add_init_script('''if(!sessionStorage.qa){
            localStorage['mv.preferences']='{';
            localStorage['mv.chat.memory']='{"brief":12}';
            sessionStorage['mv.job']='{"trace":0}';
            sessionStorage.qa='1'
        }''')
        p.goto('http://127.0.0.1:18610/studio/')
        p.wait_for_selector('#mvOnline.ok')
        p.click('#mvUse')
        assert p.input_value('#mvPrompt')
        p.click('#mvBookmark')
        p.click('#mvPrompts')
        assert '我的收藏' in p.inner_text('.shelf')
        p.click('#mvClose')
        if capture:
            p.evaluate("document.querySelector('#notice').hidden=true")
            p.screenshot(path=str(root/'docs/studio.png'))
        for w in (1440,1024,768,390,320):
            p.set_viewport_size({'width':w,'height':884})
            for name in ('chat','pool','cookie','tasks','media','settings','docs','studio'):
                if w<=850:p.click('#navToggle')
                p.click('[data-t='+name+']')
                assert p.is_visible('#'+('studioMain' if name=='studio' else 'tab-'+name))
                assert p.evaluate('document.body.scrollWidth')<=w,(name,w)
        p.set_viewport_size({'width':1440,'height':884})
        p.click('[data-t=tasks]')
        p.wait_for_selector('#taskBody tr')
        for status,count in [('processing',2),('completed',2),('failed',1),('cancelled',1),('queued',1)]:
            p.select_option('#taskStatusFilter',status)
            assert p.locator('#taskBody tr').count()==count
            if status in ('queued','processing'):
                assert not p.locator('#taskBody [data-task-id]').count()
        p.click('[data-t=settings]')
        p.click('#savePref')
        assert p.evaluate("JSON.parse(localStorage['mv.preferences']).time===0")
        p.click('[data-t=studio]')
        # Hold a task response until another dialog has already opened.
        p.evaluate('''()=>{
          const request=window.fetch;
          window.fetch=(url,...args)=>{
            if(url==='/admin/tasks')return new Promise(resolve=>{
              window.resolveJobs=()=>resolve(new Response(JSON.stringify({tasks:[]})))
            });
            return request(url,...args)
          };
          window.restoreFetch=()=>window.fetch=request
        }''')
        p.click('#mvTasks')
        p.wait_for_function('!!window.resolveJobs')
        p.click('#mvClose')
        p.click('#mvPrompts')
        p.evaluate('resolveJobs();restoreFetch()')
        p.wait_for_selector('#mvBody .shelf')
        assert '我的收藏' in p.inner_text('#mvBody')
        p.click('#mvClose')
        # Double-click an item, then select a second one while the first is
        # loading. Never close a newly opened dialog or submit without refs.
        p.evaluate('''()=>{
          const request=window.fetch;
          const image=()=>new Response(new Blob(['test']),{headers:{'content-type':'image/png'}});
          window.fetch=(url,...args)=>{
            if(url==='/first')return new Promise(resolve=>window.finishLoad=()=>resolve(image()));
            if(url==='/second')return Promise.resolve(image());
            return request(url,...args)
          };
          window.restoreFetch=()=>window.fetch=request;
          for(const url of ['/first','/first','/second'])window.mvReuse({name:url.slice(1)+'.png',url,kind:'image'})
        }''')
        assert p.is_disabled('#mvGo')
        p.keyboard.press('Control+Enter')
        p.click('#mvPrompts')
        p.evaluate('finishLoad()')
        p.wait_for_selector('#mvGo:enabled')
        assert p.is_visible('#mvModal') and not posts
        assert p.locator('#mvRefs .thumb').evaluate_all('els=>els.map(e=>e.title)')==['预览 first.png','预览 second.png']
        p.evaluate('restoreFetch()')
        p.click('#mvClose')
        p.once('dialog',lambda d:d.accept())
        p.click('#mvClear')
        assert not p.locator('#mvRefs .thumb').count()
        assert '图片' in p.evaluate("mvStage({kind:'image',progress:50})[0]")
        p.click('#mvPresets button[value="5"]')
        p.click('#mvGo')
        p.keyboard.press('Control+Enter')
        p.locator('#mvBusy b').filter(has_text='已收到').wait_for()
        p.reload()
        p.locator('#mvBusy b').filter(has_text='已收到').wait_for()
        assert len(posts)==1 and posts[0]['duration']==5 and 'aspect_ratio' not in posts[0]
        if capture:
            p.locator('.monitor').screenshot(path=str(root/'docs/progress.png'))
        assert p.input_value('#prefTime')==''
        task.update(status='done',result={})
        p.get_by_role('button',name='继续查询',exact=True).wait_for()
        assert p.evaluate('JSON.parse(sessionStorage["mv.job"]).id')=='demo'
        task.update(status='canceled')
        p.get_by_role('button',name='继续查询',exact=True).click()
        p.locator('#mvError').filter(has_text='任务已取消').wait_for()
        assert len(posts)==1 and not p.evaluate('sessionStorage["mv.job"]')
        assert not errors,errors
        print('40 viewport/page checks, prompt shelf, submit, reload and deduplication OK')
        b.close()
if __name__=='__main__':run()
