"""Keep the source timeline intact when Muse supplies only the new shot."""
import base64
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from dataclasses import dataclass
from functools import wraps
from pathlib import Path


class Extension(str):
    """Carries the extension flag through the existing per-request video worker."""


def binary():
    exe = shutil.which('ffmpeg')
    if not exe:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception as exc:
            raise RuntimeError('续拍需要 FFmpeg，请先修复工作台安装。') from exc
    return exe


def run(*args, timeout=60):
    p = subprocess.run([binary(), '-hide_banner', '-nostdin', '-nostats', '-y', *args],
                       capture_output=True, timeout=timeout,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if p.returncode:
        raise ValueError('FFmpeg 无法读取或合成视频。' + p.stderr.decode('utf8', 'replace')[-180:])
    return p


def source(path):
    return ['-protocol_whitelist', 'file,pipe', '-format_whitelist', 'mov,matroska,webm,avi', '-i', str(path)]


@dataclass(frozen=True)
class Clip:
    duration: float
    width: int
    height: int
    audio: bool
    rate: float
    h264: bool
    clock: str


def probe(path):
    result = run(*source(path), '-map', '0:V:0', '-frames:v', '1', '-an', '-f', 'null', '-', timeout=20)
    info = result.stderr.decode('utf8', 'replace')
    before, _, after = info.partition('Stream mapping:')
    duration = re.search(r'Duration: (\d+):(\d+):([\d.]+)', before)
    stream = next((line for line in before.splitlines() if 'Video:' in line and 'attached pic' not in line), '')
    dim = re.search(r'Video: .*? (\d{2,5})x(\d{2,5})\b', after)
    if not duration or not dim:
        raise ValueError('视频时长或画面尺寸无效。')
    h, m, s = map(float, duration.groups())
    width, height = map(int, dim.groups())
    rate = re.search(r'([\d.]+) fps', stream)
    clock = re.search(r'([\d.k]+) tbn', stream)
    native = 'Video: h264' in stream and 'rotation of' not in before and 'yuv420p' in stream
    return Clip(h*3600+m*60+s, width, height, 'Audio:' in before,
                float(rate[1]) if rate else 30, native, clock[1] if clock else '')


def still(path, last):
    # A representative frame from the original opening stays stable on repeated extensions.
    seek = ['-sseof', '-1.2'] if last else []
    filt = "scale='min(1280,iw)':'min(1280,ih)':force_original_aspect_ratio=decrease"
    filt += ',reverse' if last else ',thumbnail=24'
    frame = run(*seek, *source(path), '-map','0:V:0','-vf',filt,'-frames:v','1',
                '-q:v','2','-f','image2pipe','-c:v','mjpeg','-', timeout=25).stdout
    if not frame:
        raise ValueError('无法提取续拍参考帧，请检查原视频。')
    return frame


def samples(path, seconds):
    return run(*source(path), '-t', str(seconds), '-map', '0:V:0', '-vf', 'fps=3,scale=32:24:flags=area,format=rgb24',
               '-an', '-f', 'rawvideo', '-', timeout=65).stdout


def contains_original(first, second, seconds):
    a, b = samples(first, seconds), samples(second, seconds)
    stride = 32 * 24 * 3
    count = min(len(a), len(b)) // stride
    if count < max(1, int(seconds*3)-2):
        return False
    errors = [sum(abs(x-y) for x,y in zip(a[i:i+stride], b[i:i+stride])) / stride
              for i in range(0, count*stride, stride)]
    if sum(errors)/len(errors) >= 5 or max(errors) >= 22:
        return False
    # A small moving subject against a static background can have low mean error.
    changed = sum(abs(x-y) > 24 for x,y in zip(a,b))
    return changed < count*stride*.01


def identical_video(first, second):
    # Equal duration is common. Never reject a new shot on visual similarity
    # alone. Check every decoded frame if the cheap samples were identical.
    def digest(path):
        return run(*source(path), '-map','0:V:0','-an','-fps_mode','passthrough',
                   '-f','hash','-hash','sha256','-',timeout=90).stdout
    return digest(first) == digest(second)


def verify(path, expected, sound):
    c = probe(path)
    if abs(c.duration - expected) > 0.14 or (sound and not c.audio):
        raise ValueError('合成后时长或音轨不符，已保留原片和新增片段。')
    run('-xerror', *source(path), '-map', '0:V:0', '-map','0:a:0?', '-f', 'null', '-', timeout=180)
    return c


def join(first, new, dest, a, b, copy):
    args, filters = [], []
    if copy:
        # Restrict concat to fixed local names, never interpolate client paths into a manifest.
        for original, name in [(first, 'a.mp4'), (new, 'b.mp4')]:
            tmp = dest.parent / name
            try:
                os.link(original, tmp)
            except OSError:
                shutil.copyfile(original, tmp)
        listing = dest.parent / 'pair.ffconcat'
        listing.write_text(f'ffconcat version 1.0\nfile a.mp4\nduration {a.duration}\nfile b.mp4\n',encoding='ascii')
        args += ['-f','concat','-safe','1','-i',str(listing)]
    args += source(first) + source(new)
    if not copy:
        w,h = a.width + a.width%2, a.height + a.height%2
        rate = min(max(a.rate, 1), 60)
        for i, part in enumerate((a,b)):
            filters.append(f'[{i}:V:0]setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=decrease,'
                           f'pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p,fps={rate},'
                           f'tpad=stop_mode=clone:stop_duration={part.duration},trim=duration={part.duration}[v{i}]')
        filters.append('[v0][v1]concat=n=2:v=1:a=0[v]')
    sound = a.audio or b.audio
    if sound:
        for i, part in enumerate((a,b)):
            audio = (f'[{i+int(copy)}:a:0]aresample=48000,aformat=channel_layouts=stereo,apad'
                     if part.audio else 'anullsrc=r=48000:cl=stereo')
            filters.append(f'{audio},atrim=duration={part.duration},asetpts=N/SR/TB[a{i}]')
        filters.append('[a0][a1]concat=n=2:v=0:a=1[a]')
    if filters:
        args += ['-filter_complex',';'.join(filters)]
    args += (['-map','0:V:0','-c:v','copy'] if copy else
             ['-map','[v]','-c:v','libx264','-crf','15','-preset','veryfast','-threads','4'])
    if sound:
        args += ['-map','[a]','-c:a','aac','-b:a','192k']
    run(*args, '-map_metadata','-1','-movflags','+faststart',str(dest),timeout=240)
    return verify(dest, a.duration+b.duration, sound)


def assemble(first, new, seconds, output):
    a,b = probe(first),probe(new)
    tolerance = max(.3, 2/max(a.rate,1))
    auto = seconds is None
    matched = None
    if auto:
        if b.duration <= 0 or b.duration > a.duration + 30 + tolerance:
            raise ValueError('自动续拍时长异常，请检查媒体库中的返回文件。')
        matched = b.duration >= a.duration + .5 and contains_original(first,new,a.duration)
        if matched:
            seconds = b.duration - a.duration
        elif b.duration > 30 + tolerance:
            raise ValueError('无法确认自动续拍的原片接点，请查看媒体库。')
        else:
            seconds = b.duration
    if abs(b.duration - (a.duration+seconds)) <= tolerance:
        if matched is None:
            matched = contains_original(first, new, a.duration)
        if not matched or (a.audio and not b.audio):
            raise ValueError('Muse 返回了长片，但开头与原片不符，无法确认接点。请查看媒体库中的返回文件。')
        verify(new, b.duration, a.audio)
        return new, 'muse', a.duration, b.duration
    if abs(b.duration - seconds) > tolerance:
        raise ValueError(f'Muse 返回 {b.duration:g} 秒，与新增 {seconds:g} 秒或完整时长不符，已保留返回文件。')
    if abs(a.duration-b.duration)<.12 and (a.width,a.height)==(b.width,b.height):
        if samples(first,a.duration)==samples(new,b.duration) and identical_video(first,new):
            raise ValueError('Muse 只返回了原片，没有新增内容。')
    copy = a.h264 and b.h264 and (a.width,a.height,a.clock,a.rate)==(b.width,b.height,b.clock,b.rate)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.mv-join-') as folder:
        temp = Path(folder)/'full.mp4'
        if copy:
            try:
                combined = join(first,new,temp,a,b,True)
            except ValueError:
                copy = False
        if not copy:
            combined = join(first,new,temp,a,b,False)
        os.replace(temp, output)
    return output, 'copy' if copy else 'normalize', a.duration, combined.duration


def attach_recovery(api):
    """Join a late clip locally, without creating or retrying a Muse generation."""
    from fastapi import Depends, HTTPException, UploadFile

    lock = threading.Lock()
    limit = 40 * 1024 * 1024

    @api.app.post('/studio-join', include_in_schema=False)
    def recover(original: UploadFile, segment: UploadFile, seconds: int | None = None, _=Depends(api.auth)):
        if seconds is not None and not 4 <= seconds <= 30:
            raise HTTPException(422, '新增段时长需为 4 到 30 秒。')
        if any(not f.size or f.size > limit for f in (original, segment)):
            raise HTTPException(413, '原片和续段都必须非空且各不超过 40 MiB。')
        if not lock.acquire(False):
            raise HTTPException(409, '已有一条视频正在本机补拼，请稍后再试。')
        try:
            folder = Path(api.CFG.media_dir)
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='mv-recover-') as tmp:
                first, new = Path(tmp)/'original.mp4', Path(tmp)/'segment.mp4'
                for upload, dest in ((original,first),(segment,new)):
                    with dest.open('wb') as stream:
                        shutil.copyfileobj(upload.file, stream, 1024 * 1024)
                if not 0 < probe(first).duration <= 120.1:
                    raise HTTPException(422,'原片时长需在 120 秒以内。')
                output = folder/('joined_' + uuid.uuid4().hex + '.mp4')
                path, method, base, total = assemble(first,new,seconds,output)
                if path != output:
                    raise HTTPException(422,'所选视频已包含原片，请直接使用该文件。')
                return dict(result=dict(url=api.media_url(path.name),filename=path.name,bytes=path.stat().st_size),
                            extension=dict(source=base,added=round(total-base,3),total=total,method=method))
        except ValueError as exc:
            message = str(exc).split('。')[0]
            raise HTTPException(422, message + '。请检查所选续段。') from exc
        except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            raise HTTPException(500, '本机合片未完成，请检查 FFmpeg 和磁盘空间。') from exc
        finally:
            lock.release()


