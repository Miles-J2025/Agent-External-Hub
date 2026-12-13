"""Assemble a deterministic offline bundle. No downloads or publication.
Run after build.mjs, tests and build-controller.py --source-dir.
"""
from pathlib import Path
import hashlib
import json
import sys
import re
import zipfile

root=Path(__file__).resolve().parents[1]
sources=Path(sys.argv[1]).resolve(strict=True)
out=Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=True)
name='FPV-PID-LAB-01-v1.0.0'
entry='航迹FPV飞行与PID调试实验室.html'
assert (sources/'REVISION').read_text().strip()=='77d01ba3b76a22909d5f09cb0628820141f95eaa'
assert (sources/'src/main/flight/pid.c').is_file()
def sha256(data):
    return hashlib.sha256(data).hexdigest()
def files():
    yield entry,(root/'build'/entry).read_bytes()
    yield '先读我.md',(root/'docs/快速开始.md').read_bytes()
    yield '实验/俯仰回弹.json',(root/'evidence/rebound.json').read_bytes()
    yield '实验/俯仰振荡.json',(root/'evidence/oscillation.json').read_bytes()
    exclude={'build','__pycache__','.git','node_modules'}
    for path in sorted(root.rglob('*')):
        rel=path.relative_to(root)
        if path.is_file() and not set(rel.parts)&exclude and path.name not in ('manifest.json','release.json') and path.suffix not in ('.mp4','.png','.zip','.pyc'):
            yield 'source/lab/'+rel.as_posix(),path.read_bytes()
    for path in sorted(sources.rglob('*')):
        if not path.is_file():
            continue
        rel=path.relative_to(sources).as_posix()
        if not (rel.startswith('src/main/') or rel in ('LICENSE','REVISION','DEFAULT_LICENSE.md')):
            raise ValueError('Unexpected file in BF source pack')
        yield 'source/bf451/'+rel,path.read_bytes()
def emit(archive,name,data):
    info=zipfile.ZipInfo(name,(2026,12,13,0,0,0))
    info.create_system=3
    info.external_attr=0o100644 << 16
    archive.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
manifest={'version':'1.0.0','entry':entry,'license':'GPL-3.0-or-later','files':{}}
path=out/(name+'.zip')
with zipfile.ZipFile(path,'w') as z:
    for key,data in files():
        if key in manifest['files']:
            raise ValueError('Duplicate: '+key)
        if re.search(rb'(?:[A-Z]:[\\/]Users[\\/]|[A-Z]:[\\/]Agent-External-Hub|github_pat_[A-Za-z0-9_]{20}|gh[pors]_[a-zA-Z0-9]{24}|-----BEGIN [A-Z ]*PRIVATE KEY)',data):
            raise ValueError('Review path or token in '+key)
        emit(z,key,data)
        manifest['files'][key]={'bytes':len(data),'sha256':sha256(data)}
    emit(z,'files.json',(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n').encode())
with zipfile.ZipFile(path) as z:
    assert not z.testzip()
    for key,row in manifest['files'].items():
        assert sha256(z.read(key))==row['sha256']
print(path.name,path.stat().st_size,sha256(path.read_bytes()),len(manifest['files']),'indexed files')
