"""Exercise installed queue code with isolated config, fake accounts and no Muse calls."""
from pathlib import Path
from unittest.mock import Mock, patch
import json
import sys, os, tempfile, base64
from continuation_test import synth
import continuation, delivery

root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'.local/muse2api-main'
with tempfile.TemporaryDirectory() as temp:
    os.environ.update(MUSE2API_HOME=temp,MUSE2API_HOME_DIR=temp,MUSE2API_PROFILE_ROOT=temp)

    sys.path.append(str(root))
    import app as api, engine
    assert Path(api.CFG.data_dir).resolve().is_relative_to(Path(temp).resolve())
    delivery.install(api)
    continuation.install(api)
    # A previous video after a document or still must not advance the current turn.
    history=[dict(tid='presentation-file'),dict(tid='presentation-image'),
             dict(tid='presentation-video',hasVideo=True)]
    assert delivery.media_count(history,'image')==1
    attempt=delivery.Attempt('test',None)
    page=Mock()
    page.attachments.return_value=history
    watch=delivery.Watch(page,attempt,0,1,lambda:0,None)
    watch.observe(dict(cnt=0,txt='其他轮次'),{})
    assert not watch.visible_reply and not watch.can_supplement()
    watch.clock=lambda:9
    assert watch.can_supplement()
    watch.observe(dict(cnt=0),dict(current=True,delivery='正在发送'))
    assert not watch.can_supplement()
    watch.observe(dict(cnt=0),{})
    assert watch.attachments() is history and not attempt.accepted and attempt.phase==20
    history.append(dict(tid='presentation-file',src='thumbnail.mp4'))
    watch.attachments()
    assert not attempt.accepted
    history.append(dict(videoWrapper=True))
    watch.attachments()
    assert attempt.accepted and attempt.phase==50
    watch.observe(dict(cnt=1,txt='本次任务回复'),{})
    assert watch.visible_reply=='本次任务回复' and watch.can_supplement()
    for ratio in (None,'16:9','9:16'):
        auto=api.build_video_prompt(api.VideoRequest(prompt='第 5 秒转场',aspect_ratio=ratio),[])
        assert '时长严格为 6 秒' not in auto and '第 5 秒转场' in auto and '自行决定' in auto
    fixed=api.build_video_prompt(api.VideoRequest(prompt='风景',duration=10),[])
    assert '时长严格为 10 秒' in fixed
    cls=engine.MuseEngine
    # Exercise the installed image/video poll, including its original 25/30 s
    # resend checks, without submitting any real generation request.
    for kind in ('image','video'):
        worker=cls(api.CFG)
        now=[0.]
        def evaluate(expr,**kwargs):
            if 'baseCnt' not in expr:
                return dict(warming=False,notices=[])
            assert delivery.ANCHOR not in expr
            marker=dict(state='sending',text='仍在发送中') if now[0]<40 else dict(state='unconfirmed',text='未确认送达')
            return json.dumps(dict(cnt=0,txt='',stop=False,path='/thread/new',tail=dict(current=True,receipt=marker)))
        worker.page=Mock()
        worker.page.js.side_effect=evaluate
        worker.attachments=Mock(return_value=[])
        worker._agent_count=Mock(return_value=0)
        worker._scroll_bottom=Mock()
        worker._composer_unsent=Mock(return_value='draft')
        worker._send=Mock(return_value='clicked')
        worker._click_send=Mock()
        def tick(delay):now[0]+=delay
        with patch('time.sleep',tick),patch('time.time',lambda:now[0]),patch('time.monotonic',lambda:now[0]):
            try:worker._generate_attached('一次发送',kind,100,None,None,set())
            except engine.MuseModelRefusalError as exc:
                assert str(exc)=='未确认送达' and 42<=now[0]<45,(exc,now[0])
            else:raise AssertionError('expected terminal delivery marker')
        worker._send.assert_called_once_with('一次发送')
        worker._click_send.assert_not_called()
    print('Image and video retained the original receipt without automatic resend')
    for text in ['你已达到每周视频生成数量上限。立即升级即可创建更多视频。','近 7 天的视频生成额度已经用完。']:
        assert cls._media_quota_exhausted(text),text
    for text in ['你尚未达到每周视频生成数量上限','你已达到每周视频生成数量上限吗？','额度已经恢复','正在生成视频']:
        assert not cls._media_quota_exhausted(text),text
    media=Path(api.CFG.media_dir)
    media.mkdir(exist_ok=True,parents=True)
    original=synth(Path(temp)/'original.mp4',seconds=5)
    output=synth(media/'part.mp4','blue',seconds=4)
    data='data:video/mp4;base64,'+base64.b64encode(original.read_bytes()).decode()
    request=api.VideoRequest(video_mode='extend',duration=4,images=[data],prompt='保持青色外套，接着挥手')
    prompt=api.build_video_prompt(request,['video'])
    assert isinstance(prompt,continuation.Extension)
    from fastapi import HTTPException
    for invalid in (['video','video'],['image']):
        try:api.build_video_prompt(request,invalid)
        except HTTPException as error:assert error.status_code==400
        else:raise AssertionError('Expected unique source validation')
    assert '@Image1' not in prompt.by_anchor_count[0]
    assert '@Image1 是第 2 个附件' in prompt.by_anchor_count[1]
    assert '@Image2' not in prompt.by_anchor_count[1]
    api.ACCOUNT_POOL=Mock()
    api._bind_account_proxy=api._clear_account_proxy=api._sync_cookies=api._renew_and_persist=Mock(return_value=None)
    api.engine=Mock()
    api.store=Mock()
    api.store.accounts=[dict(id=i,cookies={'demo':1}) for i in ['11110abc09fe','22220abc09fe']]
    api.store.mark_video_cooldown.return_value=2000000000
    api.store.format_cooldown_wake.return_value='later'
    api.store.is_region_video_reason.return_value=False
    api.ACCOUNT_POOL.acquire.side_effect=api.store.accounts
    def simulate_attempt(*args,**kwargs):
        if kwargs['account_id']=='11110abc09fe':
            t.confirmed.update(first='背景改为清晨',second='保留原片色调')
            raise engine.MuseQuotaExhaustedError('视频周额度已耗尽')
        assert not t.confirmed
        full=t.with_supplements(args[1])
        assert full.startswith(args[1]) and full.endswith('背景改为清晨\n保留原片色调')
        assert full.count('背景改为清晨')==1
        return dict(filename=output.name,size=output.stat().st_size,kind='video')
    api.engine.generate.side_effect=simulate_attempt
    t=api.TaskTiming(api.store,'demo-task')
    def execute():
        return api._run_generation(prompt,'video',300,reference_images=[data],on_account=t.account,
                  on_acquired=t.acquired,on_queue=t.queued,on_error=t.error)
    result,account=execute()
    a,b=api.engine.generate.call_args_list
    assert a.kwargs['account_id']=='11110abc09fe' and b.kwargs['account_id']==account=='22220abc09fe'
    assert a.args[1]==b.args[1] and request.prompt in a.args[1]
    assert 895 <= a.kwargs['timeout'] <= 900
    assert '@Image2 是第 3 个附件' in a.args[1]
    assert '仅交付新增段' in a.args[1] and '最后一帧' in a.args[1] and '取自原片开头' in a.args[1]
    assert result['mime']=='video/mp4' and result['w']==320 and result['h']==180
    assert a.kwargs['reference_images']==b.kwargs['reference_images']
    assert len(a.kwargs['reference_images'])==3 and b.kwargs['reference_images'][0]==data
    assert all(call.args[0]=='demo-task' for call in api.store.update_task.call_args_list)
    assert any(call.kwargs.get('quota_switches')==1 for call in api.store.update_task.call_args_list)
    assert [item['account'] for item in t.route]==['11110abc09fe','22220abc09fe']
    assert list(t.carried)==['first','second']
    assert api.TaskTiming(api.store,'unrelated').with_supplements('其他任务')=='其他任务'
    assert api.store.mark_video_cooldown.call_args.kwargs['mode']=='weekly'
    assert abs(continuation.probe(media/result['filename']).duration-9)<.14
    assert '11110abc09fe' in api.ACCOUNT_POOL.acquire.call_args.kwargs['extra_exclude']
    print('Same task, prompt, video, 2 anchors across A -> B. Weekly cooldown and joined output OK.')
    api.ACCOUNT_POOL.acquire.side_effect=api.store.accounts
    api.engine.generate.reset_mock()
    api.engine.generate.side_effect=engine.MuseModelRefusalError('未确认结果，停止重发')
    photo = a.kwargs['reference_images'][1]
    request = api.VideoRequest(video_mode='extend',timeout=300,images=[photo,data],prompt='保留服装')
    prompt = api.build_video_prompt(request,['image','video'])
    try:api._run_generation(prompt,'video',300,reference_images=[photo,data],on_account=t.account,
                  on_acquired=t.acquired,on_queue=t.queued,on_error=t.error)
    except engine.MuseModelRefusalError:pass
    else:raise AssertionError
    assert api.engine.generate.call_count==1
    mixed=api.engine.generate.call_args
    assert mixed.kwargs['reference_images'][:2]==[data,photo]
    assert 295 <= mixed.kwargs['timeout'] <= 300
    assert '@Video1 是第 1 个附件' in mixed.args[1] and '@Image3 是第 4 个附件' in mixed.args[1]
    assert '@Image2（[图2]）是原片最后一帧' in mixed.args[1]
    print('No duplicate submission after ambiguous delivery OK')
