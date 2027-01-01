"""Adverse file, timing and duplicate delivery cases. No network access."""
from concurrent.futures import ThreadPoolExecutor
from base64 import b64encode
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory
import os
import sys
import threading
import time

import reply_widgets as rw
import reply_stream as rs


def same_source(folder):
    # One transient failure must not spend every retry on duplicate DOM tiles.
    page=Mock()
    data=b'\x89PNG\r\n\x1a\n' + bytes(5000)
    page.js.side_effect=[[],[[0,b64encode(data).decode()]]]
    item=dict(kind='image',src='blob:sample')
    turn=rw.TaskMedia()
    engine=SimpleNamespace(page=page,cfg=SimpleNamespace(media_dir=folder))
    assert not turn.read(engine,[item,item])
    found=turn.read(engine,[item])
    assert found and found[0]['bytes']==len(data)
    assert turn.read(engine,[item])[0]['url']==found[0]['url']
    assert page.js.call_count==2
    # WebM is a valid container for both media elements. Keep their roles apart.
    clip=b'\x1aE\xdf\xa3'+bytes(128)
    encoded=b64encode(clip).decode()
    # Audio uses the batch API. Videos are transferred by byte range.
    page.js=Mock(side_effect=[[[0,encoded]],[len(clip),encoded]])
    for kind in ('audio','video'):
        assert turn.read(engine,[dict(kind=kind,src='blob:clip')])[0]['kind']==kind


def truncated_ranges(folder):
    page=Mock()
    part=b64encode(b'0000ftyp').decode()
    page.js.side_effect=[[16,part],[15,part],[16,'']]
    engine=SimpleNamespace(page=page,cfg=SimpleNamespace(media_dir=folder))
    media=rw.TaskMedia()
    item=dict(kind='video',src='blob:small')
    for i in range(5):assert not media.read(engine,[item])
    assert not media.files and not media.loading and media.transfer is None
    assert page.js.call_count==3


def partial_write(folder):
    engine=Mock()
    engine.cfg.media_dir=folder
    engine._pick_ext.return_value='.mp4'
    engine.extract_bytes.return_value=(bytes(1024),'video/mp4','blob:local')
    decoder=SimpleNamespace(_mp4_duration=lambda _:4,_webm_duration=lambda _:4)
    original=Path.open
    class Interrupted:
        def __init__(self,path):
            self.f=original(path,'xb')
        def __enter__(self):return self
        def write(self,data):
            self.f.write(data[:500])
            raise OSError('test disk full')
        def __exit__(self,*exc):self.f.close()
    with patch.dict(sys.modules,engine=decoder),patch.object(rs.secrets,'token_hex',return_value='qa'):
        with patch.object(Path,'open',lambda path,*a:Interrupted(path)):
            assert not rs.take_video(engine,{'src':'clip'},lambda:False)
        target=folder/'qa.mp4'
        assert not target.exists(), 'incomplete video left in library'
        target.touch()
        assert not rs.take_video(engine,{'src':'clip'},lambda:False)
        assert target.exists(), 'collision removed pre-existing zero-length file'
        target.unlink()
        assert rs.take_video(engine,{'src':'clip'},lambda:False)['bytes']==1024
        target.unlink()


def many_previews(folder):
    folder=folder/'task-previews'
    folder.mkdir(exist_ok=True)
    for i in range(1200):
        path=folder/(f'{i:040x}.png')
        path.write_bytes(b'x')
        if i%2:os.utime(path,(1,1))
    keep=folder/'other.png'
    keep.write_bytes(b'preserve')
    os.utime(keep,(1,1))
    started=time.perf_counter()
    scans=[]
    orig=Path.iterdir
    def entries(path):
        scans.append(path)
        return orig(path)
    with patch.object(Path,'iterdir',entries):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _:rw.TaskMedia.prune(folder,7),range(32)))
    print('1200 previews, 32 cleanup requests, scans',len(scans),'ms',round((time.perf_counter()-started)*1000))
    assert keep.read_bytes()==b'preserve'
    assert len(list(folder.glob('*.png')))==601
    assert len(scans)==1
    with patch('time.monotonic',return_value=time.monotonic()+86400):
        path=folder/('0'*40+'.png')
        os.utime(path,(1,1))
        rw.TaskMedia.prune(folder,7)
        assert not path.exists()


def chat_library(folder):
    source=folder/'task-previews'
    source.mkdir()
    data=(Path(__file__).resolve().parents[1]/'public'/'nailong.png').read_bytes()
    path=source/('c'*40+'.png')
    path.write_bytes(data)
    asset=dict(url='/studio-task-media/'+path.name,bytes=len(data),kind='image')
    def publish(item=asset,owner='a'):
        return rw.publish_chat_image(folder,owner,'thread',item)
    for invalid in [dict(asset,poster=True),dict(asset,kind='video'),dict(asset,url='../picture.png')]:
        assert not publish(invalid)
    with patch('os.replace',side_effect=OSError('disk')):
        try:publish()
        except OSError:pass
        else:raise AssertionError('partial work')
    assert list(folder.iterdir())==[source] and not list((source/'published').iterdir())
    with ThreadPoolExecutor(8) as pool:
        works=set(pool.map(lambda _:publish(),range(32)))
    assert len(works)==1
    work=works.pop()
    assert work.read_bytes()==data and work.stat().st_mtime_ns==path.stat().st_mtime_ns
    assert list(folder.glob('*.png'))==[work]
    assert publish(owner='b')!=work
    work.unlink()
    assert publish() is None and not work.exists() and path.read_bytes()==data
    # A step-only snapshot must not add its images. A late original may
    # share the step's bytes and be published without re-fetching the step.
    item=dict(kind='image',src='blob:sample',original=True)
    page=Mock()
    page.js.return_value=[item]
    engine=SimpleNamespace(page=page,cfg=SimpleNamespace(media_dir=folder),current_acc_id='a')
    media=rw.TaskMedia()
    with patch.object(rw,'original_image',return_value=(b64encode(data).decode(),128,128)):
        step=media.read(engine,[item])
        assert len(list(folder.glob('*.png')))==1
        with patch('os.replace',side_effect=OSError('disk')):
            assert media.from_reply(engine,['key'],library_thread='late')==step
            assert media.library_pending and not media.reply_pending
        assert media.from_reply(engine,['key'],library_thread='late')==step
        assert not media.library_pending and len(list(folder.glob('*.png')))==2


def duplicate_upload(folder):
    chan=rs.Channel(threading.Event())
    upload=rs.FollowUp(id='same',text='follow',files=[dict(name='note.txt',data='data:text/plain;base64,'+b64encode(b'qa').decode())])
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda _:chan.accept(upload),range(96)))
    assert len(chan.queue)==len(chan.uploads)==1
    path=Path(chan.uploads['same'][0].name)
    assert path.is_dir()
    chan.stop.set()
    try:
        chan.accept(rs.FollowUp(id='more',text='late'))
    except rs.HTTPException as exc:assert exc.status_code==409
    else:raise AssertionError('late submit')
    chan.cleanup()
    assert not path.exists()


failures=[]
for check in (same_source,truncated_ranges,partial_write,many_previews,chat_library,duplicate_upload):
    with TemporaryDirectory() as tmp:
        try:
            check(Path(tmp))
            print('PASS',check.__name__)
        except AssertionError as e:
            failures.append(check.__name__)
            print('FAIL',check.__name__,str(e))
assert not failures,failures
