"""Check the task inspector in Chrome with an isolated, fixed local calendar."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def run(root, capture=None):
    now = datetime(2026, 12, 28, 15, tzinfo=timezone(timedelta(hours=8)))
    turns, errors = [], []
    def turn(days, hour, minute, title, summary, account='A'):
        at = (now - timedelta(days=days)).replace(hour=hour, minute=minute)
        turns.append(dict(time=int(at.timestamp()*1000), kind='chat', prompt=title,
                          answer=summary, nativeSummary=summary, account=account, attachments=[]))

    turn(0, 14, 15, '查找打开通道方法', 'Checked reference video and created options')
    turn(0, 14, 10, '查 Muse 视频参考视频能力', '查阅参考资料，核实参考视频支持', 'B')
    turn(0, 13, 34, '详查视频参数生成能力', 'Built Muse Video reference video checker page')
    turn(3, 8, 50, '读取音频验收时间轴文件', '读取音频验收时间轴文件')
    turn(4, 8, 50, '重跑夏日短片', '准备了两个短片选项', 'B')
    turn(5, 20, 44, '生成夏日短片', '生成并保存了短片')
    turn(5, 20, 42, '核实视频大模型名称', 'Verified model name from memory')
    turn(5, 20, 40, '核实视频大模型和音频传递', 'Found 11 memory results for video model name')
    turn(5, 20, 38, '检查文件', 'A'*300)
    remote = []
    def route(r):
        path = urlsplit(r.request.url).path
        if path=='/v1/media/sample.png':
            return r.fulfill(content_type='image/svg+xml',body='<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"></svg>')
        if path.startswith('/studio/'):
            f = root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():
                return r.fulfill(path=str(f))
        r.fulfill(json=dict(tasks=remote, accounts=[], config={}, paths={}, media=[], studio='2.3.1'))

    with sync_playwright() as pw:
        b = pw.chromium.launch(channel='chrome', headless=True)
        p = b.new_page(viewport=dict(width=1440, height=826), timezone_id='Asia/Shanghai',
                       device_scale_factor=1.5, reduced_motion='reduce')
        p.clock.set_fixed_time(now)
        p.route('**/*', route)
        p.on('pageerror', lambda exc: errors.append(str(exc)))
        p.set_default_timeout(4500)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc-activity')
        p.evaluate("""async rows=>{
            const db=await new Promise(ok=>{const req=indexedDB.open('mv-main-conversation');req.onsuccess=()=>ok(req.result)});
            const tx=db.transaction('turns','readwrite');
            for (const row of rows)tx.objectStore('turns').put(row);
            await new Promise(ok=>tx.oncomplete=ok);db.close()
        }""", turns)
        p.reload()
        p.click('[data-t=chat]')
        p.wait_for_function("document.querySelector('.mc-wire')?.textContent==='等待账号连接'")
        assert not p.locator('.mc-wire.online').count()
        days = p.locator('.mc-day')
        assert days.all_text_contents() == ['今天','Dec 25','Dec 24','Dec 23']
        assert p.locator('.mc-task time').all_text_contents()[:4] == ['14:15','14:10','13:34','8:50']
        assert p.locator('.mc-task-icon.research').count() >= 2
        p.evaluate("window.firstTask=document.querySelector('.mc-task')")
        p.locator('.mc-rail button').first.click()
        assert p.evaluate("firstTask===document.querySelector('.mc-task')"), 'unchanged task list was rebuilt'
        p.locator('.mc-task').first.hover()
        if capture:
            p.locator('.mc-side').screenshot(path=str(capture/'task-open.png'))
        for i in (1,2,3):
            days.nth(i).locator('svg').click()
            assert days.nth(i).get_attribute('aria-expanded') == 'false'
        assert p.locator('.mc-task:visible').count() == 3
        if capture:
            p.locator('.mc-side').screenshot(path=str(capture/'task-folded.png'))
        p.reload()
        p.click('[data-t=chat]')
        p.wait_for_function("document.querySelector('.mc-wire')?.textContent==='等待账号连接'")
        assert not p.locator('.mc-wire.online').count()
        assert p.locator('.mc-task:visible').count() == 3
        days.nth(1).press('Enter')
        assert p.locator('.mc-task:visible').count() == 4
        days.nth(2).press('Space')
        assert p.locator('.mc-task:visible').count() == 5
        p.locator('.mc-task').first.click()
        p.wait_for_selector('.mc-detail[open]')
        p.keyboard.press('Escape')
        p.locator('.mc-rail button').nth(2).click()
        p.get_by_role('button',name='账号 · B',exact=True).click()
        assert days.all_text_contents() == ['今天','Dec 24']
        assert p.locator('.mc-task:visible').count() == 2
        p.locator('.mc-activity>button').first.click()
        remote.append(dict(id='previous',prompt='上年任务',kind='image',result={'url':'/v1/media/sample.png'},created_at=now.replace(year=2025).timestamp(),
                           status='completed', account='B',mv_activity={
                               'task_state':'已完成','generating':{'1':'正在生成...'},
                               'title':'核实视频尺寸','steps':['已开始','读取尺寸','子智能体 01','核对时长'],
                               'details':[dict(index=1,label='读取尺寸',body='实测尺寸为 720×960。'),
                                          dict(index=3,label='核对时长',body='共 15 秒。')]}))
        p.click('.mc-side-close')
        p.locator('.mc-shortcuts button').first.click()
        p.wait_for_selector('.mc-day[data-day="2025-12-28"]')
        assert days.last.inner_text() == 'Dec 28, 2025'
        assert days.nth(3).get_attribute('aria-expanded') == 'false'
        days.nth(3).click()
        p.locator('.mc-task').last.click()
        before=p.eval_on_selector('.mc-activity','e=>e.scrollTop')
        assert not p.locator('.mc-generating').count()
        assert '查看作品' not in p.inner_text('.mc-summary')
        p.locator('.mc-summary .mc-tile').click()
        p.wait_for_selector('.mc-theater img')
        assert p.is_visible('.mc-side') and p.is_visible('#operations .mc')
        assert p.eval_on_selector('.mc-activity','e=>e.scrollTop')==before
        p.click('.mc-theater .mc-exit')
        assert not p.is_visible('.mc-theater') and p.is_visible('.mc-detail')
        p.keyboard.press('Escape')
        assert p.is_visible('.mc-side')
        days.nth(2).click()
        p.locator('.mc-task').first.click()
        p.locator('.mc-summary').get_by_text('定位到消息',exact=True).click()
        assert p.is_visible('.mc-side') and not p.is_visible('.mc-detail')
        assert days.nth(2).get_attribute('aria-expanded') == 'false'
        target=p.locator(f"#turn-{turns[0]['time']}-0")
        assert 'Checked reference' in target.inner_text()
        assert target.evaluate('e=>{const r=e.getBoundingClientRect(),f=e.closest(".mc-feed").getBoundingClientRect();return r.top>=f.top&&r.bottom<=f.bottom}')
        p.locator('.mc-shortcuts button').first.click()
        assert p.is_visible('.mc-side')
        for width, height in [(1030,720),(390,750),(320,480),(760,360)]:
            p.set_viewport_size(dict(width=width,height=height))
            assert p.eval_on_selector('.mc-activity','e=>e.clientWidth>=e.scrollWidth && e.clientHeight>105')
            p.locator('.mc-task').last.click()
            p.wait_for_selector('.mc-detail[open]')
            step=p.locator('.mc-steps button').nth(1)
            assert step.locator('.mc-step-label').inner_text()=='读取尺寸'
            assert step.inner_text().count('读取尺寸')==1
            step.click()
            if width>690:
                assert '720×960' in p.inner_text('.mc-summary')
                p.locator('.mc-steps button').filter(has_text='核对时长').click()
                assert '15 秒' in p.inner_text('.mc-summary') and '720×960' not in p.inner_text('.mc-summary')
            else:
                assert 'SUBAGENT 01' in p.inner_text('.mc-steps')
                assert step.get_attribute('aria-expanded')=='true'
                assert '720×960' in p.inner_text('.mc-steps .mc-summary')
            p.keyboard.press('Escape')
        p.set_viewport_size(dict(width=390,height=750))
        p.locator('.mc-task').first.click()
        p.locator('.mc-summary').get_by_text('定位到消息',exact=True).click()
        assert 'Checked reference' in p.inner_text('.mc-preview-text')
        p.keyboard.press('Escape')
        assert p.is_visible('.mc-side')
        p.click('.mc-side-close')
        assert not p.is_visible('.mc-side')
        assert p.evaluate("localStorage.getItem('mv.side')")=='closed'
        p.set_viewport_size(dict(width=1440,height=826))
        p.reload()
        p.click('[data-t=chat]')
        p.wait_for_selector('.mc-list .mc-row')
        assert not p.is_visible('.mc-side')
        remote.append(dict(id='delegate',prompt='检查委托',kind='video',created_at=now.timestamp()+1,
                           status='running',account='B',mv_activity={
                               'title':'委托重绘','task_state':'进行中','generating':{'1':'正在生成...'},
                               'steps':['已开始','已委托重绘','子智能体 01','检查素材'],
                               'details':[dict(index=3,label='检查素材',body='已核实尺寸。')]}))
        remote.extend([
            dict(id='native-error',prompt='错误样本',kind='video',created_at=now.timestamp()-3,account='B',
                 status='completed',mv_activity={'title':'官页生成错误','task_state':'错误',
                    'description':'长摘要'*70+'保留结尾','steps':['已开始','素材生成失败'],
                    'details':[dict(index=1,label='素材生成失败',body='错误码 `original_error`')]}),
            dict(id='scheduled',prompt='定时样本',kind='video',created_at=now.timestamp()-4,account='B',
                 status='completed',mv_activity={'title':'每周提醒','task_state':'已定时',
                    'schedule':{'enabled':True,'body':'每周一 10:00\n已启用\n运行记录\n成功'}}),
            dict(id='warmup',prompt='测试工作区预热',kind='video',created_at=now.timestamp(),account='A',
                 status='failed',error='90 秒内没有取得 Muse 送达结果。',mv_activity={'status':'正在预热'}),
            dict(id='declined',prompt='测试原文回显',kind='video',created_at=now.timestamp()-5,account='A',
                 status='failed',error='该请求违反了内容政策。',mv_activity={'reply':'该请求违反了内容政策。'})])
        p.locator('.mc-shortcuts button').first.click()
        for width in (1440,390):
            p.set_viewport_size(dict(width=width,height=826))
            p.locator('.mc-task').filter(has_text='委托重绘').click()
            row=p.locator('.mc-steps>button + .mc-generating[role=status]')
            assert row.inner_text()=='正在生成...'
            assert row.evaluate("e=>e.nextElementSibling.tagName==='H3' && e.tabIndex===-1 && e.offsetHeight===44")
            assert row.locator('svg').evaluate("e=>getComputedStyle(e).animationName==='none'")
            assert p.locator('.mc-steps>button').count()==3
            p.locator('.mc-steps>button').last.click()
            assert '已核实尺寸' in p.inner_text('.mc-summary')
            p.keyboard.press('Escape')
        p.set_viewport_size(dict(width=1440,height=826))
        error=p.locator('.mc-task').filter(has_text='官页生成错误')
        assert error.get_attribute('data-state')=='错误' and error.locator('.mc-task-icon.failed').count()==1
        assert '保留结尾' in error.get_attribute('title')
        error.click()
        assert p.inner_text('.mc-detail-head small.bad')=='错误'
        assert p.locator('.mc-steps>button').count()==2
        assert p.inner_text('.mc-summary h2')=='素材生成失败'
        assert 'original_error' in p.inner_text('.mc-summary')
        assert p.locator('.mc-detail').evaluate('e=>[e.offsetWidth,e.offsetHeight]')==[960,700]
        assert p.locator('.mc-steps>button').first.evaluate("e=>getComputedStyle(e).padding")=='8px 16px 8px 8px'
        assert p.locator('.mc-summary code').evaluate("e=>getComputedStyle(e).fontSize")=='15px'
        p.keyboard.press('Escape')
        scheduled=p.locator('.mc-task').filter(has_text='每周提醒')
        assert scheduled.get_attribute('data-state')=='已定时' and not scheduled.locator('.active').count()
        scheduled.click()
        assert '每周一 10:00' in p.inner_text('.mc-detail') and '运行记录' in p.inner_text('.mc-detail')
        assert not p.locator('.mc-steps').count()
        p.keyboard.press('Escape')
        p.locator('.mc-task').filter(has_text='测试工作区预热').click()
        assert '工作台已创建任务' in p.inner_text('.mc-summary')
        p.keyboard.press('Escape')
        p.locator('.mc-task').filter(has_text='测试原文回显').click()
        assert p.inner_text('.mc-summary').count('该请求违反了内容政策。')==1
        assert '预热' not in p.inner_text('.mc-summary')
        assert not errors,errors
        b.close()
        print('OK sidebar',root)


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1],
        Path(sys.argv[2]) if len(sys.argv)>2 else None)
