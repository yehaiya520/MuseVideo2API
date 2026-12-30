from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import studio_update as u
from tempfile import TemporaryDirectory
from unittest.mock import patch
import io,json,hashlib,zipfile


def verify(desktop):
    names=u.SHARED+('requirements.txt',)
    sha='a'*40
    sha_by_file=[]
    contents={}
    for name in names:
        content=(Path(u.__file__).parent/name).read_bytes()
        if name=='studio_update.py':content=content.replace(f'VERSION = "{u.VERSION}"'.encode(),b'VERSION = "3.0.0"')
        contents[name]=content
        digest=hashlib.sha1(b'blob %d\0'%len(content)+content).hexdigest()
        sha_by_file.append(dict(path=name,sha=digest,mode='100644'))
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,value in contents.items():z.writestr('MuseVideo2API-'+sha+'/'+name,value)
        z.writestr('MuseVideo2API-'+sha+'/.local/muse2api-main/app.py','bad')
    def fetch(url,*args):
        assert 'yehaiya520/MuseVideo2API' in url
        if '/commits/' in url:return json.dumps(dict(sha=sha))
        if '/git/trees/' in url:return json.dumps(dict(tree=sha_by_file))
        return buf.getvalue()
    with patch.object(u,'read',fetch):
        files=u.download('v3.0.0')
        sha_by_file[0]['sha']='0'*40
        try:u.download('v3.0.0')
        except ValueError:pass
        else:raise AssertionError('modified archive accepted')
    asset=io.BytesIO()
    with zipfile.ZipFile(asset,'w') as z:
        for name,value in contents.items():z.writestr('MuseVideo2API-v3.0.0/'+name,value)
    digest=hashlib.sha256(asset.getvalue()).hexdigest()
    def limited(url,*args):
        if url.startswith(u.API):raise u.urllib.error.HTTPError(url,403,'Rate limit',{},None)
        if url.endswith('.sha256'):return (digest+'  MuseVideo2API-v3.0.0-source.zip').encode()
        return asset.getvalue()
    with patch.object(u,'read',limited),patch.object(u.urllib.request,'urlopen') as request:
        link=request.return_value.__enter__.return_value
        link.geturl.return_value=u.RELEASES+'/tag/v3.0.0'
        assert u.latest()['available'] and u.download('v3.0.0')==files
        digest='0'*64
        try:u.download('v3.0.0')
        except ValueError:pass
        else:raise AssertionError('altered release asset accepted')
        link.geturl.return_value='https://example.org/tag/v3.0.0'
        try:u.latest()
        except ValueError:pass
        else:raise AssertionError('unexpected release redirect')
    with TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        state=root/'.local'
        state.mkdir()
        (root/'public').mkdir()
        sentinel=state/'muse2api-main/app.py'
        sentinel.parent.mkdir()
        sentinel.write_bytes(b'frozen')
        for name in names:
            (root/name).write_bytes(b'old' if name!='requirements.txt' else files[name])
        replace=u.os.replace
        def fail(a,b):
            if Path(b).name=='conversation.js' and not Path(a).parent.parent.name.startswith('mv-backup-'):
                raise OSError('test')
            replace(a,b)
        with patch.object(u.os,'replace',fail):
            try:u.install(root,state,files.copy(),desktop)
            except OSError:pass
            else:raise AssertionError('no rollback')
        assert all((root/n).read_bytes()==b'old' for n in names[:-1])
        short=files.copy()
        del short['host.py']
        for invalid in (short, {**files,'requirements.txt':b'incompatible'}):
            try:u.install(root,state,invalid,desktop)
            except ValueError:pass
            else:raise AssertionError('invalid update accepted')
        def corrupt(a,b):
            replace(a,b)
            if Path(b)==root/'host.py' and not Path(a).parent.name.startswith('mv-backup-'):
                Path(b).write_bytes(b'drift')
        with patch.object(u.os,'replace',corrupt):
            try:u.install(root,state,files.copy(),desktop)
            except ValueError:pass
            else:raise AssertionError('post-install corruption accepted')
        assert all((root/n).read_bytes()==b'old' for n in names[:-1])
        assert not (state/'mv-restart').exists()
        backup=u.install(root,state,files.copy(),desktop)
        assert (state/backup/'random_prompt.py').read_bytes()==b'old'
        assert sentinel.read_bytes()==b'frozen'
        assert all((root/n).read_bytes()==contents[n] for n in names)
        print('desktop' if desktop else 'source','verification, rollback and isolation OK')


if __name__=='__main__':
    verify(True)
    verify(False)