def install(api):
    attach_recovery(api)
    original_build, generate = api.build_video_prompt, api._run_generation

    def describe(req, kinds):
        prompt = original_build(req, kinds)
        if req.duration is None and req.seconds is None:
            # Drop only the service-generated default. Keep user timing cues intact.
            default = f'时长严格为 {api.video_seconds(None)} 秒'
            prompt = prompt.replace(default, '时长按当前用户要求，未指定时由 Muse 根据内容自行决定', 1)
        return prompt

    @wraps(original_build)
    def build(req, kinds=None):
        if (req.video_mode or '').strip().lower() not in ('extend','continue','续拍','延长'):
            return describe(req, kinds)
        if not kinds or 'video' not in kinds:
            from fastapi import HTTPException
            raise HTTPException(400, '请先添加续拍原视频。')
        if kinds.count('video') != 1:
            from fastapi import HTTPException
            raise HTTPException(400, '请只保留一段续拍原片，避免接错视频。')
        # Frame extraction happens later, subject to count and byte limits. Keep only
        # text here, never the potentially large request or its data URLs in task history.
        ordered = sorted(kinds, key=lambda k: k != 'video')
        prompts = tuple(describe(req, ordered + ['image'] * n) for n in range(3))
        ext = Extension(prompts[0])
        ext.by_anchor_count = prompts
        ext.auto_timeout = req.timeout is None
        requested = req.duration if req.duration is not None else req.seconds
        ext.seconds = api.video_seconds(requested) if requested is not None else None
        return ext

    @wraps(generate)
    def worker(prompt, kind, timeout, *args, **kwargs):
        if kind != 'video' or not isinstance(prompt, Extension):
            return generate(prompt,kind,timeout,*args,**kwargs)
        refs = list(kwargs['reference_images'])
        kinds = api._reference_kinds(refs)
        refs, kinds = api.videos_first(refs, kinds)
        if prompt.auto_timeout:
            timeout = max(900, timeout)
        report = kwargs.get('on_progress') or (lambda n: None)
        timing = getattr(kwargs.get('on_account'), '__self__', None)
        folder = Path(api.CFG.media_dir)
        folder.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='mv-extend-') as work:
            first = Path(work)/'source.mp4'
            first.write_bytes(base64.b64decode(refs[0].split(',',1)[1],validate=True))
            clip = probe(first)
            if not 0 < clip.duration <= 120.1:
                raise ValueError('续拍原片需在 120 秒之内。')
            count = kinds.count('image')
            notes = []
            remaining = api.MAX_REFERENCE_TOTAL_BYTES - sum(len(base64.b64decode(r.split(',',1)[1])) for r in refs)
            for last in (True,False):
                if len(refs)>=api.MAX_REFERENCE_IMAGES:
                    break
                frame = still(first,last)
                if len(frame)>remaining:
                    break
                count += 1
                refs.append('data:image/jpeg;base64,'+base64.b64encode(frame).decode('ascii'))
                notes.append(f'@Image{count}（[图{count}]）'+('是原片最后一帧，作为新增段起始画面，精确延续姿态、视线、动作方向、镜头、光照及道具位置。'
                              if last else '取自原片开头，仅作为主体身份、脸型、五官比例、发型、体型、材质和色彩依据，不要重放开场或重置服装状态。'))
                remaining -= len(frame)
            kwargs['reference_images'] = refs
            length = f'{prompt.seconds} 秒' if prompt.seconds else '由用户指定时长或由 Muse 自行决定时长的'
            # Keep the model focused on generating a single shot. Local assembly
            # keeps the original frames and doesn't depend on a second remote edit.
            brief = (prompt.by_anchor_count[len(notes)]+'\n'+''.join(notes)+
                     '保持原视频人物或物体的身份、面部和形体特征，保留场景、画幅、光线和运动方向。'
                     f'直接生成并发送一段 {length}新镜头，从 @Video1 最后一帧接着拍。'
                     '仅交付新增段，不重复原片，无需剪辑、拼接或创建项目，原片由客户端保留。')
            result, account = generate(brief,kind,timeout,*args,**kwargs)
            report(97)
            new = folder/Path(result['filename']).name
            dest = folder/('joined_'+new.stem+'.mp4')
            try:
                path, method, original, total = assemble(first,new,prompt.seconds,dest)
            except (OSError,subprocess.TimeoutExpired) as exc:
                raise ValueError('本地合成未完成，原片和 Muse 返回文件已保留在媒体库，请勿重复生成。') from exc
            if getattr(timing,'task_id',None):
                timing.store.update_task(timing.task_id, extension={'source':original,'total':total,
                    'method':method,'added':round(total-original,3),'anchors':len(notes)})
            if path == dest:
                result = dict(result, ext='.mp4', mime='video/mp4', w=clip.width, h=clip.height)
            return dict(result,filename=path.name,size=path.stat().st_size,path=str(path)),account

    api.build_video_prompt, api._run_generation = build,worker
