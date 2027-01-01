"""Dense task histories and server-only inbox entries, with deterministic late polls."""
from pathlib import Path
from urllib.parse import urlsplit
import os
import time
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
now = time.time()
errors = []
stress = os.getenv('MV_TEST_STRESS')=='1'
steps = 720 if stress else 240
local = 3000 if stress else 1000
tasks = [
    dict(id=str(i), prompt=f'任务 {i}', kind='image', account=f'owner{i}',
         created_at=now-i, status='completed',
         mv_activity=dict(steps=[f'步骤 {j}' for j in range(steps)],
                          details=[dict(index=j,label=f'步骤 {j}',body=f'报告 {i}/{j}') for j in range(0,steps,12)]))
    for i in range(200)
]
tasks[0]['result'] = dict(url='/v1/media/current.png')
tasks[1].update(kind='video',video=dict(url='/v1/media/old.mp4'))
tasks[2]['mv_activity']['details'][0]['assets'] = [dict(kind='image',url='/v1/media/only.png')]
tasks[3]['url'] = '/v1/media/early.png'
tasks[4]['data'] = [dict(url='/v1/media/a.png'),dict(url='/v1/media/b.png')]
tasks[5]['mv_activity']['steps'][1]='搜索资料'
tasks[6]['mv_activity']['history']=[dict(title='上次尝试',steps=['已开始','已完成'])]

def serve(r):
    path=urlsplit(r.request.url).path
    if path.startswith('/studio/'):
        f=root/'public'/(path.split('/')[-1] or 'index.html')
        if f.is_file():
            return r.fulfill(path=str(f))
    if path.startswith('/v1/media/'):
        if path.endswith('.mp4'):
            return r.fulfill(status=404)
        return r.fulfill(content_type='image/svg+xml',body='<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"/>')
    r.fulfill(json=dict(accounts=[], tasks=tasks if path=='/admin/tasks' else [], media=[], paths={}, config={}))

with sync_playwright() as pw:
    b=pw.chromium.launch(channel='chrome',headless=True)
    p=b.new_page(viewport=dict(width=1500,height=900),reduced_motion='reduce')
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.route('**/*',serve)
    p.set_default_timeout(5500)
    p.goto('http://127.0.0.1:18610/studio/')
    p.click('[data-t=chat]')
    p.wait_for_function("document.querySelectorAll('.mc-task').length===200")
    metrics=p.evaluate("""async()=>{
        const button=document.querySelector('.mc-rail button');
        const first=document.querySelector('.mc-task');
        const times=[];
        for(let i=0;i<32;i++){
            const t=performance.now();button.click();await Promise.resolve();times.push(performance.now()-t)
        }
        times.sort((a,b)=>a-b);
        return {p50:times[16],p95:times[30],preserved:first===document.querySelector('.mc-task')}
    }""")
    print(f'200 tasks x {steps} steps, unchanged redraw (ms)',metrics,flush=True)
    assert metrics['preserved']
    def tab(n):
        p.locator('.mc-rail button').nth(n).click()
    def entry(n):
        return p.locator(f'.mc-task[data-task="task-{n}"]')
    tab(3)
    ids=p.locator('.mc-task').evaluate_all("els=>els.map(e=>e.dataset.task)")
    entry(0).click()
    p.wait_for_timeout(100)
    print('inbox',ids,'errors',errors,flush=True)
    assert not errors and p.is_visible('.mc-detail')
    assert ids==['task-'+str(i) for i in range(5)]
    for i,name in enumerate(['current.png','old.mp4','only.png','early.png','b.png']):
        if i:entry(i).click()
        p.wait_for_selector('.mc-detail[open]')
        if i==1:
            p.wait_for_selector('.mc-gallery .mc-lost')
        else:
            assert p.locator('.mc-gallery img').last.get_attribute('src').endswith(name)
        p.keyboard.press('Escape')
        p.wait_for_selector('.mc-detail[open]',state='detached')
        assert p.is_visible('.mc-side')
    tab(0)
    assert entry(5).locator('.research').count()==1
    entry(6).click()
    p.get_by_text('步骤 12',exact=True).click()
    assert '报告 6/12' in p.inner_text('.mc-summary')
    p.keyboard.press('Escape')
    p.wait_for_selector('.mc-detail[open]',state='detached')
    assert not errors, errors
    # Do not let a response belonging to a closed inspector take over the new one.
    p.evaluate("""()=>{
        const original=window.fetch;
        window.polls=0;
        window.fetch=(url,opts)=>{
            if(!String(url).includes('/admin/tasks?limit=200'))return original(url,opts);
            const seq=++window.polls;
            const reply=()=>Response.json({tasks:[{id:'ticket',status:'completed',
              created_at:Date.now()/1000,kind:'image',prompt:'轮次 '+seq}]});
            if(seq===1)return new Promise(resolve=>{window.finishOld=()=>resolve(reply())});
            return Promise.resolve(reply())
        }
    }""")
    def cycle():
        p.locator('.mc-side [aria-label="关闭侧栏"]').click()
        p.locator('.mc-avatar').click()
    cycle()
    p.wait_for_function('window.polls===1')
    cycle()
    p.evaluate('window.finishOld()')
    p.wait_for_timeout(160)
    print('after reopen',p.evaluate('window.polls'),p.locator('.mc-task strong').first.inner_text())
    assert p.locator('.mc-task strong').first.inner_text()=='轮次 2'
    for i in range(3,23):
        cycle()
        p.wait_for_function("n=>document.querySelector('.mc-task strong')?.innerText==='轮次 '+n",arg=i)
    assert p.evaluate('window.polls')==22
    assert not errors, errors
    # The persisted rows must be operable even when server tasks are present.
    p.evaluate("""async local=>{
        const db=await new Promise(ok=>{const q=indexedDB.open('mv-main-conversation');q.onsuccess=()=>ok(q.result)});
        const tx=db.transaction('turns','readwrite'),store=tx.objectStore('turns'),when=Date.now();
        for(let i=0;i<local;i++)store.put({time:when-i,kind:'chat',account:'local'+i%10,prompt:'问 '+i,answer:'答 '+i,attachments:[]});
        await new Promise(ok=>tx.oncomplete=ok);db.close()
    }""",local)
    t=time.monotonic()
    p.reload()
    p.wait_for_function("document.querySelectorAll('.mc-task').length==="+str(local+200),timeout=20000)
    p.locator('.mc-task').filter(has_text=f'问 {local-1}').first.click()
    assert f'答 {local-1}' in p.inner_text('.mc-summary')
    print(f'{local} local turns + 200 remote tasks, reload and open ms', round(1000*(time.monotonic()-t)))
    assert not errors,errors
    b.close()
