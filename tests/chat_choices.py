"""Muse clarification cards, with local mock responses and no upstream traffic."""
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def run(root, capture=None):
    labels=['拍60秒分段短剧，批准拼接','压成30秒单条，不拼接']
    stress=os.getenv('MV_TEST_STRESS')=='1'
    if stress:
        labels=['同名','同名','长选项'*110,*[f'选择 {i}' for i in range(18)],*labels]
    question='开拍前只确认一件事。四个场景从白天到黑夜，要保留完整对白，还是压成一条？'
    posts,errors,uploads=[],[],[]
    envelopes=[]
    def route(r):
        path=urlsplit(r.request.url).path
        if path.startswith('/studio/'):
            file=root/'public'/path.split('/')[-1] if not path.endswith('/') else root/'public'/'index.html'
            if file.is_file():
                return r.fulfill(path=str(file))
        if path=='/studio-chat/capabilities':return r.fulfill(json={'original_files':True})
        if r.request.method=='POST':
            assert path=='/studio-chat/turn',path
            envelopes.append(r.request.post_data_json)
            uploads.append(r.request.post_data_json['files'])
            messages=r.request.post_data_json['messages']
            posts.append(messages)
            if len(posts)==3:
                return r.fulfill(json={'choices':[{'message':{'content':'色调呢？','mv_widgets':[
                    dict(kind='choices',options=['暖色','冷色'])]}}]})
            delta={'content':'已选暖色，保留原来的两张图。'}
            if len(posts)==1:
                group=dict(kind='choices',options=labels)
                if stress:group['disabled']=[True]+[False]*(len(labels)-1)
                delta={'content':question,'mv_widgets':[group,group]}
            body='data: '+json.dumps({'choices':[{'delta':delta}]})+'\n\ndata: [DONE]\n\n'
            return r.fulfill(body=body,content_type='text/event-stream')
        return r.fulfill(json=dict(media=[],tasks=[],accounts=[],paths={},config={}))

    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',headless=True)
        c=b.new_context(viewport=dict(width=1120,height=900))
        c.route('**/*',route)
        def open_page():
            p=c.new_page()
            p.set_default_timeout(6000)
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.goto('http://127.0.0.1:18610/studio/')
            p.click('[data-t=chat]')
            p.wait_for_selector('.mc [data-act=send]:enabled')
            return p
        p=open_page()
        def send(text):
            p.fill('.mc textarea',text)
            p.press('.mc textarea','Enter')
            p.wait_for_selector('.mc-row:last-child .mc-actions')
        files=p.locator('.mc input[type=file]')
        files.set_input_files([str(root/'public'/name) for name in ('nailong.png','nailong-work.png')])
        p.wait_for_selector('.mc-strip>div:nth-child(2)')
        send('请先用文字给这两张图编一段短剧')
        card=p.locator('.mc-choices').first
        assert card.locator('button').all_text_contents()==labels
        if stress:
            assert card.locator('button').first.is_disabled() and card.locator('button').nth(1).is_enabled()
        initial=uploads[0]
        assert len(initial)==2 and initial[0]!=initial[1]
        send('无关的话题')
        other=open_page()
        other.wait_for_selector('.mc-choices button')
        p.fill('.mc textarea','另一个草稿')
        files.set_input_files(str(root/'public'/'nailong.png'))
        p.wait_for_selector('.mc-strip>div')
        card.locator('button').last.evaluate('b=>{b.click();b.click()}')
        p.get_by_text('色调呢？',exact=True).wait_for()
        assert p.input_value('.mc textarea')=='另一个草稿' and p.locator('.mc-strip>div').count()==1
        assert len(posts)==3 and uploads[-1]==initial
        assert envelopes[-1]['detached'] and envelopes[-1]['choice_reply']
        assert posts[-1][-1]['content']==labels[-1]
        assert question in posts[-1][-2]['content'] and '无关的话题' not in str(posts[-1])
        assert p.locator('.mc-row.mine').last.locator('.mc-text').inner_text()==labels[-1]
        assert p.locator('.mc-row.mine').last.locator('img').count()==0
        assert card.locator('button:disabled').count()==len(labels)
        other.locator('.mc-choices button').nth(1).click()
        other.get_by_text('问题状态已更新',exact=False).wait_for()
        assert len(posts)==3
        other.close()
        for w,theme in [(1120,'dark'),(390,'light'),(320,'dark')]:
            p.emulate_media(color_scheme=theme)
            p.set_viewport_size(dict(width=w,height=800))
            assert card.evaluate('el=>el.scrollWidth<=el.clientWidth && document.body.scrollWidth<=innerWidth')
            if capture:
                bubble=p.locator('.mc-rich').filter(has_text=question)
                bubble.screenshot(animations='disabled',path=str(capture/f'choice-{w}.png'))
        p.set_viewport_size(dict(width=1120,height=900))
        p.reload()
        p.wait_for_selector('.mc-choices [aria-pressed=true]:disabled')
        assert p.input_value('.mc textarea')=='另一个草稿'
        p.locator('.mc-choices').last.locator('button').first.press('Enter')
        p.locator('.mc-row:last-child .mc-rich').filter(has_text='已选暖色').wait_for()
        assert len(posts)==4 and uploads[-1]==initial
        assert not envelopes[-1]['detached'] and envelopes[-1]['choice_reply']
        assert posts[-1][-1]['content']=='暖色'
        assert labels[-1] in posts[-1][-3]['content'] and '另一个草稿' not in str(posts[-1])
        assert '无关的话题' not in str(posts[-1])
        p.reload()
        p.wait_for_selector('.mc [data-act=send]:enabled')
        assert p.locator('.mc-choices [aria-pressed=true]:disabled').all_text_contents()==[labels[-1],'暖色']
        assert len(posts)==4 and not errors,(len(posts),errors)
        print('PASS nested choices, ordered media, draft isolation, stale tab, reload, keyboard and double click')
        b.close()


if __name__=='__main__':
    run(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1],
        Path(sys.argv[2]) if len(sys.argv)>2 else None)
