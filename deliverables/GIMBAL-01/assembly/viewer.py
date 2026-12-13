"""Build a local, network-independent WebGL viewer of the native tessellation."""
import base64
import gzip
import json
import struct
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def main():
    source=ROOT/'build'
    data=json.loads((source/'scene.json').read_text(encoding='utf8'))
    mesh=dict(np.load(source/'scene.npz'))
    blob=bytearray()
    entries=[]
    for entry in data['items']+data['harness']:
        if entry['role']=='weight':continue
        k=entry['name']
        v=mesh[k+'_v']
        f=mesh[k+'_f']
        uniq,back=np.unique(np.round(v*100).astype(np.int32),axis=0,return_inverse=True)
        assert abs(uniq).max()<32767
        ix=back.reshape(-1)[f]
        # Request only non-degenerate triangles, quantization is 10 micrometres.
        ix=ix[(ix[:,0]!=ix[:,1])&(ix[:,1]!=ix[:,2])&(ix[:,2]!=ix[:,0])]
        small={k:entry[k] for k in ['name','group','color','role','label','code','bounds']}
        small.update(n=len(uniq),tri=len(ix))
        entries.append(small)
        blob+=uniq.astype('<i2').tobytes()
        if len(blob)%4: blob+=b'\0\0'
        blob+=ix.astype('<u4').tobytes()
    geo=data['parameters']['mechanism']
    header=json.dumps(dict(items=entries,axes=data['axes'],hardware=geo['hard_deg'],
                           soft=geo['soft_deg'],revision=data['parameters']['revision']),
                      ensure_ascii=False,separators=(',',':')).encode()
    header+=b' '*((-len(header))%4)
    body=struct.pack('<I',len(header))+header+blob
    raw=gzip.compress(body,compresslevel=7,mtime=0)
    assert gzip.decompress(raw)==body
    template=(ROOT/'assembly/view.html').read_text(encoding='utf8')
    output=source/'GIMBAL-01-viewer.html'
    output.write_text(template.replace('__MESH_GZIP__',base64.b64encode(raw).decode()),
                      encoding='utf8',newline='\n')
    print(len(entries),'solids',sum(e['tri'] for e in entries),'triangles',output.stat().st_size,'bytes')


if __name__=='__main__':
    main()
