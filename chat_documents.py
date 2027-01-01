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


# Match the same file card in the same authenticated thread, then use Muse's
# own source editor. Never execute document text or send it as a chat prompt.
EDITOR = r"""(async ({target,card,task,step,action,previous,text})=>{
 const sleep=ms=>new Promise(ok=>setTimeout(ok,ms));
 const wait=async(fn,ms=6000)=>{
   for(let end=Date.now()+ms;Date.now()<end;){
     if(location.origin+location.pathname!==target)throw Error('thread');
     const found=fn();if(found)return found;
     await sleep(120)
   }
 };
 const get=id=>document.querySelector('[data-testid="hatch-file-editor-'+id+'"]');
 const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility==='visible'&&
   !e.closest('nav,form,[hidden],[aria-hidden=true],[class*=chat-user-bubble],[data-message-role=user]');
 const dialogs=()=>[...document.querySelectorAll('[role=dialog],dialog[open]')].filter(visible);
 // Muse swaps the loading dialog for another node. Resolve the current
 // task on every poll, including the poll immediately before the click.
 const taskDialog=()=>dialogs().find(d=>{
   const lines=d.innerText.trim().split('\n',3).map(t=>t.trim());
   return task&&(lines[1]===task||[...d.querySelectorAll('h1,h2,[data-testid=task-title]')].some(h=>
     visible(h)&&!h.closest('[data-testid^="hatch-chat-file-card-"]')&&h.innerText.trim().split('\n').some(t=>t.trim()===task)))
 });
 const match=()=>{
   const scope=taskDialog();
   if(!scope&&dialogs().length)return;
   return [...(scope||document).querySelectorAll('[data-testid="'+card+'"]')].find(e=>visible(e)&&
     (scope?e.closest('[role=dialog],dialog[open]')===scope:!e.closest('aside,[data-testid^=hatch-status-panel]')))
 };
 const taskRow=()=>{
   const rows=[...document.querySelectorAll('[data-testid=hatch-status-panel-sliding-surface] button.items-start')]
     .filter(b=>visible(b)&&!b.disabled&&b.innerText.split('\n')[0].trim()===task);
   if(rows.length===1)return rows[0]
 };
 const locate=async()=>{
   if(task){
     const found=await wait(()=>match()||taskDialog()||taskRow(),5000);
     if(match())return true;
     if(found===taskRow()&&found&&!dialogs().length)found.click();
     if(found){
       const selected=new WeakSet();
       return !!await wait(()=>{
         if(match())return true;
         const dlg=taskDialog();
         if(!dlg||selected.has(dlg)||!step)return;
         const rows=[...dlg.querySelectorAll('button.items-start')].filter(b=>visible(b)&&
           !b.disabled&&!b.closest('a,form,[data-testid^="hatch-chat-file-card-"]')&&b.innerText.trim()===step);
         if(rows.length===1){
           selected.add(dlg);
           if(!rows[0].matches('[aria-selected=true],[aria-pressed=true],[data-state=active],[aria-current=step]'))rows[0].click()
         }
       },10000)
     }
   }
   // Chat cards can be virtualized. Only scroll this dedicated reader.
   if(await wait(match,1600))return true;
   const end=Date.now()+12400;
   let forward=true;
   while(Date.now()<end){
     if(location.origin+location.pathname!==target)throw Error('thread');
     if(match())return true;
     let view=document.querySelector('[data-hatch-chat-column] [data-message-item][data-message-id]');
     while(view&&(!/auto|scroll/.test(getComputedStyle(view).overflowY)||view.scrollHeight<=view.clientHeight+2))
       view=view.parentElement;
     if(view&&view.clientHeight){
       const dir=getComputedStyle(view).flexDirection==='column-reverse'?-1:1;
       const offset=view.scrollTop*dir,max=view.scrollHeight-view.clientHeight;
       if(offset>=max-2)forward=false;
       else if(offset<=2)forward=true;
       const next=offset+view.clientHeight*(forward ? .72 : -.72);
       view.scrollTop=dir*Math.max(0,Math.min(max,next))
     }
     await sleep(620)
   }
   return !!match()
 };
 const located=await locate();
 const item=located&&match();
 if(location.origin+location.pathname!==target||!item||get('header'))return {error:'找不到原会话中的文件卡片。'};
 item.click();
 let name=await wait(()=>get('file-name'),3600);
 if(!name&&!get('header')&&match()){
   match().click();
   name=await wait(()=>get('file-name'))
 }
 if(!name)return {error:'无法打开 Muse 编辑器。'};
 const file=name.ariaLabel||name.innerText.trim();
 const same=()=>location.origin+location.pathname===target&&get('file-name')===name&&
   (name.ariaLabel||name.innerText.trim())===file;
 const menu=async key=>{
   const more=await wait(()=>get('more-actions'));
   if(!more||!same())return false;
   for(const type of ['pointerdown','pointerup'])
     more.dispatchEvent(new PointerEvent(type,{bubbles:true,pointerType:'mouse',button:0,buttons:1}));
   more.click();
   const action=await wait(()=>get(key));
   if(!action||!same())return false;
   action.click();return true
 };
 if(!get('textarea')&&!await menu('view-source'))return {error:'此文件未提供源码。'};
 const input=await wait(()=>get('textarea'));
 if(!input||!same())return {error:'无法核对原文件。'};
 if(action==='read')return {text:input.value};
 if(input.value!==previous.replace(/\r\n?/g,'\n'))return {error:'Muse 原文件已更改，请下载当前草稿后重新打开核对。'};
 if(action==='save'){
   const next=text.replace(/\r\n?/g,'\n');
   if(next===input.value)return {text:next};
   if(input.readOnly||input.disabled)return {error:'Muse 原文件为只读。'};
   Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(input,next);
   input.dispatchEvent(new Event('input',{bubbles:true}));
   const save=await wait(()=>get('save')&&!get('save').disabled&&get('save'));
   if(!save||!same()||input.value!==next)return {error:'未能核对更改，未提交保存。'};
   save.click();
   if(await wait(()=>!get('save'),12000))return {text:next};
 }else if(action==='delete'&&await menu('delete')){
   const modal=await wait(()=>[...document.querySelectorAll('[role=dialog],[role=alertdialog]')]
     .find(d=>d.innerText.includes(file)&&/无法撤销|cannot be undone/i.test(d.innerText)));
   const confirm=modal&&[...modal.querySelectorAll('button')].find(b=>/^(删除|Delete)$/i.test(b.innerText.trim()));
   if(!confirm||!same())return {error:'无法核对 Muse 删除确认。'};
   confirm.click();
   if(await wait(()=>!modal.isConnected&&!get('header'),12000))return {deleted:true};
 }
 return {error:'未收到 Muse 操作确认，请核对原件。'}
})"""


