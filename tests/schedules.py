"""Native schedule DOM and workbench. No external traffic or real mutations."""
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
import sys
import threading
import time
from playwright.sync_api import sync_playwright, expect
import reply_widgets as rw
import reply_stream as rs

TITLE='报时验收'
DRAFT='编辑我的预定任务“报时验收”：'
OWNER='a'*24
PAGE="""<!doctype html><meta charset=utf-8>
<textarea></textarea>
<div data-message-id="anchor"></div>
<div data-message-role="assistant" data-message-id="card" data-message-author-role="assistant">
<section data-pel-impression="navigation_widget_impression">
<h3>报时验收</h3><p>定时任务</p><button data-pel-click="navigation_widget_click" onclick="show()">查看定时任务</button></section></div>
<div data-message-author-role="assistant">查看定时任务</div>
<div data-testid="hatch-status-panel-sliding-surface">
<section data-pel-impression="activity_scheduled_tasks_impression">
<button data-slot="collapsible-trigger" aria-expanded="true">1 项预定任务</button>
<div id="row" data-pel-click="status_task_context_menu_open">
<button class="items-start" onclick="show()"><div><span title="报时验收">报时验收</span></div><div>5分钟后</div><div>一次</div></button>
</div><button data-pel-click="status_activity_scheduled_tasks_see_all_click" onclick="list()">查看所有预定任务</button></section></div>
<template id="detail"><div role="dialog"><span>已定时</span><h2 data-slot="dialog-title">报时验收</h2>
<p data-slot="dialog-description">2027年1月1日14:06</p>
<div data-pel-impression="scheduled_task_detail_impression">
<button data-pel-click="status_task_manage_permissions_click" onclick="permissions()">权限</button>
<div><button data-pel-click="status_task_run_history_toggle_click" aria-expanded="true" onclick="this.ariaExpanded=String(this.ariaExpanded!=='true');this.nextElementSibling.hidden=this.ariaExpanded==='false'">运行记录</button><div>还未运行</div></div>
<button data-pel-click="status_task_edit_click" onclick="document.querySelector('textarea').value='编辑我的预定任务“报时验收”：';clearModal()">在聊天中编辑</button>
<button data-pel-click="status_task_run_now_click" onclick="window.runs++">立即运行</button>
<button data-pel-click="status_task_delete_click" onclick="ask()">删除</button>
</div></div></template>
<script>
window.runs=0;
function clearModal(){document.querySelector('[role=dialog]')?.remove()}
function show(){clearModal();document.body.append(detail.content.cloneNode(true))}
function list(){clearModal();document.body.insertAdjacentHTML('beforeend','<div role="dialog"><h2>预定任务</h2><div data-pel-impression="scheduled_tasks_panel_impression">'+row.outerHTML+'</div></div>')}
function ask(){clearModal();document.body.insertAdjacentHTML('beforeend','<div role="dialog"><h2>确认删除</h2><button onclick="show()">取消</button><button onclick="clearModal()">删除</button></div>')}
function permissions(){clearModal();document.body.insertAdjacentHTML('beforeend','<div role="dialog"><h2>设置</h2><h2>报时验收</h2><h2>连接器</h2><div role="button" data-slot="list-cell">浏览器</div></div>')}
</script>"""


