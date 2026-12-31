"""Markdown file cards, editor round trips, conflict handling and native controls."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import io
import json
from types import SimpleNamespace
from fastapi import FastAPI
import sys
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from chat_documents import attach_markdown, EDITOR
import reply_widgets
from reply_stream import markdown_refs

source = '# 文件名\n\n测试文字\n\n## 春\n\n| A | B |\n|---|---|\n| **行** | `#998800` |\n\n<img src=x onerror=alert(1)>\n'
card = 'hatch-chat-file-card-'+'workspace/test.md'.encode().hex()
origin = dict(thread='first',account='A',card=card)


async def export_pdf(chromium, blocks):
    # Exercise FastAPI binding too. An untyped list may be inferred as
    # multipart uploads, rejecting the JSON sent by the browser.
    app=FastAPI()
    attach_markdown(SimpleNamespace(app=app,auth=lambda: True,CFG=SimpleNamespace(chromium=chromium)))
    events=[]
    async def receive():
        return {'type':'http.request','body':json.dumps(blocks).encode(),'more_body':False}
    async def send(event):
        events.append(event)
    await app(dict(type='http',method='POST',path='/studio-chat/markdown-pdf',
                   query_string=b'',headers=[(b'content-type',b'application/json')]),receive,send)
    assert events[0]['status']==200,events[0]
    return b''.join(e['body'] for e in events if 'body' in e)


def extraction(p):
    p.goto('https://example.test/thread/first')
    p.set_content(f'''<div role="dialog"><h2>已完成<br>准备文件</h2>
      <div style="display:flex"><div style="width:200px">
      <button style="width:180px" class="items-start">已完成</button></div>
      <article style="width:420px"><h3>摘要</h3><p>准备好了</p>
      <span data-testid="{card}"><img alt="MD" width=72 height=72 src="/md.png"><h1>文件名</h1><table><tr><th>A</th><th>B</th></tr>
      <tr><td>行</td><td>内容</td></tr></table></span></article></div></div>''')
    info=p.evaluate(reply_widgets.STATUS+"('示例',100,true,'准备文件',{},false)")
    assert info['detail']['body']=='准备好了',info
    assert '_media' not in info['detail'],info
    p.eval_on_selector('article', "e=>e.insertAdjacentHTML('beforeend','<img width=120 height=120 src=/real.png>')")
    mixed=p.evaluate(reply_widgets.STATUS+"('示例',100,true,'准备文件',{},false)")
    media,=mixed['detail']['_media']
    assert media['src'].endswith('/real.png')
    file,=info['detail']['documents']
    assert file['origin']==dict(thread='first',card=card,task='准备文件')
    assert file['name']=='test.md' and '---|' in file['preview']
    assert not p.evaluate(reply_widgets.STATUS+"('示例',100,true,'文件名',{},false)").get('steps')

    # Only a matching source value can authorize the editor action.
    p.set_content(f'''<span data-testid="{card}">test.md</span>''')
    p.evaluate("""()=>{document.querySelector('span').onclick=()=>{
      document.body.insertAdjacentHTML('beforeend','<div data-testid=hatch-file-editor-file-name>test.md</div>'+
        '<textarea data-testid=hatch-file-editor-textarea>alpha</textarea>'+
        '<button data-testid=hatch-file-editor-more-actions>more</button>'+
        '<button data-testid=hatch-file-editor-delete>delete</button>');
      document.querySelector('textarea').oninput=()=>{window.modified=true};
      document.querySelector('[data-testid=hatch-file-editor-delete]').onclick=()=>{
        const d=document.createElement('div');d.role='alertdialog';d.textContent='删除test.md？无法撤销';
        const confirm=document.createElement('button');confirm.textContent='删除';
        confirm.onclick=()=>{window.deleted=true;d.remove()};d.append(confirm);document.body.append(d)
      }
    }}""")
    args=dict(target=p.url,card=card,action='save',previous='stale',text='beta')
    assert 'error' in p.evaluate(EDITOR,args)
    assert not p.evaluate('window.modified')
    p.eval_on_selector_all('body>*:not(span)','els=>els.forEach(el=>el.remove())')
    assert p.evaluate(EDITOR,dict(args,previous='alpha',action='delete'))=={'deleted':True}
    assert p.evaluate('window.deleted')
    # A long chat mounts the file only after an earlier row is in view.
    sample=dict(thread='first',widgets=[['hatch-chat-attachment-presentation-file','title',None,None,card],
        ['other','ignored',None,None,card],['hatch-chat-attachment-presentation-file','',None,None,'invalid']])
    assert markdown_refs(sample,'A','first')==[dict(kind='markdown',name='test.md',origin=origin)]
    assert not markdown_refs(sample,'A','other')
    p.set_content('<div data-hatch-chat-column style="height:200px;overflow:auto">'
                  '<div data-message-item data-message-id="turn" style="height:800px"></div></div>')
    p.evaluate("""card=>{
      const viewport=document.querySelector('[data-hatch-chat-column]');
      viewport.onscroll=()=>{
        if(viewport.scrollTop<230||viewport.querySelector('button'))return;
        const b=document.createElement('button');b.dataset.testid=card;b.textContent='test.md';
        b.onclick=()=>document.body.insertAdjacentHTML('beforeend',
          '<span data-testid=hatch-file-editor-file-name>test.md</span>'+
          '<textarea data-testid=hatch-file-editor-textarea>recovered</textarea>');
        viewport.firstElementChild.append(b)
      }
    }""",card)
    assert p.evaluate(EDITOR,dict(args,action='read'))=={'text':'recovered'}


def run():
    doc=dict(kind='markdown',name='test.md',text=source,origin=origin)
    turn=dict(time=1798400000000,kind='chat',prompt='准备文件',answer='准备好了',account='A',attachments=[],
              nativeTitle='准备文件',nativeState='已完成',widgets=[doc],
              nativeSteps=[dict(label='已开始'),dict(label='已完成',documents=[dict(name='test.md',origin=origin)]),
                           dict(label='子智能体 01'),dict(label='检查文件')])
    errors=[]
    calls=[]
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',headless=True)
        p=b.new_page(viewport=dict(width=1350,height=826))
        p.on('pageerror',lambda err:errors.append(str(err)))
        p.set_default_timeout(4000)
        p.route('https://example.test/**', lambda r:r.fulfill(body='<body></body>',content_type='text/html'))
        extraction(p)
        held=[]
        def route(r):
            path=urlsplit(r.request.url).path
            if path.startswith('/studio/'):
                f=root/'public'/(path.split('/')[-1] or 'index.html')
                if f.is_file():return r.fulfill(path=str(f))
            if path=='/studio-chat/markdown':
                data=r.request.post_data_json
                assert all(data[k]==v for k,v in origin.items())
                calls.append(data['action'])
                if data['action']=='read' and not held:
                    held.append(r)
                    return
                if data['action']!='read' and doc['text']!=data['previous']:
                    return r.fulfill(status=409,json={'detail':'原文件已更改'})
                if data['action']=='save':doc['text']=data['text']
                if data['action']=='delete':return r.fulfill(json={'deleted':True})
                return r.fulfill(json={'text':doc['text']})
            if path=='/studio-chat/markdown-pdf':
                with ThreadPoolExecutor(1) as worker:
                    binary=worker.submit(asyncio.run,export_pdf(browser_path,r.request.post_data_json)).result()
                return r.fulfill(body=binary,content_type='application/pdf')
            r.fulfill(json=dict(tasks=[],accounts=[],config={},paths={},media=[],studio='2.3.1'))
        p.goto('chrome://version')
        browser_path=p.locator('#executable_path').inner_text()
        p.route('http://127.0.0.1:18610/**',route)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc-activity')
        p.evaluate("""async row=>{
            const db=await new Promise(ok=>{const req=indexedDB.open('mv-main-conversation');req.onsuccess=()=>ok(req.result)});
            const tx=db.transaction('turns','readwrite');
            tx.objectStore('turns').put(row);
            await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""",turn)
        p.reload()
        p.click('[data-t=chat]')
        p.locator('.mc-task').first.click()
        expect(p.locator('.mc-summary .mc-md-card')).to_have_count(1)
        p.locator('.mc-summary .mc-file').click()
        md=p.locator('.mc-md')
        paper=md.locator('.mc-paper')
        expect(paper.locator('td code')).to_have_text('#998800')
        assert not md.locator('img').count()
        assert md.bounding_box()['x']>350
        # A quick switch from task to chat must not lease the same account twice.
        p.keyboard.press('Escape')
        p.wait_for_selector('.mc-detail[open]')
        p.keyboard.press('Escape')
        p.locator('.mc-list .mc-file').click()
        paper.locator('p').first.click()
        p.keyboard.press('End')
        p.keyboard.type('Q')
        expect(md.locator('.mc-md-status')).to_contain_text('正在核对')
        assert calls==['read']
        held[0].fulfill(json={'text':source})
        expect(md.locator('.mc-md-save')).to_be_enabled()
        expect(paper).to_contain_text('测试文字Q')
        p.keyboard.press('Backspace')
        expect(md.locator('.mc-md-save')).to_be_hidden()
        p.keyboard.press('Escape')
        p.locator('.mc-shortcuts button').first.click()
        p.locator('.mc-task').first.click()
        p.locator('.mc-summary .mc-file').click()
        md.get_by_label('最大化').click()
        assert md.bounding_box()['x']<100
        md.get_by_label('还原').click()
        assert not md.locator('.mc-md-save').is_visible()
        def option(label):
            md.get_by_label('更多操作').click()
            md.locator('.mc-md-menu').get_by_label(label,exact=True).click()
        option('查看源代码')
        expect(md.locator('textarea')).to_have_value(source)
        option('查看预览')
        expect(md.locator('textarea')).to_be_hidden()
        paper.locator('p').first.click()
        p.keyboard.press('End')
        p.keyboard.type('22222')
        md.locator('.mc-md-save').click()
        expect(md.locator('.mc-md-save')).to_be_hidden()
        assert doc['text']==source.replace('测试文字','测试文字22222')
        p.keyboard.press('Escape')
        p.wait_for_selector('.mc-detail[open]')
        p.keyboard.press('Escape')
        p.locator('.mc-list .mc-file').click()
        expect(paper).to_contain_text('22222')
        p.evaluate("navigator.clipboard.writeText=async text=>window.copied=text")
        option('复制')
        expect(md.locator('.mc-md-status')).to_have_text('已复制')
        assert p.evaluate('window.copied')==doc['text']
        with p.expect_download() as dl:option('下载')
        assert dl.value.path().read_bytes()==doc['text'].encode()
        with p.expect_download(timeout=30000) as dl:option('下载为 PDF')
        pdf=PdfReader(io.BytesIO(dl.value.path().read_bytes()))
        assert '#998800' in pdf.pages[0].extract_text()
        p.evaluate("()=>{window.print=()=>window.printed=document.querySelector('.mc-print').innerText}")
        option('打印')
        assert '22222' in p.evaluate('window.printed')
        for label,tag in [('粗体','b,strong'),('斜体','i,em'),('标题 1','h1'),('标题 2','h2'),
                          ('标题 3','h3'),('点符清单','ul li'),('编号清单','ol li')]:
            option('查看源代码')
            md.locator('textarea').fill('sample')
            option('查看预览')
            paper.locator('p').evaluate("e=>{e.parentNode.focus();getSelection().selectAllChildren(e)}")
            md.get_by_label(label).click()
            expect(paper.locator(tag)).to_contain_text('sample')
            option('查看源代码')
            assert md.locator('textarea').input_value()!='sample'
            option('查看预览')
        p.set_viewport_size(dict(width=350,height=600))
        assert md.locator('.mc-md-bar').evaluate('n=>n.clientWidth>=n.scrollWidth')
        option('查看源代码')
        md.locator('textarea').fill('changed')
        doc['text']='other edit'
        md.locator('.mc-md-save').click()
        expect(md.locator('.mc-md-status')).to_contain_text('已更改')
        expect(md.locator('textarea')).to_have_value('changed')
        p.once('dialog',lambda d:d.accept())
        p.keyboard.press('Escape')
        p.locator('.mc-list .mc-file').click()
        expect(paper).to_contain_text('other edit')
        p.once('dialog',lambda d:d.dismiss())
        option('删除')
        assert 'delete' not in calls
        p.once('dialog',lambda d:d.accept())
        option('删除')
        expect(md).to_have_count(0)
        expect(p.locator('.mc-list .mc-md-card')).to_have_count(0)
        p.locator('.mc-shortcuts button').first.click()
        p.locator('.mc-task').first.click()
        p.locator('.mc-steps>button').nth(1).click()
        expect(p.locator('.mc-summary .mc-md-card')).to_have_count(0)
        assert calls.count('delete')==1 and not errors,errors
        b.close()


if __name__=='__main__':
    run()
    print('Markdown cards, editor, native identity, conflicts, export and deletion OK')
