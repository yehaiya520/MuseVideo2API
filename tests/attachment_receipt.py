"""Real browser, synthetic composer. Never contact Muse or send user data."""
from pathlib import Path
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from playwright.sync_api import sync_playwright

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import reply_stream as rs


def exercise(page, engine):
    original=engine._ATTACHED_COUNT_JS
    rs.install_composer(engine)
    # Same split as the native empty composer. Once text appears, the
    # placeholder goes away and even the legacy counter starts working.
    html="""<main>
      <button aria-label="删除" onclick="window.wrong=true">delete</button>
      <div class="group/msg"><button aria-label="移除附件"></button><p>图片过大</p></div>
      <div class="tray-wrap"><section id="tray"></section>
        <div><input type="file" hidden multiple><div><div><textarea></textarea>
        <span data-testid="hatch-composer-placeholder-overlay"></span></div></div>
        <button id="submitBtn" aria-label="发送">发送</button></div>
      </div>
      <script>{
      window.uploads=[];window.sent=[];window.wrong=false;
      const ta=document.querySelector('textarea');
      ta.oninput=()=>{if(ta.value)document.querySelector('span')?.remove()};
      document.querySelector('input').onchange=async e=>{
        for(const f of Array.from(e.target.files)){
        uploads.push([f.name,Array.from(new Uint8Array(await f.arrayBuffer()))]);
        const b=document.createElement('button');
        b.ariaLabel=uploads.length===2?'Remove attachment':'移除附件';
        b.onclick=()=>b.remove();tray.append(b);
        }
      };
      submitBtn.onclick=()=>sent.push([ta.value,tray.children.length]);
      }</script></main>"""
    def reset():
        page.set_content(html)
        assert page.evaluate(engine._ATTACHED_COUNT_JS)==0
    batches=[]
    def attach(paths):
        batches.append(len(paths))
        page.evaluate_handle(engine._FILE_INPUT_JS).as_element().set_input_files(paths)
        page.wait_for_function('n=>tray.children.length===uploads.length && uploads.length>=n',arg=len(paths))
    engine.page=SimpleNamespace(js=page.evaluate)
    engine._set_input_files=attach
    paths,_=rs.stage_files([rs.Upload(name=name,data='data:application/octet-stream;base64,'+data)
                            for name,data in [('v.mp4','YQ=='),('图.png','Yg=='),('图.png','Yw==')]],folder)
    reset()
    attach([paths[0][0]])
    assert page.evaluate(original)==0 and page.evaluate(engine._ATTACHED_COUNT_JS)==1
    engine._clear_attachments()
    assert page.evaluate('!wrong && tray.children.length===0')
    for order,text in [([0,1,2],'原文\r\n第二行'),([1,2,0],''),([0],'only')]:
        reset()
        batches.clear()
        if not text:page.evaluate("document.querySelector('input').multiple=false")
        rs.send_files(engine,text,[paths[i] for i in order],lambda:False)
        assert batches==([len(order)] if text else [1]*len(order))
        assert page.evaluate('uploads')==[[Path(paths[i][0]).name,[97+i]] for i in order]
        assert page.evaluate('sent')==[[text.replace('\r\n','\n'),len(order)]]
    # Recheck the exact route and bubble in the same tick as the click.
    for changed in (False,True):
        reset()
        page.evaluate("document.querySelector('main').insertAdjacentHTML('afterbegin','<div data-message-author-role=user>old</div>')")
        test="("+rs.LAST_USER+")"
        binding=(test,page.evaluate(test))
        assert binding[1]=={'text':'old'}
        if changed:
            page.evaluate("""document.querySelector('input').addEventListener('change',()=>{
                document.querySelector('[data-message-author-role=user]').innerText='new'
            })""")
        try:rs.send_files(engine,'test',paths,lambda:False,binding)
        except rs.AttachmentError as exc:assert changed and '会话' in str(exc)
        assert page.evaluate('sent')==([] if changed else [['test',3]])
    # Native alert can precede the tray update or arrive after the last chip.
    for late in (False,True):
        reset()
        msg='原始提示 <file> **禁止**\n'+('x'*600)
        page.evaluate("""([late,msg])=>{
            function reject(){
                const a=document.createElement('div');a.role='alert';a.innerText=msg;tray.after(a)
            }
            if(late)document.querySelector('textarea').addEventListener('input',reject,{once:true});
            else document.querySelector('input').addEventListener('change',reject);
        }""",[late,msg])
        try:rs.send_files(engine,'素材',paths,lambda:False)
        except rs.ComposerAlert as exc:assert str(exc)==msg
        else:raise AssertionError('lost native rejection')
        assert page.evaluate('!wrong && sent.length===0 && tray.children.length===0')
    reset()
    page.evaluate("document.querySelector('textarea').value='draft'")
    try:rs.send_files(engine,'new',paths,lambda:False)
    except rs.AttachmentError:pass
    else:raise AssertionError('draft replaced')
    assert page.evaluate("document.querySelector('textarea').value==='draft' && uploads.length===0")
    reset()
    page.evaluate("document.querySelector('textarea').addEventListener('input',()=>tray.lastElementChild?.remove())")
    try:rs.send_files(engine,'new',paths,lambda:False)
    except rs.AttachmentError:pass
    else:raise AssertionError('sent a partial set')
    assert not page.evaluate('sent')
    # A lost return value after the browser click is not a failed preflight.
    reset()
    def lost_ack(expr):
        state=page.evaluate(expr)
        if state=='clicked':raise TimeoutError
        return state
    with patch.object(engine.page,'js',lost_ack):
        try:rs.send_files(engine,'once',paths,lambda:False)
        except RuntimeError as exc:assert '核对原对话' in str(exc)
        else:raise AssertionError('ambiguous click acknowledged')
    assert page.evaluate('sent.length===1 && uploads.length===3')
    # Advance a virtual clock through both former deadlines, with no re-upload.
    reset()
    page.evaluate("submitBtn.disabled=true")
    def delay(paths):
        attach(paths)
        page.evaluate('window.pending=tray.firstElementChild;pending.remove()')
    engine._set_input_files=delay
    notices=[]
    relay=rs.ChatRelay('test')
    relay.progress=lambda item:notices.append(item.info)
    token=rs._chat_relay.set(relay)
    clock=[0]
    def advance(_):
        clock[0]+=10
        if clock[0]==40:page.evaluate('tray.append(pending)')
        if clock[0]==90:page.evaluate('submitBtn.disabled=false')
        assert clock[0]<110
    try:
        with patch.object(rs,'time',SimpleNamespace(monotonic=lambda:clock[0],sleep=advance)):
            rs.send_files(engine,'slow',paths[:1],lambda:False)
        assert len(notices)==2 and all(n['waiting'] for n in notices)
        assert page.evaluate("uploads.length===1 && sent.length===1")
        reset()
        rs_stopped=lambda:page.evaluate('!!uploads.length')
        try:rs.send_files(engine,'stop',paths[:1],rs_stopped)
        except rs.AttachmentError:pass
        else:raise AssertionError('cancel ignored')
        assert page.evaluate("uploads.length===1 && sent.length===0")
    finally:rs._chat_relay.reset(token)

    # This is a fully intercepted fixture. Mount the original message only
    # after the old 25-second cutoff, then use the normal 3-file send path.
    target='https://muse.ai/thread/slow'
    page.route('**/*',lambda route:route.fulfill(body=html,content_type='text/html; charset=utf-8'))
    navigation=[]
    def navigate(method,params,timeout=None):
        assert method=='Page.navigate' and params=={'url':target}
        navigation.append(params['url'])
        page.goto(target)
        return {}
    engine.page=SimpleNamespace(js=lambda expr,timeout=None:page.evaluate(expr),send=navigate)
    engine._set_input_files=attach
    engine.current_acc_id='owner'
    context=SimpleNamespace(owner='owner',previous_thread='slow',previous_send='',
                            previous_proof=rs.thread_proof('slow','前一轮'))
    notices=[]
    relay=rs.ChatRelay('slow')
    def progress(item):
        assert not notices, 'unexpected additional wait'
        notices.append(item.info)
    relay.progress=progress
    token=rs._chat_relay.set(relay)
    clock=[0]
    def advance(_):
        clock[0]+=5
        assert clock[0]<=35
        if clock[0]==30:
            page.evaluate("""document.querySelector('main').insertAdjacentHTML('afterbegin',
                '<div data-message-author-role=user>前一轮</div>')""")
    stop=SimpleNamespace(is_set=lambda:False,wait=advance)
    try:
        with patch.object(rs,'time',SimpleNamespace(monotonic=lambda:clock[0])):
            binding=rs.restore_thread(engine,context,stop)
        assert navigation==[target] and binding and len(notices)==1 and notices[0]['waiting']
        assert page.evaluate('uploads.length===0 && sent.length===0')
        batches.clear()
        rs.send_files(engine,'第一行\n第二行',paths,stop.is_set,binding)
        assert batches==[3] and page.evaluate('sent')==[['第一行\n第二行',3]]
    finally:rs._chat_relay.reset(token)


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    os.environ.update(MUSE2API_HOME=folder,MUSE2API_HOME_DIR=folder,MUSE2API_PROFILE_ROOT=folder)
    sys.path.append(str(Path(sys.argv[1]).resolve()))
    from engine import MuseEngine
    from config import CFG
    browser=pw.chromium.launch(channel='chrome',headless=True)
    exercise(browser.new_page(), MuseEngine(CFG))
    browser.close()
print('PASS native attachment receipts, order, alerts, late readiness, draft and cancellation')
