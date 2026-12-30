"""Explicit local desktop stress check. Creates and removes a single test clip."""
import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import secrets
import sys
import tempfile
import threading
import time
import requests

if not __debug__:
    raise SystemExit("Assertions are required")

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--engine',type=Path,required=True,help='Installed engine directory, with config.py')
parser.add_argument('--port',type=int,default=18610)
args=parser.parse_args()
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.append(str(args.engine.resolve()))
from config import CFG
from continuation_test import synth

base=f'http://127.0.0.1:{args.port}'
s=requests.Session()
s.trust_env=False
s.headers['Authorization']='Bearer '+CFG.api_key
state=s.get(base+'/studio-service',timeout=5,allow_redirects=False).json()
assert state.get('managed') and state.get('instance') and not state.get('restarting')
expected=s.get(base+'/studio-id',timeout=5,allow_redirects=False).json()['app']
folder=Path(CFG.media_dir)/'task-previews'
folder.mkdir(exist_ok=True)
assert not folder.is_symlink() and not getattr(folder,'is_junction',lambda:False)()
path=folder/(secrets.token_hex(20)+'.mp4')
with tempfile.TemporaryDirectory() as tmp:
    data=synth(Path(tmp)/'clip.mp4',size='320x240',seconds=3).read_bytes()
media='/studio-task-media/'+path.name
paths=['/readyz','/studio-service','/studio-chat/capabilities','/studio-id',media,media,media,'/admin/tasks?limit=4']
local=threading.local()
clients=[]
def one(i):
    if not hasattr(local,'session'):
        local.session=requests.Session()
        local.session.trust_env=False
        local.session.headers.update(s.headers)
        clients.append(local.session)
    idx=i%len(paths)
    p=paths[idx]
    t=time.perf_counter()
    opts={}
    if idx==4:opts={'Range':f'bytes={i}-{i+303}'}
    if idx==5:opts={'Range':'bytes=-128'}
    resp=local.session.get(base+p,headers=opts,timeout=10,allow_redirects=False)
    assert resp.status_code==(206 if opts else 200),(idx,resp.status_code)
    if p==media:
        assert resp.headers['X-Content-Type-Options']=='nosniff'
        assert resp.content==(data[i:i+304] if idx==4 else data[-128:] if idx==5 else data)
        if idx==5:assert resp.headers['Content-Range']==f'bytes {len(data)-128}-{len(data)-1}/{len(data)}'
        if idx==4:assert resp.headers['Content-Range']==f'bytes {i}-{i+303}/{len(data)}'
    else:
        obj=resp.json()
        if idx==1:assert obj['instance']==state['instance'] and not obj['restarting']
        if idx==3:assert obj['app']==expected
        if idx==2:assert obj['quota_handoff'] and obj['original_files']
        if idx==0:assert obj['accounts']>=0
        if idx==7:assert isinstance(obj['tasks'],list) and len(obj['tasks'])<=4
    return idx,1000*(time.perf_counter()-t)
assert len(data)>3000
with path.open('xb') as f:f.write(data)
try:
    for threads in (8,24,40):
        t=time.perf_counter()
        with ThreadPoolExecutor(threads) as ex:results=list(ex.map(one,range(1600)))
        elapsed=time.perf_counter()-t
        samples=sorted(v for _,v in results)
        print('PASS',threads,'clients',len(samples),round(len(samples)/elapsed,1),'req/s p50 p95 p99 max ms',*(round(samples[i],1) for i in [800,1520,1584,-1]),flush=True)
        assert len(set(idx for idx,v in results))==len(paths)
finally:
    s.close()
    for client in clients:client.close()
    for i in range(40):
        try:path.unlink();break
        except PermissionError:time.sleep(.1)
    assert not path.exists()
