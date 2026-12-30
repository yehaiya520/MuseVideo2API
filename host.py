"""Deployment glue only. The client in public/ uses HTTP, never server internals."""
import ctypes,hashlib,json,os,secrets,shutil,subprocess,sys,threading,time,traceback,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SERVER=ROOT/'.local'
ENGINE=SERVER/'muse2api-main'
BIN=Path(sys.executable).resolve().parent
PORT=int(os.getenv('MV_LOCAL_PORT','18610'))
ADDRESS=f'http://127.0.0.1:{PORT}'
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))
identity=hashlib.sha256(str(ROOT).lower().encode()).hexdigest()[:24]
def log(message):
    with (SERVER/'service.log').open('a',encoding='utf8') as f:f.write(time.strftime('%Y-%m-%d %H:%M:%S ')+str(message)+'\n')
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
def serve():
    os.chdir(ENGINE)
    sys.path.insert(0,str(ENGINE))
    os.environ['MUSE2API_HOME']=str(ENGINE)
    os.environ['MUSE2API_HOST']='127.0.0.1'
    os.environ['MUSE2API_PORT']=str(PORT)
    os.environ['PYTHONUTF8']='1'
    os.environ['MUSE2API_CHROMIUM']=browser()
    os.environ['PATH']=str(BIN)+os.pathsep+os.environ['PATH']
    os.environ['MUSE2API_PROFILE_ROOT']=str(SERVER/'profiles')
    os.environ['MUSE2API_CDP_PORT']=str(PORT+600)
    for env_key in ['MUSE2API_KEY','MUSE2API_DOCKER']:os.environ.pop(env_key,None)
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
    from fastapi.responses import JSONResponse
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1"])
    @app.post("/desktop/session",include_in_schema=False)
    def exchange(request: Request):
        if request.client.host!="127.0.0.1" or request.headers.get("origin")!=ADDRESS:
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
    attach(app,auth,SERVER)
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
    from studio_update import VERSION, attach_updates
    attach_updates(app,upstream,auth,ROOT,SERVER,ADDRESS,desktop=False)
    import uvicorn
    from fastapi.staticfiles import StaticFiles
    @app.get('/studio-id',include_in_schema=False)
    def instance():return {'app':identity,'studio':VERSION,'delivery':delivery_status,'ffmpeg':bool(shutil.which('ffmpeg'))}
    class StudioFiles(StaticFiles):
        async def get_response(self,path,scope):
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
    marker=SERVER/'mv-restart'
    while True:
        before=marker.stat().st_mtime_ns if marker.is_file() else None
        with (SERVER/'service.log').open('ab') as out:rc=child(['serve','--supervised'],out).wait()
        if rc!=0 or not marker.is_file() or marker.stat().st_mtime_ns==before:break
        log('正在重新启动 MuseVideo2API 后台服务。')
        time.sleep(.6)
def shortcut():
    code=r"""$ErrorActionPreference='Stop'
$d=[Environment]::GetFolderPath('Desktop')
$f=Join-Path $d 'MuseVideo2API.lnk'
$sc=(New-Object -ComObject WScript.Shell).CreateShortcut($f)
if((Test-Path $f) -and $sc.WorkingDirectory -ne $env:MVROOT -and (Test-Path -LiteralPath $sc.TargetPath)){exit}
$sc.TargetPath=Join-Path $env:MVROOT '.venv\Scripts\pythonw.exe'
$sc.Arguments='"'+(Join-Path $env:MVROOT 'host.py')+'"'
$sc.WorkingDirectory=$env:MVROOT
$sc.IconLocation=(Join-Path $env:MVROOT 'public\mark.ico')+',0'
$sc.Save()"""
    try:subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',code],env=dict(os.environ,MVROOT=str(ROOT)),creationflags=subprocess.CREATE_NO_WINDOW,timeout=12,check=True)
    except Exception:log('无法创建桌面快捷方式，可通过启动文件打开。')
def launch():
    chrome=browser()
    status=state()
    if status<0:raise RuntimeError('本机服务端口已被其他实例占用，请先关闭冲突的服务。')
    if status==0:
        with (SERVER/'service.log').open('ab') as out:proc=child(['supervise'],out)
        for _ in range(90):
            if state()==1:break
            if proc.poll() is not None:break
            time.sleep(.3)
        if state()!=1:raise RuntimeError('后台服务未启动，请查看 '+str(SERVER/'service.log'))
    if '--no-window' in sys.argv:return
    ticket=secrets.token_urlsafe(32)
    (SERVER/'ticket.sha256').write_text(hashlib.sha256(ticket.encode()).hexdigest(),encoding='ascii')
    page='/studio/#'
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
