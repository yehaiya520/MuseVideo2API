"""Task owner display and pool renames, using isolated fixtures and real UI controls."""
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect


def run(root):
    desktop=(root/'public/operations.js').is_file()
    first,second,third='11110abc09fe','22220abc09fe','3333fedc3210'
    before,middle='aabb00000001','aabb00000003'
    accounts=[dict(id=k,label=name,enabled=True,essential_ok=True)
              for k,name in [(before,'首行'),(first,'18'),(middle,'中间行'),(second,'创作组'),(third,third)]]
    now=int(time.time())
    tasks=[
        dict(id='rotating',kind='video',account=second,status='completed',prompt='换号测试',
             created_at=now-60,updated_at=now,
             account_route=[dict(account=first,at=now-45,attempt=1,quota=0),
                            dict(account=second,at=now-20,attempt=2,quota=1)],
             mv_activity=dict(account=second[-8:],steps=['检查资料'])),
        dict(id='legacy',kind='image',account=third[-8:],status='completed',
             prompt='历史短编号',created_at=now-300),
        dict(id='ambiguous',kind='video',account=first[-8:],status='completed',
             prompt='冲突短编号',created_at=now-400),
        dict(id='deleted',kind='chat',account='aaaa0abc09fe',status='completed',
             prompt='已删除的账号',created_at=now-500)]
    errors=[]
    def serve(route):
        req=route.request
        path=urlsplit(req.url).path
        if path.startswith('/studio/'):
            file=root/'public'/(path.split('/')[-1] or 'index.html')
            if file.is_file():
                return route.fulfill(path=str(file))
        if req.method=='PATCH':
            assert path=='/admin/accounts/'+first
            row=next(a for a in accounts if a['id']==first)
            row['label']=req.post_data_json['label']
            return route.fulfill(json=row)
        if req.method=='DELETE':
            target=path.split('/')[-1]
            accounts[:]=[a for a in accounts if a['id']!=target]
            return route.fulfill(status=204)
        route.fulfill(json=dict(accounts=accounts,tasks=tasks,media=[],config={},paths={}))
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge' if desktop else 'chrome',headless=True)
        context=browser.new_context(viewport=dict(width=1460,height=930))
        context.route('**/*',serve)
        def page(tab):
            p=context.new_page()
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.set_default_timeout(6500)
            p.goto('http://127.0.0.1:18610/studio/')
            p.click('[data-t='+tab+']')
            return p
        p=page('chat')
        def select(prompt):
            p.locator('.mc-task').filter(has_text=prompt).click()
            p.wait_for_selector('.mc-detail[open]')
        owner=p.locator('.mc-summary .mc-owner')
        select('换号测试')
        expect(owner).to_contain_text('账号(4) · 创作组 · '+second)
        p.locator('.mc-step-label').filter(has_text='检查资料').click()
        expect(owner).to_contain_text('账号(4) · 创作组 · '+second)
        p.locator('.mc-step-label').filter(has_text='已分配账号').click()
        expect(owner).to_contain_text('账号(2) · 18 · '+first)
        pool=page('pool')
        pool.on('dialog',lambda dialog:dialog.accept('创作组') if dialog.type=='prompt' else dialog.accept())
        def row(aid):
            return pool.locator('#poolBody tr' if desktop else '#users article').filter(has_text=aid)
        def action(aid,name):
            if desktop:
                row(aid).locator('.more-trigger').click()
            row(aid).get_by_text(name,exact=True).click()
        def position(aid,n):
            if desktop:
                expect(row(aid).locator('.mv-position')).to_have_text(str(n))
            else:
                expect(row(aid)).to_contain_text('账号('+str(n)+')')
        position(first,2)
        pool.fill('#findAccount',first)
        expect(pool.locator('#poolBody tr' if desktop else '#users article')).to_have_count(1)
        position(first,2)
        pool.fill('#findAccount','')
        position(second,4)
        action(first,'改名')
        expect(owner).to_contain_text('账号(2) · 创作组 · '+first)
        expect(p.locator('.mc-summary h2')).to_contain_text('已分配账号(2)')
        remove='删除' if desktop else '移除'
        action(middle,remove)
        position(second,3)
        expect(p.locator('.mc-steps')).to_contain_text('切换账号(3) · 创作组 · '+second)
        action(before,remove)
        position(first,1)
        position(second,2)
        expect(owner).to_contain_text('账号(1) · 创作组 · '+first)
        expect(p.locator('.mc-summary h2')).to_contain_text('已分配账号(1)')
        pool.click('[data-t=tasks]')
        expect(pool.locator('#taskBody' if desktop else '#jobRows')).to_contain_text('账号(2) · 创作组 · '+second)
        pool.close()
        p.set_viewport_size(dict(width=390,height=780))
        expect(p.locator('.mc-detail-head time')).to_contain_text('账号(1) · 创作组 · '+first)
        p.set_viewport_size(dict(width=1460,height=930))
        p.keyboard.press('Escape')
        for prompt,text in [('历史短编号','账号(3) · 未设置别名 · '+third),('冲突短编号','完整 ID 未确认'),
                            ('已删除的账号','账号 · aaaa0abc09fe')]:
            select(prompt)
            expect(owner).to_contain_text(text)
            p.keyboard.press('Escape')
        p.reload()
        p.click('[data-t=chat]')
        p.locator('.mc-rail button').nth(2).click()
        p.get_by_role('button',name='账号(1) · 创作组 · '+first,exact=True).click()
        expect(p.locator('.mc-task')).to_have_count(1)
        select('换号测试')
        expect(owner).to_contain_text('账号(2) · 创作组 · '+second)
        assert not errors,errors
        browser.close()
        print('PASS full IDs, collision, rename, active step, compact layout, old tasks and filtering',root)


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1])