def edit_markdown(engine, doc):
    import json
    import time
    target='https://muse.ai/thread/'+doc.thread
    page=engine.page

    def visit(action):
        page.send('Page.navigate',{'url':'about:blank'})
        page.send('Page.navigate',{'url':target})
        for _ in range(100):
            time.sleep(.15)
            if engine.current_acc_id != doc.account:
                break
            try:
                if page.js('location.origin+location.pathname==='+json.dumps(target)+
                           '&&!!document.querySelector("textarea")',timeout=2):
                    args=dict(target=target,card=doc.card,task=doc.task,step=getattr(doc,'step',''),action=action,previous=doc.previous,text=doc.text)
                    break
            except Exception:
                continue
        else:
            raise ValueError('thread')
        if engine.current_acc_id!=doc.account:
            raise ValueError('account')
        return page.js(EDITOR+'('+json.dumps(args)+')',await_promise=True,timeout=55)

    result=visit(doc.action)
    if doc.action=='save' and result and 'text' in result:
        time.sleep(.4)
        check=visit('read')
        if check!=result:
            return {'error':'未能从 Muse 重新读取相同内容，请检查原文件。'}
    return result


def attach_markdown(api):
    import re
    import threading
    from typing import Literal
    from fastapi import Body, Depends, HTTPException, Response
    from pydantic import BaseModel, Field

    class Document(BaseModel):
        account: str = Field(min_length=1,max_length=160)
        thread: str = Field(pattern=r'^[a-zA-Z0-9_-]{1,160}$')
        card: str = Field(pattern=r'^hatch-chat-file-card-([a-fA-F0-9]{2}){1,2048}$')
        task: str = Field(default='',max_length=1024)
        step: str = Field(default='',max_length=4096)
        action: Literal['read','save','delete']
        previous: str = Field(default='',max_length=1048576)
        text: str = Field(default='',max_length=1048576)

    @api.app.post('/studio-chat/markdown',include_in_schema=False)
    def markdown(doc:Document,_=Depends(api.auth)):
        path=bytes.fromhex(doc.card.rsplit('-',1)[1])
        if not re.search(rb'\.(?:md|markdown)$',path,re.I) or doc.thread=='new':
            raise HTTPException(400,'无效的 Markdown 文件。')
        if len(doc.text.encode())>1048576:
            raise HTTPException(413,'文档不能超过 1 MiB。')
        # Reconnecting inboxes can hold the lease during a cold browser
        # start. Wait for this exact account, never rotate or resend.
        reading=doc.action=='read'
        try:
            acc=api.ACCOUNT_POOL.acquire(account_id=doc.account,record_use=False,timeout=20 if reading else 3)
        except api.MuseAuthError:
            raise HTTPException(409,'原账号暂不可用，请核对账号状态。')
        except api.MuseGenerationError:
            raise HTTPException(409,'原账号正忙，请稍后重试。')
        leased=True
        try:
            if acc['id']!=doc.account or not acc.get('enabled',True):
                raise HTTPException(409,'无法核对原账号。')
            try:
                api._bind_account_proxy(acc)
                api.engine.start()
                api.engine.ensure_page(acc['cookies'],acc.get('cookies_exp'),account_id=doc.account)
                # Like the inbox, read on the thread-local page after setup.
                # Mutations keep their lease through native confirmation.
                if reading:
                    leased=False
                    api.ACCOUNT_POOL.release(acc['id'])
                result=edit_markdown(api.engine,doc)
            finally:
                try:api.engine.close_current_page()
                finally:api._clear_account_proxy()
            if not isinstance(result,dict) or not (isinstance(result.get('text'),str) or result.get('deleted') is True):
                raise HTTPException(409,(result or {}).get('error') or 'Muse 未返回文件。')
            return result
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(502,'未能确认 Muse 原文件状态，请核对原件。')
        finally:
            if leased:api.ACCOUNT_POOL.release(acc['id'])


    printing=threading.BoundedSemaphore(2)

    @api.app.post('/studio-chat/markdown-pdf',include_in_schema=False)
    def print_pdf(blocks:list[list | str]=Body(...),_=Depends(api.auth)):
        if not printing.acquire(False):
            raise HTTPException(429,'正在导出其他文档，请稍后再试。')
        try:
            pdf=markdown_pdf(api.CFG.chromium,blocks)
            return Response(pdf,media_type='application/pdf')
        except Exception:
            raise HTTPException(422,'PDF 导出失败，请尝试打印。')
        finally:
            printing.release()


