"""Deployment glue only. The client in public/ uses HTTP, never server internals."""
import ctypes,hashlib,json,os,secrets,shutil,subprocess,sys,threading,time,traceback,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def deployment(root, local, executable):
    """Resolve paths only. Never infer ownership from an arbitrary sibling."""
    if (root/'setup_studio.py').is_file() or (root/'.local').is_dir():
        server=root/'.local'
        return server,server,executable.parent
    if (root/'backend').is_dir() and (root/'runtime').is_dir():
        return root/'backend',root,root/'runtime'
    if local and root==local/'MuseVideo2API':
        server=local/'Muse2API'
        return server,root,server/'venv'/'Scripts'
    raise RuntimeError('找不到安装目录，请从完整源码目录运行 Start.cmd。')

local=os.environ.get('LOCALAPPDATA')
SERVER,STATE,BIN=deployment(ROOT,Path(local).resolve() if local else None,Path(sys.executable).resolve())
ENGINE=SERVER/'muse2api-main'
BUNDLED=SERVER==ROOT/'backend'

PORT=int(os.getenv('MV_LOCAL_PORT','18610'))
ADDRESS=f'http://127.0.0.1:{PORT}'
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))
identity=hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:24]
def log(message):
    with (STATE/'service.log').open('a',encoding='utf8') as f:f.write(time.strftime('%Y-%m-%d %H:%M:%S ')+str(message)+'\n')
def browser():
    for part in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'):
        for name in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA'):
            path=Path(os.environ.get(name,'C:/'))/part
            if path.is_file():return str(path)
    raise RuntimeError('请先安装 Google Chrome 或 Microsoft Edge。')
def state():
    try:
        with OPENER.open(ADDRESS+'/studio-id',timeout=2) as f:
            return 1 if json.load(f).get('app')==identity else -1
    except (urllib.error.HTTPError,ValueError,AttributeError):return -1
    except OSError:return 0
def update_network():
    # Follow the current user's Windows system proxy and keep local CDP traffic local.
    settings=urllib.request.getproxies_registry()
    for k in ('http','https'):
        name=k.upper()+'_PROXY'
        if settings.get(k):os.environ[name]=settings[k]
        elif inherited.get(name):os.environ[name]=inherited[name]
        else:os.environ.pop(name,None)
    os.environ['NO_PROXY']='127.0.0.1,localhost,::1'
inherited=os.environ.copy()
def watch_network():
    while True:
        time.sleep(20)
        try:update_network()
        except Exception:pass
def tool():
    if not BUNDLED or shutil.which('ffmpeg'):return
    import tempfile,zipfile
    url='https://files.pythonhosted.org/packages/d9/07/73b19acba7237928a8199c5526d9370b842bf51db457c4cbe835d7d2b9cd/imageio_ffmpeg-0.8.2-py3-none-win_amd64.whl'
    try:
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            src=Path(folder)/'package.whl'
            with urllib.request.urlopen(url,timeout=45) as r,src.open('wb') as f:shutil.copyfileobj(r,f)
            with src.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!='c5d528e1daa9c17c71d7a600c31e1a0983ca739a20dd014159b2b7431b0b1ea7':raise ValueError()
            with zipfile.ZipFile(src) as z:
                name=next(i for i in z.namelist() if i.startswith('imageio_ffmpeg/binaries/ffmpeg-') and i.endswith('.exe'))
                exe=Path(folder)/'ffmpeg.exe'
                with z.open(name) as r,exe.open('wb') as f:shutil.copyfileobj(r,f)
                os.replace(exe,BIN/'ffmpeg.exe')
    except Exception as e:log('FFmpeg 未安装，重启后重试。'+type(e).__name__)

