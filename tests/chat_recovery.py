"""Browser recovery tests. Never connect to Muse or submit paid jobs."""
from pathlib import Path
import sys
import tempfile
from continuation_test import synth
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


def run(root):
    failures, posts, checks, polls = [], [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        video=synth(Path(tmp)/'clip.mp4',size='160x160',seconds=1).read_bytes()
    def serve(r):
        path=urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            f=root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():return r.fulfill(path=str(f))
        if path=='/v1/media/clip.mp4':return r.fulfill(content_type='video/mp4',body=video)
        if path=='/studio-chat/recovered':
            body=r.request.post_data_json
            if body['thread']=='corrected':
                verified=body['delivery_id'].startswith('5')
                return r.fulfill(json=dict(thread='corrected',proof=('a' if verified else 'b')*64,
                    bubbles=['定稿' if verified else '错误会话'],layout=dict(styles=[[]],order=[['text',0]])))
            if body['thread']=='archive':
                owner='other' if body['delivery_id'].startswith('4') else 'demo'
                ref={'account':owner,'thread':'archive','card':'hatch-chat-file-card-'+b'brief.md'.hex()}
                return r.fulfill(json=dict(thread='archive',proof='old' if owner=='other' else 'verified',
                    bubbles=['交付资料'],layout={'controls':[dict(target=0,options=['下一步'])]},
                    task=dict(title='资料任务',task_state='已完成',steps=['已开始','已完成'],
                        details=[dict(index=1,label='已完成',body='原件已交付')]),
                    documents=[dict(kind='markdown',origin=ref,name='brief.md')]))
            if body['thread']=='uploads':
                if body['delivery_id'].startswith('1'):
                    return r.fulfill(json=dict(thread='uploads',bubbles=['收到','完成'],
                        layout=dict(styles=[[],[]],order=[['text',0],['text',1],['video',0]]),
                        videos=[dict(filename='clip.mp4',url='/v1/media/clip.mp4',bytes=len(video))]))
                return r.fulfill(json=dict(thread='uploads',bubbles=['非本轮内容'],
                    layout=dict(styles=[[]],order=[['text',0]]),
                    videos=[dict(filename='clip.mp4',url='/v1/media/clip.mp4',bytes=len(video))]))
            assert body['account']=='demo' and body['thread']=='original'
            checks.append(body)
            if len(checks)==1:return r.fulfill(json=dict(thread='wrong',inbox='z'*32))
            return r.fulfill(json=dict(thread='original',inbox='a'*32))
        if path in ('/studio-chat/connect','/studio-chat/main'):
            # The verified non-interrupted row may reopen its passive reader.
            assert r.request.post_data_json['account']=='demo'
            return r.fulfill(json={})
        if path=='/studio-chat/inbox':
            assert r.request.post_data_json['token']=='a'*32
            polls.append(r.request.post_data_json)
            # No reconnect key is available for this legacy thread. Retry
            # the same verified reader even after several network errors.
            if len(polls)<=4:return r.fulfill(status=503,json=dict(detail='临时断网'))
            return r.fulfill(json=dict(account='demo',revision=1,changes=dict(
                bubbles=['处理中','成片已附上','附注'],layout=dict(styles=[[],[],[]],order=[['text',0],['text',1],['video',0],['text',2]]),
                videos=[dict(filename='clip.mp4',url='/v1/media/clip.mp4',bytes=len(video))],
                task=dict(title='制作片段',task_state='已屏蔽',steps=['已开始','核对片段']))))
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
        p.evaluate("""async()=>{
          const db=await new Promise(ok=>{const q=indexedDB.open('mv-main-conversation');q.onsuccess=()=>ok(q.result)});
          const tx=db.transaction('turns','readwrite');
          tx.objectStore('turns').add({time:Date.now()+100,since:0,kind:'chat',account:'demo',thread:{account:'demo',id:'original'},
            deliveryId:crypto.randomUUID(),prompt:'制作片段',instruction:'制作片段',params:{},attachments:[],events:[],
            nativeTitle:'制作片段',nativeState:'进行中',partial:'处理中'});
          await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""")
        p.reload()
        p.locator('.mc-task[data-state="接收已断开"]').filter(has_text='制作片段').wait_for(state='attached')
        p.locator('.mc-row:last-child video').wait_for(state='attached',timeout=8500)
        assert len(polls)>=5 and all(q['revision']==0 for q in polls[:5])
        assert len({q['client'] for q in polls[:5]})==1
        for _ in range(2):
            p.locator('.mc-task[data-state="已屏蔽"]').wait_for(state='attached')
            row=p.locator('.mc-row:last-child')
            assert row.locator('.mc-text').all_inner_texts()==['处理中','成片已附上','附注']
            assert row.locator('video').count()==1 and '中断' not in row.inner_text(),(_,row.locator('video').count(),row.inner_text(),failures)
            assert len(checks)==2 and not posts and not failures,(len(checks),posts,failures)
            p.reload()
            p.wait_for_selector('.mc [data-act=send]:enabled')
        # A legacy file-only turn may have replayed the previous turn. A
        # verified receipt must match both the exact predecessor and suffix.
        p.evaluate("""async()=>{
          const db=await new Promise(ok=>{const q=indexedDB.open('mv-main-conversation');q.onsuccess=()=>ok(q.result)});
          const tx=db.transaction('turns','readwrite'),store=tx.objectStore('turns');
          const shared={kind:'chat',account:'demo',thread:{account:'demo',id:'uploads'},events:[],params:{},receivedAt:1000};
          store.put({...shared,time:100,prompt:'开始',attachments:[],answer:'请补传'});
          const file={...shared,previousTime:100,prompt:'',instruction:'',attachments:[{kind:'audio',name:'声音.wav',
            file:new File(['RIFF'],'声音.wav',{type:'audio/wav'})}],answer:'请补传\\n\\n收到\\n\\n完成'};
          store.put({...file,time:101,deliveryId:'11111111-1111-1111-1111-111111111111'});
          store.put({...file,time:102,deliveryId:'22222222-2222-2222-2222-222222222222'});
          for(const digit of ['5','6']){
            store.put({...shared,time:110+Number(digit),deliveryId:digit.repeat(8)+'-1111-1111-1111-111111111111',
              thread:{account:'demo',id:'corrected',proof:'a'.repeat(64)},prompt:'核对',attachments:[],
              streamLost:true,answer:'草稿'})
          }
          for(const digit of ['3','4']){
            store.put({...shared,time:110+Number(digit),deliveryId:digit.repeat(8)+'-1111-1111-1111-111111111111',
              thread:{account:'demo',id:'archive',proof:'verified'},prompt:'归档',attachments:[],
              nativeTitle:'资料任务',nativeState:'进行中',nativeSteps:[{label:'已开始',account:'demo'}],
              answer:'交付资料',bubbles:['交付资料'],layout:{choices:[0],styles:[[]],order:[['text',0],['file',null]]},
              widgets:[{kind:'notice',text:'brief.md未能取回，请在 Muse 查看原件。'}]})
          }
          store.put({...shared,time:103,prompt:'等候附件',attachments:[],answer:'已发出',
              bubbles:['已发出'],layout:{styles:[[]],order:[['text',0],['video',-1]]}});
          await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""")
        for _ in range(2):
            p.reload()
            p.locator('#turn-101-0 video').wait_for(state='attached')
            p.locator('.mc-task[data-state="正在接收视频"]').wait_for(state='attached')
            assert p.locator('#turn-101-0 .mc-text').all_inner_texts()==['收到','完成']
            assert p.locator('#turn-102-0 video').count()==0
            assert '请补传' in p.locator('#turn-102-0').inner_text()
            assert '正在接收' in p.locator('#turn-103-0').inner_text()
            p.locator('#turn-113-0 .mc-md-card').wait_for(state='attached')
            assert p.locator('#turn-113-0 .mc-md-card').count()==1
            assert p.locator('#turn-113-0 .mc-choices').inner_text()=='下一步'
            assert '未能取回' not in p.locator('#turn-113-0').inner_text()
            assert '未能取回' in p.locator('#turn-114-0').inner_text()
            stored=p.evaluate("""async()=>{
              const db=await new Promise(ok=>{const q=indexedDB.open('mv-main-conversation');q.onsuccess=()=>ok(q.result)});
              const store=db.transaction('turns').objectStore('turns');
              const result=await Promise.all([113,114].map(k=>new Promise(ok=>{const req=store.get(k);req.onsuccess=()=>ok(req.result)})));
              db.close();return result
            }""")
            p.locator('#turn-115-0 .mc-text').filter(has_text='定稿').wait_for(state='attached')
            assert p.locator('#turn-116-0 .mc-text').all_inner_texts()==['草稿']
            assert stored[0]['nativeState']=='已完成' and len(stored[0]['nativeSteps'])==2
            assert stored[0]['nativeSteps'][-1]['body']=='原件已交付'
            assert stored[1]['nativeState']=='进行中' and len(stored[1]['nativeSteps'])==1
            assert not p.locator('#turn-114-0 .mc-choices,#turn-114-0 .mc-md-card').count()
            assert not posts and not failures,(posts,failures)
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
