"""Real MediaRecorder + virtual microphone. Recognition events are deterministic."""
import argparse
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

MOCK = r"""
window.sessions=[];
window.SpeechRecognition=class {
  start(){sessions.push(this);this.onstart()}
  say(...parts){this.onresult({results:parts.map(transcript=>[{transcript}])})}
  stop(){setTimeout(()=>{if(this.final)this.say(this.final);this.onend()},60)}
  abort(){this.onend()}
  fail(error){this.onerror({error});this.onend()}
};
if(sessionStorage.textOnly)window.MediaRecorder=undefined;
if(sessionStorage.audioOnly)window.SpeechRecognition=window.webkitSpeechRecognition=undefined;
const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
window.streams=[];
navigator.mediaDevices.getUserMedia=async opts=>{
  if(window.denied)throw new DOMException('permission','NotAllowedError');
  const stream=await get(opts);
  streams.push(stream);
  if(window.delayed)await new Promise(resolve=>window.releaseMic=resolve);
  return stream
};
"""

def run(root, seconds=3, capture=None, browser='chrome'):
    posts, errors = [], []
    def serve(route):
        path=urlsplit(route.request.url).path
        if path.startswith('/studio/'):
            f=root/'public'/(path.split('/')[-1] or 'index.html')
            if f.is_file():return route.fulfill(path=str(f))
        if route.request.method=='POST':posts.append(path)
        route.fulfill(json=dict(media=[],tasks=[],accounts=[],paths={},config={}))

    with sync_playwright() as pl:
        b=pl.chromium.launch(channel=browser,headless=True,args=[
            '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
        p=b.new_page(viewport=dict(width=1220,height=840))
        p.set_default_timeout(5500)
        p.on('pageerror',lambda err: errors.append(str(err)))
        p.route('**/*',serve)
        p.add_init_script(MOCK)
        p.goto('http://127.0.0.1:18610/studio/')
        p.click('[data-t=chat]')
        send=p.locator('.mc-bar [data-act=send]')
        mic=p.locator('.mc-bar [data-act=dictate]')
        field=p.locator('.mc-bar textarea')
        panel=p.locator('.mc-voice')
        controls=p.locator('.mc-recording')
        def phase(name):
            p.wait_for_selector('.mc-voice[data-state='+name+']')
        def session(n):
            p.wait_for_function('n=>sessions.length===n',arg=n)
        def capture_box(name):
            if capture:p.locator('.mc-box').screenshot(path=str(capture/(name+'.png')))
        # Exercise the same pure rule function as the composer, without exposing a public hook.
        js=(root/'public'/'conversation.js').read_text('utf8')
        correction=js[js.index('const voicePairs='):js.index('function punctuateVoice(')]
        cases=[
            ('镜头缓慢推禁','镜头缓慢推进'),
            ('保持人物形象的一致姓','保持人物形象的一致性'),
            ('采用电影级的运静','采用电影级的运镜'),
            ('生成一段视屏，镜头缓慢推禁，保持画面一致姓','生成一段视频，镜头缓慢推进，保持画面一致性'),
            ('提高图片分辩率，提取视频关键针','提高图片分辨率，提取视频关键帧'),
            ('打开浏揽器，自动补全标点符合','打开浏览器，自动补全标点符号'),
            ('请确任一下会议时间，解决这个问提','请确认一下会议时间，解决这个问题'),
            ('采用电影级的运静。运静老师您好','采用电影级的运镜。运静老师您好'),
            ('镜头推禁5米，保持16:9，调到24fps','镜头推进5米，保持16:9，调到24fps'),
            ('镜头推禁。她说“镜头推禁”','镜头推进。她说“镜头推禁”'),
            ('镜头缓慢推禁','镜头缓慢推进',[['镜头缓慢推禁',.93],['镜头缓慢推近',.9]]),
            ('视频时常为5秒','视频时长为5秒',[['视频时常为5秒',.9],['视频时长为5秒',.86]]),
            ('视频时常为5秒','视频时常为5秒',[['视频时常为5秒',.9],['视频时长为5秒',.5]]),
            ('视频时常为5秒','视频时常为5秒',[['视频时常为5秒',.9],['视频时长为8秒',.87]]),
            ('视频时常有变化','视频时常有变化',[['视频时常有变化',.9],['视频时长有变化',.87]]),
            ('视频时常为5秒','视频时常为5秒',[['视频时常为5秒',0],['视频时长为5秒',0]]),
        ]
        for raw in ('推近镜头','镜头缓慢推近','保持人物形象的一致性','电影里的运静老师','我叫运静',
                    '请保留电视屏幕','这个电视屏幕很亮','生活必需品','请检察机关核实','按要求登陆海岛',
                    '视频时常为5秒','视频时常卡顿','今天在见面之前','字母 A 和 B','镜头。运静',
                    '镜头运静.mp4','https://example.org/镜头推禁','我说的是《镜头推禁》','“镜头推禁”',
                    '「采用电影级的运静」','镜头叫做运静','这个问提怎么写','镜头推禁_v2','保持 3.14 和 12:30',
                    '这段视频的声音平衡很好','提取录音平均音量','视频中有一部分静止的画面',
                    '把视频里这部分静音','镜头里的这部分静物','请保留片尾的文字目录',
                    '镜头推禁的原文','自动添加标点符合我的要求','这段话没有需要处理的地方',''):
            cases.append((raw,raw))
        actual=p.evaluate('items=>{'+correction+'''
          if(voicePairs.some(([w,errors])=>errors.split(' ').some(e=>e.length!==w.length)))throw Error('offset');
          return items.map(([s,expected,alts=[]])=>{
            const vote=voiceCandidates(alts.map(([transcript,confidence])=>({transcript,confidence})),0);
            return correctVoice(s,vote?[vote]:[])
          })
        }''',cases)
        for case,result in zip(cases,actual):
            assert result==case[1],(case,result)
        rule=js[js.index('function punctuateVoice('):js.index(' let lastRecording=')]
        examples=[
            ('大家好我是林小明同志今天我非常感激大家来听我讲课谢谢','大家好，我是林小明同志。今天我非常感激大家来听我讲课。谢谢！'),
            ('你觉得这个方案怎么样如果没有问题我们就按这个方案继续','你觉得这个方案怎么样？如果没有问题，我们就按这个方案继续。'),
            ('请问现在几点了','请问，现在几点了？'),
            ('保持16:9然后把时长改为5.5秒','保持16:9，然后把时长改为5.5秒。'),
            ('我我我说的是 Chat GPT 不是ChatGPT','我我我说的是 Chat GPT 不是ChatGPT。'),
            ('早上10:30开会，比例是3:4。','早上10:30开会，比例是3:4。'),
            ('这是 v2.4.1 的第001次测试','这是 v2.4.1 的第001次测试。'),
            ('访问 https://muse.ai/a?b=1','访问 https://muse.ai/a?b=1'),
            ('邮箱 abc@sample.org','邮箱 abc@sample.org'),
            ('预算是 12.50 元\n什么时候出发呢','预算是 12.50 元。\n什么时候出发呢？'),
            ('已经有标点了！  不用改。','已经有标点了！  不用改。'),
            ('我想说  你好  ','我想说  你好。  '),
            ('Hello, world!','Hello, world!'),
            ('',''),
        ]
        results=p.evaluate('items=>{'+rule+';return items.map(([s])=>punctuateVoice(s))}',examples)
        for (source,expected),actual in zip(examples,results):
            assert actual==expected,(source,actual,expected)
        assert p.evaluate('()=>{'+rule+"""
          return punctuateVoice('第一段结束了我们继续拍摄', [{at:6,pause:1600}])
        }""")=='第一段结束了。我们继续拍摄。'
        # Spaces are an ASR artifact, including non-breaking and ideographic
        # spaces. Offsets must still address the same UTF-16 boundaries.
        spacing=[
            ('请 完 成 动 作 表 情 、 口 型 的 迁 移 。','请完成动作表情、口型的迁移。'),
            ('这\u3000段\u00a0视\u200b频\t保  留 ！\n请 继 续 。','这段视频保留！\n请继续。'),
            ('请 说 “ 你 好 ” ， 再 说 《 再 见 》 。','请说“你好”，再说《再见》。'),
            ('大 家 好 , 今 天 拍 摄 !','大家好,今天拍摄!'),
            ('用 Chat GPT 设 置 9:16 和 15.5 秒 。','用 Chat GPT 设置 9:16 和 15.5 秒。'),
            ('联 系 a@example.org 和 https://muse.ai/a?b=1','联系 a@example.org 和 https://muse.ai/a?b=1'),
            ('10:30 开 会 ， 编 号 12 34','10:30 开会，编号 12 34'),
            ('Hello, world! 保 留 English words','Hello, world! 保留 English words'),
            ('🌊𠀀 好 好 好……','🌊𠀀好好好……'),
            ('',''),
        ]
        actual=p.evaluate('items=>{'+correction+r"""
          return items.map(([s])=>{
            const offsets=new Uint32Array(s.length+1);
            const t=compactVoice(s,offsets);
            if(compactVoice(t)!==t||offsets.at(-1)!==t.length)throw Error('unstable');
            for(let i=0;i<s.length;i++){
              const ch=t.slice(offsets[i],offsets[i+1]);
              if(ch!==s[i]&&(ch||!/[ \t\u00a0\u200b\u3000]/.test(s[i])))throw Error('bad offset')
            }
            return t
          })
        }""",spacing)
        for result,(src,want) in zip(actual,spacing):
            assert result==want,(src,result,want)
        assert p.evaluate('()=>{'+rule+"""
          return punctuateVoice('请保留视频中的人物形象和原来的背景。', [{at:13,pause:1650}])
        }""")=='请保留视频中的人物形象和原来的背景。'
        p.wait_for_selector('.mc-bar .mic:enabled')
        send.click()
        session(1)
        assert p.evaluate('sessions[0].continuous && sessions[0].interimResults')
        p.evaluate("sessions[0].say('清晨');sessions[0].say('清晨的湖面，','晨光')")
        assert field.input_value()=='清晨的湖面，晨光'
        p.evaluate('sessions[0].onend()')
        session(2)
        p.evaluate("sessions[0].say('延迟旧结果');sessions[1].say('落在纸船上。')")
        assert field.input_value()=='清晨的湖面，晨光落在纸船上。'
        p.evaluate("sessions[1].fail('no-speech')")
        session(3)
        p.evaluate("sessions[2].fail('network')")
        session(4)
        p.evaluate("sessions[3].say('镜头向前');sessions[3].final='镜头向前推进。'")
        capture_box('listening')
        p.get_by_role('button',name='暂停',exact=True).click()
        phase('paused')
        assert field.input_value().endswith('镜头向前推进。') and field.is_editable()
        assert not p.evaluate('streams[0].getAudioTracks()[0].enabled')
        field.fill(field.input_value()+'保持构图。')
        frozen=panel.locator('time').inner_text()
        p.wait_for_timeout(1150)
        assert panel.locator('time').inner_text()==frozen
        p.set_viewport_size(dict(width=390,height=844))
        capture_box('paused')
        p.get_by_role('button',name='继续',exact=True).click()
        session(5)
        assert p.evaluate('streams[0].getAudioTracks()[0].enabled')
        p.evaluate("sessions[4].say('风吹过');sessions[4].final='风吹过水面。'")
        if seconds>10:
            for i in range(6):
                p.wait_for_timeout(seconds*1000/6)
                p.evaluate("sessions.at(-1).fail('no-speech')")
                session(i+6)
                p.evaluate(f"sessions.at(-1).say('第{i+1}段。')")
            p.evaluate("sessions.at(-1).final='第6段。结束。'")
        else:p.wait_for_timeout(seconds*1000)
        capture_box('mobile')
        send.click()
        controls.wait_for()
        assert '保持构图。风吹过' in field.input_value()
        assert field.input_value().endswith('结束。' if seconds>10 else '风吹过水面。')
        assert p.evaluate('streams.length===1&&streams[0].active===false')
        assert p.evaluate("sessionStorage.getItem('mv.chat.draft')")==field.input_value()
        assert not posts
        capture_box('recorded')
        with p.expect_download() as dl:controls.locator('a').click()
        assert dl.value.path().stat().st_size>1000
        if capture:dl.value.save_as(capture/dl.value.suggested_filename)
        duration,tail=p.eval_on_selector('.mc-recording audio',"""async a=>{
            const ctx=new OfflineAudioContext(1,1,16000);
            const data=await ctx.decodeAudioData(await (await fetch(a.src)).arrayBuffer());
            const tail=data.getChannelData(0).slice(-24000);
            return [data.duration,tail.some(n=>Math.abs(n)>.001)]
        }""")
        print('Decoded',duration,'s; sound in final 1.5s',tail,'recognition sessions',p.evaluate('sessions.length'),flush=True)
        assert duration>=seconds-.35 and tail
        p.eval_on_selector('.mc-recording audio','a=>a.play()')
        p.wait_for_function("document.querySelector('.mc-recording audio').currentTime>0.05")
        controls.get_by_text('加为附件').click()
        p.wait_for_selector('.mc-strip:not([hidden])')
        assert '.wav' in p.locator('.mc-strip>div').first.get_attribute('title') or '.m4a' in p.locator('.mc-strip>div').first.get_attribute('title')
        previous=field.input_value()
        mic.click()
        phase('listening')
        p.wait_for_timeout(450)
        p.evaluate("sessions.at(-1).say('追加一句');sessions.at(-1).fail('no-speech')")
        send.click()
        controls.wait_for()
        count=p.evaluate('sessions.length')
        p.wait_for_timeout(400)
        session(count)
        assert field.input_value()==previous+'追加一句。'
        controls.get_by_role('button',name='移除本次录音').click()
        p.evaluate('window.denied=true')
        mic.click()
        p.wait_for_selector('.mc-alert:text("请允许")')
        assert field.input_value()==previous+'追加一句。' and field.is_editable()
        p.evaluate("window.denied=false;window.delayed=true")
        mic.click()
        p.wait_for_function('!!window.releaseMic')
        send.click()
        p.evaluate('window.releaseMic()')
        p.wait_for_function('streams.every(s=>!s.active)')
        session(count)
        p.evaluate('window.delayed=false')
        mic.click()
        session(count+1)
        p.evaluate("sessions.at(-1).fail('service-not-allowed')")
        assert '仅录音' in panel.inner_text()
        total=p.evaluate('streams.length')
        panel.get_by_text('重试听写').click()
        session(count+2)
        assert p.evaluate('streams.length')==total
        p.evaluate("sessions.at(-1).say('恢复听写')")
        assert field.input_value().endswith('恢复听写')
        count+=1
        p.wait_for_timeout(500)
        p.set_viewport_size(dict(width=1220,height=820))
        p.click('[data-t=studio]')
        p.wait_for_function('streams.every(s=>!s.active)')
        p.click('[data-t=chat]')
        controls.wait_for()
        assert not panel.is_visible() and not posts and not errors,(errors,posts)
        # Only the dictated range changes. Raw transcript and typed prefix survive undo.
        field.fill('已有文字 3.14 ')
        mic.click()
        session(count+2)
        count+=1
        raw='大家好我是林小明同志今天我非常感激大家来听我讲课谢谢'
        p.evaluate("text=>sessions.at(-1).say(text)",arg=raw)
        assert field.input_value()=='已有文字 3.14 '+raw
        p.wait_for_timeout(460)
        send.click()
        controls.wait_for()
        assert field.input_value()=='已有文字 3.14 大家好，我是林小明同志。今天我非常感激大家来听我讲课。谢谢！'
        capture_box('punctuation')
        controls.get_by_role('button',name='还原原文').click()
        assert field.input_value()=='已有文字 3.14 '+raw
        assert field.input_value()==p.evaluate("sessionStorage['mv.chat.draft']")
        # Candidate offsets survive a recognition restart. Manual pause edits
        # become the new boundary for undo, never a target for correction.
        field.fill('已有镜头推禁。')
        mic.click()
        session(count+2)
        count+=1
        p.evaluate("sessions.at(-1).say('镜 头 缓 慢 推 禁')")
        assert field.input_value()=='已有镜头推禁。镜头缓慢推禁'
        panel.get_by_text('暂停',exact=True).click()
        phase('paused')
        assert field.input_value()=='已有镜头推禁。镜头缓慢推进。'
        prefix='保 留 手 改 的 运 静。'
        field.fill(prefix)
        panel.get_by_text('继续',exact=True).click()
        session(count+2)
        count+=1
        p.evaluate("sessions.at(-1).say('采用电影级的运静。');sessions.at(-1).onend()")
        session(count+2)
        count+=1
        assert p.evaluate('sessions.at(-1).maxAlternatives')==3
        p.evaluate('''()=>{
          const a=[{transcript:'保持人物形象的一致姓。'}],b=[
            {transcript:'视频时常为5秒',confidence:.9},
            {transcript:'视频时长为5秒',confidence:.86}
          ];
          a.isFinal=b.isFinal=true;
          sessions.at(-1).onresult({results:[a,b]})
        }''')
        p.wait_for_timeout(450)
        send.click()
        controls.wait_for()
        assert field.input_value()==prefix+'采用电影级的运镜。保持人物形象的一致性。视频时长为5秒。',field.input_value()
        undo_hint=controls.locator('.mc-unpunctuate').get_attribute('title')
        assert '运静 → 运镜' in undo_hint and '推禁' not in undo_hint
        capture_box('corrected')
        controls.get_by_role('button',name='还原原文').click()
        assert field.input_value()==prefix+'采用电影级的运静。保持人物形象的一致姓。视频时常为5秒'
        assert field.input_value()==p.evaluate("sessionStorage['mv.chat.draft']")
        assert not errors and not posts,(errors,posts)
        # Live interim replacement and a restart mid-word. Preserve the
        # literal typed prefix and restore the exact pre-cleanup transcript.
        prefix='手 工 输 入  Chat GPT  '
        field.fill(prefix)
        mic.click()
        session(count+2)
        count+=1
        first='请 保 留 视 频 中 的 人 物 形 象 和 原 '
        p.evaluate("s=>{const r=sessions.at(-1);r.say('请 保 证');r.say(s);r.onend()}",first)
        session(count+2)
        count+=1
        second=' 来 的 背 景 。'
        last=' 视 频 时 常 为5秒'
        p.evaluate("""([a,b])=>{
          const pieces=[...a].map(transcript=>[{transcript}]);
          pieces.push([{transcript:b,confidence:.92},{transcript:'视频时长为5秒',confidence:.89}]);
          pieces.forEach(r=>r.isFinal=true);
          sessions.at(-1).onresult({results:pieces})
        }""",[second,last])
        assert field.input_value()==prefix+'请保留视频中的人物形象和原来的背景。视频时常为5秒'
        send.click()
        controls.wait_for()
        assert field.input_value()==prefix+'请保留视频中的人物形象和原来的背景。视频时长为5秒。',field.input_value()
        assert field.input_value()==p.evaluate("sessionStorage['mv.chat.draft']")
        controls.get_by_role('button',name='还原原文').click()
        assert field.input_value()==prefix+first+second+last
        # A browser error can arrive without the corresponding end event.
        mic.click()
        session(count+2)
        p.evaluate("sessions.at(-1).onerror({error:'no-speech'})")
        session(count+3)
        p.evaluate("sessions.at(-1).say('检查设备。');streams.at(-1).getAudioTracks()[0].dispatchEvent(new Event('ended'))")
        controls.wait_for()
        assert field.input_value().endswith('检查设备。')
        assert p.evaluate('streams.every(s=>!s.active)')
        assert '断开' in p.inner_text('.mc-alert')
        # A late recognizer must never overwrite edits made after stop.
        field.fill('这是我后来的修改')
        p.evaluate("sessions.at(-1).say('过时的内容')")
        assert field.input_value()=='这是我后来的修改'
        # Ending an utterance while Muse is busy must not terminate the response.
        p.locator('.mc-strip [aria-label^="移除"]').first.click()
        p.evaluate('''()=>{
          const original=window.fetch;
          window.fetch=(url,opts)=>{
            if(!String(url).endsWith('/studio-chat/turn'))return original(url,opts);
            window.activeRequest=opts.signal;
            return Promise.resolve(new Response(new ReadableStream({start(c){
              opts.signal.addEventListener('abort',()=>c.error(opts.signal.reason))
            }}),{headers:{'content-type':'text/event-stream'}}))
          }
        }''')
        field.press('Enter')
        p.wait_for_function('!!window.activeRequest')
        mic.click()
        phase('listening')
        p.evaluate("sessions.at(-1).say('补充背景光')")
        p.wait_for_timeout(450)
        send.click()
        controls.wait_for()
        assert field.input_value()=='补充背景光。'
        assert send.get_attribute('aria-label')=='补充到当前对话'
        assert p.evaluate('!activeRequest.aborted')
        field.fill('')
        send.click()
        p.wait_for_function('window.activeRequest.aborted')
        p.wait_for_selector('.mc-bar .mic:enabled')
        field.fill('保留现有草稿')
        # Recording remains available when no speech service is installed.
        p.evaluate('sessionStorage.audioOnly=1')
        p.reload()
        p.wait_for_selector('.mc-bar [data-act=dictate]:visible')
        mic.click()
        phase('listening')
        assert '仅录音' in panel.inner_text()
        p.wait_for_timeout(600)
        send.click()
        controls.wait_for()
        assert p.evaluate('streams.every(s=>!s.active)')
        assert not posts and not errors,(errors,posts)
        # A speech-only browser still provides undo without an audio blob.
        p.evaluate('delete sessionStorage.audioOnly;sessionStorage.textOnly=1')
        p.reload()
        mic.wait_for()
        field.fill('原有草稿。')
        mic.click()
        session(1)
        p.evaluate("sessions[0].say('镜头缓慢推禁')")
        send.click()
        controls.wait_for()
        assert field.input_value()=='原有草稿。镜头缓慢推进。'
        assert not controls.locator('audio').count()
        controls.get_by_role('button',name='还原原文').click()
        assert field.input_value()=='原有草稿。镜头缓慢推禁'
        assert not controls.is_visible() and not errors and not posts,(errors,posts)
        b.close()
        print('OK dictation',browser,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--seconds',type=int,default=3)
    parser.add_argument('--capture',type=Path)
    parser.add_argument('--browser',default='chrome')
    run(**vars(parser.parse_args()))