def serve():
    os.chdir(ENGINE)
    sys.path.insert(0,str(ENGINE))
    os.environ['MUSE2API_HOME']=str(ENGINE)
    os.environ['MUSE2API_HOST']='127.0.0.1'
    os.environ['MUSE2API_PORT']=str(PORT)
    os.environ['PYTHONUTF8']='1'
    os.environ['MUSE2API_CHROMIUM']=browser()
    os.environ['PATH']=str(BIN)+os.pathsep+os.environ['PATH']
    if STATE==SERVER or BUNDLED:
        os.environ['MUSE2API_PROFILE_ROOT']=str(SERVER/'profiles')
    os.environ['MUSE2API_CDP_PORT']=str(PORT+600)
    if STATE==SERVER or BUNDLED:
        for env_key in ['MUSE2API_KEY','MUSE2API_DOCKER']:os.environ.pop(env_key,None)
    threading.Thread(target=tool,daemon=True).start()
    update_network()
    threading.Thread(target=watch_network,daemon=True).start()
    sys.path.insert(0,str(ROOT))
    from app import app, CFG
    import app as upstream
    try:
        from delivery import install
        delivery_status=install(upstream)
    except Exception as e:
        delivery_status='native'
        log('新版引擎兼容性检查失败，启用原生轮询。'+type(e).__name__)
    from app import auth
    from fastapi import Depends, HTTPException, Request
    from fastapi.responses import JSONResponse, HTMLResponse
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1"])
    @app.get('/desktop',include_in_schema=False)
    def maintenance():
        return HTMLResponse("""<!doctype html><meta charset="utf-8"><title>MuseVideo2API</title>
        <p>正在打开管理台…</p><script>
        (async()=>{
          const ticket=location.hash.slice(1);
          history.replaceState(null,'','/desktop');
          const res=await fetch('/desktop/session',{method:'POST',headers:{'X-Launch':ticket}});
          if(!res.ok)throw Error();
          localStorage.setItem('muse2api_key',(await res.json()).key);
          location.replace('/admin#start');
        })().catch(()=>document.querySelector('p').textContent='启动链接已失效，请重新打开工作台。')
        </script>""",headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'})
    @app.post("/desktop/session",include_in_schema=False)
    def exchange(request: Request):
        if request.client.host!="127.0.0.1" or request.headers.get("origin")!=ADDRESS or request.headers.get("host")!=ADDRESS.split("//")[1]:
            raise HTTPException(403)
        token=request.headers.get("x-launch","")
        proof=SERVER/"ticket.sha256"
        with launch_lock:
            if not proof.is_file() or not 0 <= time.time()-proof.stat().st_mtime < 60:
                raise HTTPException(403)
            if not secrets.compare_digest(hashlib.sha256(token.encode()).hexdigest(),proof.read_text()):
                raise HTTPException(403)
            proof.unlink()
        return JSONResponse({"key":CFG.api_key},headers={"Cache-Control":"no-store"})
    launch_lock=threading.Lock()
    from random_prompt import attach
    attach(app,auth,STATE)
    @app.get('/studio-extension-path',include_in_schema=False)
    def extension_path(_=Depends(auth)):
        folder=ENGINE/'extension'
        return {'path':str(folder) if (folder/'manifest.json').is_file() else ''}
    from reply_stream import install as install_replies
    install_replies(upstream)
    from continuation import install as install_continuation
    install_continuation(upstream)
    from chat_documents import attach_documents
    attach_documents(app,auth)
    from studio_update import VERSION, SHARED, attach_updates
    attach_updates(app,upstream,auth,ROOT,STATE,ADDRESS,desktop=STATE==ROOT)
    import uvicorn
    from fastapi.staticfiles import StaticFiles
    @app.get('/studio-id',include_in_schema=False)
    def instance():return {'app':identity,'studio':VERSION,'delivery':delivery_status,'ffmpeg':bool(shutil.which('ffmpeg'))}
    class StudioFiles(StaticFiles):
        async def get_response(self,path,scope):
            # Ignore obsolete scripts or local extras left by earlier installs.
            if path not in ('.','') and 'public/'+path.replace(os.sep,'/') not in SHARED:
                raise HTTPException(404)
            response=await super().get_response(path,scope)
            response.headers['Cache-Control']='no-store'
            response.headers['Referrer-Policy']='no-referrer'
            response.headers['X-Frame-Options']='DENY'
            response.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; script-src-attr 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
            return response
    app.mount('/studio',StudioFiles(directory=str(ROOT/'public'),html=True),name='studio')
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=PORT,access_log=False))
    if '--supervised' in sys.argv:
        app.state.studio_server=server
    server.run()
def child(args,out):
    return subprocess.Popen([str(BIN/'python.exe'),str(ROOT/'host.py'),*args],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
def supervise():
    os.environ["PYTHONUTF8"]="1"
    marker=STATE/'mv-restart'
    while True:
        before=marker.stat().st_mtime_ns if marker.is_file() else None
        with (STATE/'service.log').open('ab') as out:rc=child(['serve','--supervised'],out).wait()
        if rc!=0 or not marker.is_file() or marker.stat().st_mtime_ns==before:break
        log('正在重新启动 MuseVideo2API 后台服务。')
        time.sleep(.6)
def shortcut():
    if STATE==ROOT and not BUNDLED:return
    code=r"""$ErrorActionPreference='Stop'
$d=[Environment]::GetFolderPath('Desktop')
$f=Join-Path $d 'MuseVideo2API.lnk'
$sc=(New-Object -ComObject WScript.Shell).CreateShortcut($f)
if((Test-Path $f) -and $sc.WorkingDirectory -ne $env:MVROOT -and (Test-Path -LiteralPath $sc.TargetPath)){exit}
$sc.TargetPath=$env:MVWINDOW
$sc.Arguments='"'+(Join-Path $env:MVROOT 'host.py')+'"'
$sc.WorkingDirectory=$env:MVROOT
$sc.IconLocation=(Join-Path $env:MVROOT 'public\mark.ico')+',0'
$sc.Save()"""
    try:subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',code],env=dict(os.environ,MVROOT=str(ROOT),MVWINDOW=str(BIN/'pythonw.exe')),creationflags=subprocess.CREATE_NO_WINDOW,timeout=12,check=True)
    except Exception:log('无法创建桌面快捷方式，可通过启动文件打开。')
def launch():
    chrome=browser()
    status=state()
    if status<0:raise RuntimeError('本机服务端口已被其他实例占用，请先关闭冲突的服务。')
    if status==0:
        with (STATE/'service.log').open('ab') as out:proc=child(['supervise'],out)
        for _ in range(90):
            if state()==1:break
            if proc.poll() is not None:break
            time.sleep(.3)
        if state()!=1:raise RuntimeError('后台服务未启动，请查看 '+str(STATE/'service.log'))
    if '--no-window' in sys.argv:return
    ticket=secrets.token_urlsafe(32)
    (SERVER/'ticket.sha256').write_text(hashlib.sha256(ticket.encode()).hexdigest(),encoding='ascii')
    page='/desktop#' if '--maintenance' in sys.argv else '/studio/#'
    subprocess.Popen([chrome,'--new-window',ADDRESS+page+ticket])
    shortcut()
if __name__=='__main__':
    try:
        if 'serve' in sys.argv:serve()
        elif 'supervise' in sys.argv:supervise()
        else:launch()
    except Exception as e:
        log(traceback.format_exc())
        if not any(k in sys.argv for k in ['serve','supervise','--no-window']):
            ctypes.windll.user32.MessageBoxW(0,str(e),'MuseVideo2API',16)
        sys.exit(1)