def markdown_pdf(chromium, blocks):
    """Render a detached, text-only tree. No HTML, URLs or scripts from the client."""
    import html
    import tempfile
    tags={'p','h1','h2','h3','h4','h5','h6','ol','ul','li','blockquote','strong',
          'em','span','code','pre','br','div','table','tbody','thead','tr','th','td','hr'}
    def render(item,depth=0):
        if isinstance(item,str):
            return html.escape(item)
        tag,*children=item
        if depth>18 or tag not in tags:
            raise ValueError
        return '<'+tag+'>'+''.join(render(n,depth+1) for n in children)+'</'+tag+'>'
    page="""<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<style>@page{size:A4;margin:18mm}body{font:11pt/1.6 "Microsoft YaHei",sans-serif;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;text-align:left;font-size:10pt}
td,th{padding:6px;border-bottom:1px solid #ddd}tr{break-inside:avoid}
h1,h2,h3{break-after:avoid}pre{white-space:pre-wrap}code{background:#eee}</style>"""
    page+=''.join(render(item) for item in blocks)
    if len(page)>4_000_000:
        raise ValueError
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        source=Path(tmp)/'document.html'
        source.write_text(page,encoding='utf-8')
        target=source.with_suffix('.pdf')
        subprocess.run([chromium,'--headless=new','--disable-gpu','--no-first-run',
                        '--disable-background-networking','--disable-extensions','--no-pdf-header-footer',
                        '--user-data-dir='+str(Path(tmp)/'profile'),'--print-to-pdf='+str(target),
                        source.as_uri()],timeout=35,check=True,capture_output=True,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        result=target.read_bytes()
        if not result.startswith(b'%PDF-'):
            raise ValueError
        return result


if __name__ == '__main__':
    try:
        sys.stdout.buffer.write(body(sys.stdin.buffer.read(), sys.argv[1]).encode('utf-8'))
    except OverflowError:
        sys.exit(2)
    except Exception:
        sys.exit(1)
