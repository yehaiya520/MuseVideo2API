"""Exercise installed queue code with isolated config, fake accounts and no Muse calls."""
from pathlib import Path
from unittest.mock import Mock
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
    api.ACCOUNT_POOL=Mock()
    api._bind_account_proxy=api._clear_account_proxy=api._sync_cookies=api._renew_and_persist=Mock(return_value=None)
    api.engine=Mock()
    api.store=Mock()
    api.store.accounts=[dict(id=i,cookies={'demo':1}) for i in ['fake_A','fake_B']]
    api.store.mark_video_cooldown.return_value=2000000000
    api.store.format_cooldown_wake.return_value='later'
    api.store.is_region_video_reason.return_value=False
    api.ACCOUNT_POOL.acquire.side_effect=api.store.accounts
    def simulate_attempt(*args,**kwargs):
        if kwargs['account_id']=='fake_A':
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
    assert a.kwargs['account_id']=='fake_A' and b.kwargs['account_id']==account=='fake_B'
    assert a.args[1]==b.args[1] and request.prompt in a.args[1]
    assert '仅交付新增段' in a.args[1] and '最后一帧' in a.args[1] and '取自原片开头' in a.args[1]
    assert result['mime']=='video/mp4' and result['w']==320 and result['h']==180
    assert a.kwargs['reference_images']==b.kwargs['reference_images']
    assert len(a.kwargs['reference_images'])==3 and b.kwargs['reference_images'][0]==data
    assert all(call.args[0]=='demo-task' for call in api.store.update_task.call_args_list)
    assert any(call.kwargs.get('quota_switches')==1 for call in api.store.update_task.call_args_list)
    assert [item['account'] for item in t.route]==['fake_A','fake_B']
    assert list(t.carried)==['first','second']
    assert api.TaskTiming(api.store,'unrelated').with_supplements('其他任务')=='其他任务'
    assert api.store.mark_video_cooldown.call_args.kwargs['mode']=='weekly'
    assert abs(continuation.probe(media/result['filename']).duration-9)<.14
    assert 'fake_A' in api.ACCOUNT_POOL.acquire.call_args.kwargs['extra_exclude']
    print('Same task, prompt, video, 2 anchors across A -> B. Weekly cooldown and joined output OK.')
    api.ACCOUNT_POOL.acquire.side_effect=api.store.accounts
    api.engine.generate.reset_mock()
    api.engine.generate.side_effect=engine.MuseModelRefusalError('未确认结果，停止重发')
    try:execute()
    except engine.MuseModelRefusalError:pass
    else:raise AssertionError
    assert api.engine.generate.call_count==1
    print('No duplicate submission after ambiguous delivery OK')
