from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
def run(root):
    with sync_playwright() as pl:
        browser=pl.chromium.launch(channel='chrome',headless=True)
        p=browser.new_page(viewport={'width':1440,'height':900})
        p.set_default_timeout(3200)
        errors=[];sent=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        def serve(r):
            path=urlsplit(r.request.url).path
            if path.startswith('/studio/'):
                f=root/'public'/(path.split('/')[-1] or 'index.html')
                if f.is_file():return r.fulfill(path=str(f.resolve()))
            if r.request.method=='POST':
                sent.append(r.request.post_data_json);return r.fulfill(status=400,json={'detail':'test'})
            if path=='/readyz':return r.fulfill(json={'accounts':1})
            return r.fulfill(json={'media':[],'accounts':[],'tasks':[],'config':{},'paths':{},'queue_timeout':3600,'studio':'2.1.0','delivery':'v2','ffmpeg':True})
        p.route('**/*',serve)
        p.goto('http://127.0.0.1:18610/studio/')
        text='薄雾从湖面升起，远处的小帆船驶向落日。'
        p.fill('#mvPrompt',text)
        def pick(key,name):
            p.click('#mv'+key+' .mvTrigger')
            p.get_by_role('menuitemradio',name=name,exact=True).click()
            assert p.input_value('#mvPrompt')==text
            assert p.inner_text('#mvLen')==str(len(text))+' 字'
        pick('Shot','缓慢推近')
        pick('Style','电影胶片')
        p.click('#mvStyle .mvTrigger')
        p.keyboard.press('Escape')
        assert not p.is_visible('#mvDirectionMenu')
        p.click('#mvShot .mvTrigger')
        p.click('#mvPrompt')
        assert not p.is_visible('#mvDirectionMenu')
        p.click('#mvBookmark')
        p.reload()
        assert '缓慢推近' in p.inner_text('#mvShot') and '电影胶片' in p.inner_text('#mvStyle')
        for width in [1440,1024,851,768,390,350,320]:
            p.set_viewport_size({'width':width,'height':800})
            p.click('#mvStyle .mvTrigger')
            box=p.locator('#mvDirectionMenu').bounding_box()
            assert box['x']>=0 and box['x']+box['width']<=width and box['y']>=0 and box['y']+box['height']<=800,(width,box)
            assert p.evaluate('document.body.scrollWidth')<=width
            p.keyboard.press('Escape')
        p.set_viewport_size({'width':1440,'height':900})
        p.click('#mvMore summary')
        field=p.locator('#mvTimeout')
        for width in [320,375,768,1440]:
            p.set_viewport_size({'width':width,'height':900})
            field.scroll_into_view_if_needed()
            box=p.locator('#mvMore summary').bounding_box()
            assert box['width']<110
            p.mouse.click(box['x']+box['width']+25,box['y']+box['height']/2)
            assert field.is_visible()
            assert p.evaluate("mvResetTimeout.getBoundingClientRect().right<=mvTimeout.getBoundingClientRect().right+1")
            assert p.evaluate("Math.abs(mvRes.getBoundingClientRect().top-mvTimeout.getBoundingClientRect().top)<1")
        field.fill('120')
        field.hover()
        for delta in [-110,110]:
            p.mouse.wheel(0,delta)
            p.wait_for_timeout(100)
            assert field.input_value()=='120' and field.evaluate('e=>e===document.activeElement')
        field.press('ArrowUp')
        assert field.input_value()=='121'
        field.press('ArrowDown')
        assert field.input_value()=='120'
        p.fill('#mvExtra','无字幕')
        def send():
            with p.expect_response(lambda r:r.request.method=='POST'):p.click('#mvGo')
            assert sent[-1]['prompt']==text
            return sent[-1].get('extra')
        assert send()=='无字幕，镜头运动：缓慢推近，视觉风格：电影胶片'
        assert sent[-1]['timeout']==120
        p.click('#mvResetTimeout')
        assert field.input_value()=='' and field.get_attribute('placeholder')=='自动'
        send()
        assert 'timeout' not in sent[-1]
        p.click('[data-kind=image]')
        assert '背景留白' in p.get_attribute('#mvExtra','placeholder') and p.input_value('#mvExtra')=='无字幕'
        assert not p.is_visible('#mvShot')
        assert send()=='无字幕，视觉风格：电影胶片'
        p.click('[data-kind=video]')
        assert '环境音' in p.get_attribute('#mvExtra','placeholder') and p.input_value('#mvExtra')=='无字幕'
        pick('Shot','平移跟拍')
        p.click('#mvStyle .mvClearTag')
        assert send()=='无字幕，镜头运动：平移跟拍'
        p.click('#mvShot .mvClearTag')
        p.fill('#mvExtra','')
        assert send()==None
        p.fill('#mvPrompt','')
        p.click('#mvPrompts')
        p.locator('.shelf .jobbuttons button').first.click()
        assert send()=='镜头运动：缓慢推近，视觉风格：电影胶片'
        p.click('#mvShot .mvTrigger');p.keyboard.press('ArrowRight');p.keyboard.press('Enter')
        assert '环绕主体' in p.inner_text('#mvShot')
        assert not errors,errors
        print(root,'OK',len(sent),'requests, 7 viewport sizes')
        browser.close()
if __name__=='__main__':
    run(Path(__file__).resolve().parents[1])
