"""Verify downloaded release files and the archive index with Python 3.10+.
No extraction, execution, sign-in or network access. The reviewed manifest
must come from the pinned upstream PR or its corresponding Fork commit.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

def check(value,reason):
    if not value:
        raise ValueError(reason)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def check_archive(path,app_hash):
    with zipfile.ZipFile(path) as z:
        catalog=json.loads(z.read('files.json'))
        entries=catalog['files']
        check(len(z.namelist())==len(set(z.namelist())), 'duplicate file in archive')
        check(set(z.namelist())==set(entries)|{'files.json'},'archive index differs')
        check(catalog['version']=='1.0.0','unexpected version')
        check(entries[catalog['entry']]['sha256']==app_hash,'application hash mismatch')
        for name,meta in entries.items():
            check('\\' not in name and ':' not in name and
                  not name.startswith('/') and '..' not in name.split('/'), 'bad member path')
            data=z.read(name)
            check(len(data)==meta['bytes'] and sha256(data)==meta['sha256'],name)
        check('source/bf451/src/main/flight/pid.c' in entries, 'missing controller sources')
        print('PASS archive index,',len(entries),'members plus files.json')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path,help='folder with the downloaded ZIP and videos')
    parser.add_argument('--manifest',type=Path,default=Path(__file__).resolve().parents[1]/'manifest.json')
    parser.add_argument('--zip-only',action='store_true')
    args=parser.parse_args()
    manifest=json.loads(args.manifest.read_text(encoding='utf8'))
    check(manifest['task']=='FPV-PID-LAB-01' and manifest['version']=='1.0.0','version mismatch')
    found=0
    for asset in manifest['assets']:
        name=asset['name']
        check(name==Path(name).name,'invalid asset path')
        if args.zip_only and not name.endswith('.zip'):
            continue
        path=args.folder/name
        check(path.stat().st_size==asset['bytes'],name+' byte count differs')
        h=hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):
                h.update(chunk)
        check(h.hexdigest()==asset['sha256'],name+' hash mismatch')
        print('PASS',name,path.stat().st_size,h.hexdigest())
        found+=1
        if name.endswith('.zip'):
            check_archive(path,manifest['application']['sha256'])
    check(found==(1 if args.zip_only else 3),'asset count mismatch')

if __name__=='__main__':
    main()
