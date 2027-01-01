"""Account switch, passive arrivals and quota transition without external traffic."""
from pathlib import Path
from urllib.parse import urlsplit
import sys
from playwright.sync_api import sync_playwright, expect


def delayed_history():
    from types import SimpleNamespace
    from threading import Event
    from unittest.mock import Mock, patch
    from fastapi import FastAPI
    import reply_stream as rs
    api=SimpleNamespace(engine=Mock(current_acc_id='demo'),app=FastAPI(),auth=lambda:None,
        ACCOUNT_POOL=Mock(),_bind_account_proxy=Mock(),_clear_account_proxy=Mock())
    api.ACCOUNT_POOL.acquire.return_value=dict(id='demo',cookies={})
    listeners={}
    rs.install_connections(api,listeners)
    connect=next(r.endpoint for r in api.app.routes if r.path=='/studio-chat/main')
    done=Event()
    def wait_for_close(reader,api):
        reader.closed.wait(4)
        done.set()
    with patch.object(rs,'reply_snapshot',side_effect=[None,None,dict(texts=[])]) as snapshot, \
            patch.object(rs.Inbox,'listen',wait_for_close):
        result=connect(rs.MainRequest(account='demo',cursor='native-cursor',manual=True))
        assert snapshot.call_count==3 and result['cursor']=='native-cursor'
        assert all(c.args[1]==[{'after':'native-cursor'}] for c in snapshot.call_args_list)
        assert api._mv_manual is listeners[result['inbox']]
        api.ACCOUNT_POOL.release.assert_called_once_with('demo')
        api._mv_manual.closed.set()
        assert done.wait(2)


def run(root,capture=None):
    delayed_history()
    ids=['aa1100112233','bb1100112233','cc1100112233','dd1100112233']
    accounts=[dict(id=k,label=v,enabled=i!=3,essential_ok=True,ok=True)
              for i,(k,v) in enumerate(zip(ids,['工作室','剪辑组','备用','停用']))]
    errors=[]
    sent=[]
    polls=[]
    moved={}
    replies={}
    def serve(route):
        req=route.request
        path=urlsplit(req.url).path
        if path.startswith('/studio/'):
            file=root/'public'/(path.split('/')[-1] or 'index.html')
            if file.is_file():return route.fulfill(path=str(file))
        if path=='/studio-chat/main':
            body=req.post_data_json
            k=body['account']
            if k==ids[2]:return route.fulfill(status=409,json=dict(detail='尚未连接'))
            return route.fulfill(json=dict(account=k,inbox=k*2,cursor='after-'+k))
        if path=='/studio-chat/inbox':
            body=req.post_data_json
            k=body['token'][:12]
            if body.get('close'):return route.fulfill(json=dict(closed=True))
            polls.append(k)
            return route.fulfill(json=dict(account=k,online=True,moved=moved.get(k),thread='',
                revision=int(k in replies),changes=dict(bubbles=[replies.get(k)])))
        if path=='/studio-chat/turn':
            sent.append(req.post_data_json)
            return route.fulfill(json=dict(choices=[dict(message=dict(content='已收到'))]))
        route.fulfill(json=dict(accounts=accounts,tasks=[],media=[],config={},paths={},native_turn=True))
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        import reply_stream
        main=browser.new_page()
        main.route('**/*',lambda route:route.fulfill(body='<textarea></textarea><div data-message-id="anchor"><div data-message-author-role="assistant">旧消息</div></div>',content_type='text/html; charset=utf-8'))
        main.goto('https://muse.ai/')
        def snapshot(cursor):
            return main.evaluate(reply_stream.REPLY_SNAPSHOT,[dict(after=cursor)])
        assert snapshot('anchor')['texts']==[] and snapshot('not-mounted') is None
        main.evaluate("""()=>document.body.insertAdjacentHTML('beforeend',
          '<div data-message-id="new"><div data-message-author-role="assistant">新消息</div></div>'.repeat(2))""")
        assert snapshot('anchor')['texts']==['新消息','新消息']
        main.goto('https://muse.ai/thread/new')
        assert snapshot('anchor') is None
        main.close()
        p=browser.new_page(viewport=dict(width=1550,height=940))
        p.route('**/*',serve)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.set_default_timeout(5000)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=pool]')
        buttons=p.locator('[data-switch]')
        expect(buttons.nth(3)).to_be_disabled()
        buttons.first.click()
        expect(p.locator('#poolConnection.is-live')).to_contain_text('工作室')
        for w in (390,1550):
            p.set_viewport_size(dict(width=w,height=940))
            for theme in ('dark','light'):
                p.evaluate('v=>document.documentElement.dataset.theme=v',theme)
                assert p.locator('#poolConnection').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        if capture:
            p.locator('#tab-pool').screenshot(path=str(capture/'pool.png'))
            p.set_viewport_size(dict(width=390,height=870))
            p.locator('.mv-pool-head').screenshot(path=str(capture/'phone.png'))
            p.set_viewport_size(dict(width=1550,height=940))
        assert not sent
        replies[ids[0]]='账号一主动消息'
        expect(p.locator('.mc-list')).to_contain_text('账号一主动消息')
        buttons.nth(2).click()
        expect(buttons.nth(1)).to_be_enabled()
        expect(p.locator('#poolConnection.is-live')).to_contain_text('工作室')
        buttons.nth(1).click()
        expect(p.locator('#poolConnection.is-live')).to_contain_text('剪辑组')
        replies[ids[0]]='不应显示'
        replies[ids[1]]='账号二主动消息'
        polls.clear()
        expect(p.locator('.mc-list')).to_contain_text('账号二主动消息')
        assert set(polls)=={ids[1]} and not sent
        p.fill('#findAccount','备用')
        expect(p.locator('#poolConnection.is-live')).to_contain_text('剪辑组')
        p.click('[data-t=chat]')
        expect(p.locator('.mc-account')).to_contain_text('剪辑组')
        expect(p.locator('.mc-list')).not_to_contain_text('不应显示')
        p.reload()
        expect(p.locator('.mc-wire.online')).to_contain_text('已连接')
        expect(p.locator('.mc-list').get_by_text('账号二主动消息',exact=True)).to_have_count(1)
        p.context.set_offline(True)
        expect(p.locator('.mc-wire')).to_contain_text('网络已断开')
        p.context.set_offline(False)
        expect(p.locator('.mc-wire.online')).to_contain_text('已连接')
        if capture:p.locator('.mc-profile').screenshot(path=str(capture/'profile.png'))
        p.locator('.mc form textarea').first.fill('接着说')
        p.locator('.mc form textarea').first.press('Enter')
        expect(p.locator('.mc-list')).to_contain_text('已收到')
        assert sent[-1]['temporary_account']==ids[1]
        moved[ids[1]]=ids[0]
        expect(p.locator('.mc-account')).to_contain_text('工作室')
        p.click('[data-t=pool]')
        expect(p.locator('#poolConnection.is-live')).to_contain_text('工作室')
        expect(p.locator('#poolCaption')).not_to_contain_text('临时指定')
        assert not errors,errors
        browser.close()


if __name__=='__main__':
    run(Path(__file__).resolve().parents[1],Path(sys.argv[1]) if len(sys.argv)>1 else None)