def run(root,capture=None):
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        native=browser.new_page()
        native.route('**/*',lambda r:r.fulfill(body=PAGE,content_type='text/html; charset=utf-8'))
        native.goto('https://muse.ai/')
        rail=native.evaluate(rw.SCHEDULE_RAIL)
        assert rail['rows']==[dict(title=TITLE,lines=['5分钟后','一次'])],rail
        snap=native.evaluate(rs.REPLY_SNAPSHOT,[dict(after='anchor')])
        card,plain=snap['layout']['cards']
        assert not snap['layout']['controls']
        assert card['message']=='card' and card['label']=='查看定时任务' and plain is None
        native.evaluate("""()=>{
          history.replaceState({},'', '/thread/testing');
          document.querySelector('[data-message-id=anchor]').dataset.messageRole='user';
          document.querySelector('[data-message-id=anchor]').insertAdjacentHTML('beforebegin','<time>14:00</time>');
          document.body.insertAdjacentHTML('beforeend','<div data-testid="hatch-side-chats-panel-content"><button data-testid="hatch-thread-row" data-slot="context-menu-trigger" aria-current="page">最新旁聊</button></div>')
        }""")
        current=native.evaluate(rs.LATEST_SIDE)
        assert current['thread']=='testing' and current['user']=='anchor' and current['scheduled']
        key=dict(side='testing',user='anchor',after='anchor')
        mirrored=native.evaluate(rs.REPLY_SNAPSHOT,[key])
        assert mirrored['texts']==snap['texts'] and mirrored['layout']['stamps']==[[0,'14:00']]
        assert native.evaluate(rs.REPLY_SNAPSHOT,[dict(key,side='other')]) is None
        native.evaluate("""document.body.insertAdjacentHTML('beforeend','<div data-message-role="user" data-message-id="next">新一轮</div>')""")
        assert native.evaluate(rs.REPLY_SNAPSHOT,[key]) is None
        native.goto('https://muse.ai/')
        engine=SimpleNamespace(current_acc_id=OWNER,page=SimpleNamespace(js=lambda expr,**kw:native.evaluate(expr)))
        listener=SimpleNamespace(account=OWNER,closed=threading.Event(),moved='',verified_at=time.monotonic())
        api=SimpleNamespace(engine=engine,store=SimpleNamespace(get_account=lambda k:dict(enabled=True)))
        def start(params):
            native.evaluate('clearModal()')
            listener.verified_at=time.monotonic()
            panel=rw.SchedulePanel(api,listener)
            panel.context=params
            panel.click(panel.surface()['entry'])
            return panel
        def press(panel,kind,index=0):
            c=[c for c in rw.schedule_controls(panel.view) if c['kind']==kind][index]
            return panel.handle(rw.ScheduleRequest(account=OWNER,token='t'*32,session=panel.id,revision=panel.revision,action=c['id']))
        panel=start(dict(title=TITLE))
        assert panel.view['runs']=='还未运行'
        press(panel,'history')
        assert not panel.view['expanded']
        press(panel,'history')
        press(panel,'permissions')
        assert panel.view['entries'][0]['label']=='浏览器'
        panel=start(dict(title=TITLE))
        press(panel,'delete')
        assert panel.view['type']=='confirm'
        press(panel,'confirm')
        assert panel.view['type']=='detail'
        native.evaluate("document.querySelector('[data-slot=dialog-title]').textContent='另一任务'")
        try:press(panel,'run')
        except ValueError:pass
        else:raise AssertionError('changed task accepted')
        assert not native.evaluate('window.runs')
        panel=start(dict(title=TITLE))
        engine.current_acc_id='different'
        try:press(panel,'run')
        except ValueError:pass
        else:raise AssertionError('changed owner accepted')
        engine.current_acc_id=OWNER
        assert not native.evaluate('window.runs')
        panel=start(dict(title=TITLE))
        press(panel,'run')
        assert native.evaluate('window.runs')==1
        native.evaluate('clearModal();row.after(row.cloneNode(true))')
        assert not native.evaluate(rw.SCHEDULE_SURFACE,dict(title=TITLE))
        native.evaluate("document.querySelector('#row').remove()")
        errors=[]
        sent=[]
        changes=dict(schedules=rail)
        revision=1
        def serve(route):
            nonlocal panel
            req=route.request
            path=urlsplit(req.url).path
            if path.startswith('/studio/'):
                file=root/'public'/(path.split('/')[-1] or 'index.html')
                if file.is_file():return route.fulfill(path=str(file))
            if path=='/studio-chat/main':return route.fulfill(json=dict(account=OWNER,inbox='t'*32,cursor='anchor'))
            if path=='/studio-chat/inbox':
                if req.post_data_json['token']=='s'*32:
                    return route.fulfill(json=dict(account=OWNER,online=True,thread='testing',revision=1,
                        changes=dict(bubbles=mirrored['texts'],layout=mirrored['layout'],thread='testing')))
                return route.fulfill(json=dict(account=OWNER,online=True,revision=revision,changes=changes))
            if path=='/studio-chat/schedules':
                r=rw.ScheduleRequest(**req.post_data_json)
                assert r.account==OWNER and r.token in ('s'*32,'t'*32)
                if r.action=='close':return route.fulfill(json={})
                if not r.session:
                    panel=start(dict(title=r.title,message=r.message))
                    result=panel.show(panel.view)
                else:result=panel.handle(r)
                return route.fulfill(json=result)
            if path=='/studio-chat/turn':
                sent.append(req.post_data_json)
                return route.fulfill(json=dict(choices=[dict(message=dict(content='已收到'))]))
            route.fulfill(json=dict(accounts=[dict(id=OWNER,label='工作室',enabled=True,essential_ok=True,ok=True)],tasks=[],media=[],config={},paths={},native_turn=True))
        p=browser.new_page(viewport=dict(width=1540,height=920))
        p.route('**/*',serve)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.set_default_timeout(5500)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=pool]')
        p.locator('[data-switch]').first.click()
        expect(p.locator('#poolConnection.is-live')).to_contain_text('工作室')
        p.click('[data-t=chat]')
        expect(p.locator('.mc-bookings')).to_contain_text('5分钟后')
        expect(p.locator('.mc-list')).not_to_contain_text(TITLE)
        p.click('.mc-bookings .mc-day')
        expect(p.locator('.mc-booking')).not_to_be_visible()
        p.click('.mc-bookings .mc-day')
        p.click('.mc-booking')
        dialog=p.locator('.mc-book-dialog[open]')
        expect(dialog).to_contain_text('还未运行')
        if capture:
            dialog.screenshot(path=str(capture/'timed.png'))
            p.locator('.mc-bookings').screenshot(path=str(capture/'timedRail.png'))
        size=dialog.bounding_box()
        assert size['width']==420 and abs(size['height']-432)<2,size
        dialog.locator('.mc-book-history').click()
        expect(dialog.locator('.mc-book-runs')).to_have_count(0)
        dialog.locator('.mc-book-close').click()
        p.click('.mc-all-bookings')
        dialog.locator('.mc-booking').click()
        expect(dialog).to_contain_text('立即运行')
        p.keyboard.press('Escape')
        changes=dict(side=dict(thread='testing',anchor='anchor',token='s'*32))
        revision+=1
        expect(p.locator('.mc-book-card')).to_contain_text(TITLE)
        p.evaluate("document.documentElement.dataset.theme='dark'")
        if capture:p.locator('.mc-book-card').screenshot(path=str(capture/'timedCard.png'))
        assert p.locator('.mc-book-card').bounding_box()['width']==359
        expect(p.locator('.mc-list .mc-stamp')).to_have_text('14:00')
        expect(p.locator('.mc-book-card button')).to_have_count(1)
        p.click('.mc-book-card button')
        expect(dialog).to_contain_text('还未运行')
        p.set_viewport_size(dict(width=360,height=700))
        assert dialog.evaluate('d=>d.scrollWidth<=d.clientWidth+1')
        if capture:dialog.screenshot(path=str(capture/'timedDark.png'))
        dialog.locator('.mc-book-edit').click()
        ta=p.locator('.mc form textarea').first
        expect(ta).to_have_value(DRAFT)
        assert ta.evaluate('e=>e===document.activeElement&&e.selectionStart===e.value.length') and not sent
        p.keyboard.insert_text('改到明天')
        ta.press('Enter')
        expect(p.locator('.mc-list')).to_contain_text('已收到')
        assert sent[0]['schedule_account']==OWNER and sent[0]['messages']==[dict(role='user',content=DRAFT+'改到明天')]
        assert not errors,errors
        browser.close()

if __name__=='__main__':
    run(Path(__file__).resolve().parents[1],Path(sys.argv[1]) if len(sys.argv)>1 else None)
