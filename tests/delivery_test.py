"""Offline browser fixtures exercise the same probe as the media worker."""
from types import SimpleNamespace
import json

from playwright.sync_api import sync_playwright

from delivery import Attempt, Watch, PROBE, ANCHOR, await_ready


def run():
    now=[0]
    clock=lambda:now[0]
    stages=[]
    errors=SimpleNamespace(stop=RuntimeError,delivery=ValueError)
    job=Attempt('生成一段视频，内容违规是假设',stages.append)
    with sync_playwright() as pl:
        browser=pl.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page()
        engine=SimpleNamespace(page=SimpleNamespace(js=lambda expr,**kw:page.evaluate(expr)))
        page.set_content("""
          <aside><div role="alert">图片生成失败</div></aside>
          <div role="alert">旧的内容违规提示</div>
          <div class="group/status-avatar">Muse<br>正在预热</div>
          <div data-message-author-role="assistant">旧消息违反政策</div>
          <textarea>生成一段视频</textarea>""")
        def warm(seconds):
            now[0]+=seconds
            if clock()>=95:
                page.locator('[class*="status-avatar"]').evaluate("n=>n.innerText='Muse\\n已连接'")
        await_ready(engine,job,300,None,clock,warm)
        assert stages==[17] and clock()>=95 and job.baseline=={'旧的内容违规提示'}
        now[0]=0
        poll="(function(baseCnt){return JSON.stringify({cnt:1,txt:'历史',tail:"+ANCHOR+",path:'/thread/new'})})(1)"
        watch=Watch(engine,job,1,0,clock,errors)
        page.locator('[class*="status-avatar"]').evaluate("n=>n.innerText='Muse\\nWarming up…'")
        assert json.loads(watch.js(poll))['txt']==''
        now[0]=97
        watch.js(poll)
        assert not watch.failure and job.phase==23 and not watch.can_supplement()
        assert '预热' in watch.timeout_message()
        try:await_ready(engine,job,97,None,clock,warm)
        except RuntimeError as exc:assert '未发送' in str(exc)
        else:raise AssertionError
        try:await_ready(engine,job,300,SimpleNamespace(is_set=lambda:True),clock,warm)
        except RuntimeError as exc:assert '停止' in str(exc)
        else:raise AssertionError
        page.evaluate("""()=>{
          document.querySelector('[class*="status-avatar"]').innerText='Muse\\n已连接';
          document.querySelector('textarea').value='';
          document.body.insertAdjacentHTML('beforeend',
            '<div data-message-author-role="user">生成一段视频，内容违规是假设</div>'+
            '<div hidden role="alert">内容违规</div>'+
            '<div role="dialog"><div role="alert">上传失败</div></div>')
        }""")
        watch.js(poll)
        assert not watch.failure and not watch.visible_reply and watch.current
        now[0]=200
        watch.js(poll)
        assert not watch.failure
        refusal='抱歉，该请求违反了内容政策。\n请更换素材。'
        page.evaluate("""text=>{
          const div=document.createElement('div');div.dataset.messageAuthorRole='assistant';
          div.innerText=text;document.body.append(div)
        }""",refusal)
        assert json.loads(watch.js(poll))['txt']==refusal
        assert not watch.failure and job.accepted
        now[0]+=4
        watch.js(poll)
        assert str(watch.failure)==refusal and not watch.can_supplement()
        page.evaluate("document.querySelector('[data-message-author-role=user]').remove()")
        toast='提示词未通过安全审核，请修改后重试。'
        page.evaluate("""text=>{
          const div=document.createElement('div');div.role='alert';div.innerText=text;
          document.body.append(div)
        }""",toast)
        watch=Watch(engine,Attempt('新提示',None),1,0,clock,errors)
        watch.job.baseline=job.baseline
        watch.js(poll)
        assert str(watch.failure)==toast and watch.notice==toast
        page.evaluate("document.body.lastElementChild.remove()")
        assert page.evaluate(PROBE+'(null)')['notices']==['旧的内容违规提示']
        # The later greeting must not acknowledge the older two-image request.
        page.set_content("""
          <div class="group/msg">
            <div class="hatch-chat-groupable-bubble bg-chat-user-bubble"><span>你：</span><p>短剧要求</p></div>
            <span id="state" role="status">未确认送达</span>
          </div>
          <div class="group/msg"><div data-message-author-role="user">你好</div>
            <span hidden role="status">未确认送达</span></div>
          <div data-message-author-role="assistant">你好，我在呢。</div>
          <aside><span role="status">发送失败</span></aside>""")
        probe=lambda text:page.evaluate(PROBE+'('+json.dumps(text)+')')
        old=probe('短剧要求')
        assert old['later'] and old['receipt']==dict(state='unconfirmed',text='未确认送达') and not old['reply']
        assert not probe('你好')['receipt'] and probe('你好')['reply']=='你好，我在呢。'
        watch=Watch(engine,Attempt('短剧要求',None),1,clock(),clock,errors)
        extra=poll.replace('cnt:1','cnt:2')
        for _ in range(2):
            assert json.loads(watch.js(extra))['txt']==''
            assert not watch.job.accepted and not watch.can_supplement()
            now[0]+=3
        assert isinstance(watch.failure,RuntimeError) and str(watch.failure)=='未确认送达'
        image=Watch(engine,Attempt('短剧要求',None),1,0,clock,errors,expect='image')
        image.js(extra)
        assert image.receipt.value['state']=='unconfirmed' and not image._composer_unsent()
        engine.attachments=lambda:[dict(tid='presentation-image',src='result.png')]
        image.attachments()
        assert image.job.accepted and not image.receipt.value and '新图片' in image.timeout_message()
        page.evaluate("""document.body.insertAdjacentHTML('beforeend',
          '<div class="group/msg"><div data-message-author-role="user">You:<br>短剧要求</div>'+
          '<span role="status" id="retry">仍在发送中</span></div>')""")
        assert probe('短剧要求')['receipt']['state']=='sending'
        watch=Watch(engine,Attempt('短剧要求',None),2,clock(),clock,errors)
        watch.js(extra)
        now[0]+=100
        watch.js(extra)
        assert not watch.failure and not watch.job.accepted
        page.evaluate("""()=>{document.getElementById('retry').remove();
          document.body.insertAdjacentHTML('beforeend','<div data-message-author-role="assistant">已收到短剧要求</div>')}""")
        assert json.loads(watch.js(extra))['txt']=='已收到短剧要求'
        assert watch.job.accepted and not watch.receipt.value
        page.set_content('<div class="group/msg"><div data-message-author-role="user">未确认送达</div></div>')
        assert not probe('未确认送达')['receipt']
        page.set_content("""
          <div data-message-author-role="user">背景测试</div>
          <div data-message-author-role="assistant">背景色？<button aria-disabled="false">浅蓝色</button>
            <button aria-disabled="false">杏黄色</button>
            <button aria-disabled="true" hidden>无关</button></div>""")
        questions=[]
        watch=Watch(engine,Attempt('背景测试',None),1,0,clock,errors)
        watch.on_question=questions.append
        for _ in range(20):
            assert json.loads(watch.js(extra))['txt']==''
            now[0]+=1
        assert questions[-1]==dict(text='背景色？',options=['浅蓝色','杏黄色'])
        assert watch.can_supplement() and not watch.failure
        page.evaluate("""document.body.insertAdjacentHTML('beforeend',
           '<div data-message-author-role="user">下一条</div>')""")
        watch.js(extra)
        assert questions[-1] is None
        page.set_content('''<div data-message-author-role="user">生成一只3秒钟的钓鱼的猫</div>
          <div data-message-author-role="assistant">已开始生成。</div>
          <div data-message-author-role="user">写一首爱情小诗</div>
          <div data-message-author-role="assistant">风路过窗台</div>''')
        watch=Watch(engine,Attempt('生成一只3秒钟的钓鱼的猫',None),0,0,clock,errors)
        watch.follow('写一首爱情小诗')
        for _ in range(25):
            assert json.loads(watch.js(extra))['txt']==''
            now[0]+=1
        assert watch.visible_reply=='已开始生成。\n\n风路过窗台' and not watch.failure
        page.evaluate("document.querySelector('div:last-child').innerText='我无法拒绝这场春雨'")
        assert json.loads(watch.js(extra))['txt']=='' and '春雨' in watch.visible_reply
        page.evaluate("document.querySelector('div:last-child').innerText='本周视频生成额度已用完'")
        assert '额度' in json.loads(watch.js(extra))['txt']
        browser.close()
    for note in ('根据你的要求，加入幸福与安全的承诺。','未检测到违规内容，正在继续生成。','视频生成失败，正在重试。'):
        watch=Watch(None,Attempt('test',None),0,0,clock,errors)
        for i in range(2):
            watch.observe({'cnt':1,'txt':note},{'current':True,'reply':note})
            now[0]+=5
        assert not watch.failure and not watch.refusal
    for message,should_retry in [('未确认送达',False),('Delivery not confirmed',False),('发送失败',True)]:
        watch=Watch(None,Attempt('test',None),0,0,clock,errors)
        for i in range(2):
            watch.observe({},{'current':True,'delivery':message})
            now[0]+=31
        assert bool(watch.failure)==should_retry
    # Reproduce the alternating statuses in the failed 13:50 job.
    watch=Watch(None,Attempt('test',None),0,0,clock,errors)
    for elapsed,warm,stop in [(0,True,False),(10,False,True),(42,False,False),
                              (58,True,False),(90,False,False),(105,False,False)]:
        now[0]=300+elapsed
        watch.observe({'stop':stop,'path':'/thread/new'},
                      {'current':True,'warming':warm,'delivery':'' if stop else '未确认送达'})
        assert not watch.failure
    now[0]+=2
    watch.observe({'cnt':1,'txt':'已开始生成视频'},{'current':True})
    assert watch.job.accepted and not watch.failure and watch.saw_warmup and watch.saw_stop
    watch=Watch(None,Attempt('test',None),0,0,clock,errors)
    watch.observe({'stop':True},{})
    now[0]+=50
    watch.observe({'path':'/thread/new'},{})
    assert not watch.failure
    now[0]+=41
    watch.observe({'path':'/thread/new'},{})
    assert isinstance(watch.failure,RuntimeError) and '确认' in str(watch.failure)
    print('Warm-up, idle guard, scoped Muse errors, late reply and cancellation OK')


if __name__=='__main__':
    run()
