"""Package this task only, normalize ZIP headers, never upload files."""
import hashlib
from pathlib import Path
import csv
import json
import zipfile
import stat

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'build'
VERSION='GIMBAL-01-r1'
BASE='https://github.com/zhaozhongyu094-afk/Agent-External-Hub'
ZIP=OUT/'GIMBAL-01-print.zip'
ASSETS=[ZIP,OUT/'GIMBAL-01.step',OUT/'GIMBAL-01-viewer.html']


def hashof(data):
    return hashlib.sha256(data).hexdigest()


def addfile(z,name,data):
    info=zipfile.ZipInfo(name,(2026,12,13,0,0,0))
    info.create_system=3
    info.external_attr=(stat.S_IFREG|0o644)<<16
    z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)


def package():
    with (OUT/'parts.csv').open(encoding='utf8') as f:
        rows=list(csv.DictReader(f))
    paths=['print/mesh/'+r['category']+'/'+r['part']+'.stl' for r in rows]
    assert len(set(paths))==len(rows)==23
    files={k:(ROOT/k).read_bytes() for k in paths}
    for name in ['print/README.md','print/量规.md','print/fit.ini','cad/parameters.json','LICENSE.md']:
        files[name]=(ROOT/name).read_bytes()
    for name in ['parts.csv','slice.csv','mesh.json','walls.json']:
        files[('print/' if name=='parts.csv' else 'validation/')+name]=(OUT/name).read_bytes()
    files['请先读我.txt']=(
        'GIMBAL-01-r1  ·  单位 mm，100% 原比例。\n'
        '1. 请先打开 print/README.md 和 print/量规.md。仅先打印 print/mesh/gauges 内四件。\n'
        '2. print/mesh/measure_first 内为标称装配，逐件复测电机、磁钢、板卡、壳和电池后再定版。\n'
        '3. 数量与支撑见 print/parts.csv。尚未实物试印或通电，不能直接装真机。\n'
        '4. 完整源工程、装配图和采购单见 '+BASE+'/tree/'+VERSION+'/deliverables/GIMBAL-01\n'
    ).encode('utf-8-sig')
    files['SHA256SUMS.txt']=''.join(hashof(v)+'  '+k+'\n' for k,v in sorted(files.items())).encode()
    with zipfile.ZipFile(ZIP,'w') as z:
        for k,v in sorted(files.items()):addfile(z,k,v)
    with zipfile.ZipFile(ZIP) as z:
        assert z.testzip() is None and all(z.read(k)==v for k,v in files.items())
    print(len(paths),'STLs;',len(files),'ZIP members')
    for f in ASSETS:print(f.name,f.stat().st_size,hashof(f.read_bytes()))


if __name__=='__main__':package()
