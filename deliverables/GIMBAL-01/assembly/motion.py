"""Make a static SVG of the three motion planes from the CAD vertices."""
from pathlib import Path
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
import json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'build'
db=json.loads((source/'scene.json').read_text(encoding='utf8'))
mesh=dict(np.load(source/'scene.npz'))
limits=db['parameters']['mechanism']
svg=['''<svg xmlns="http://www.w3.org/2000/svg" width="1510" height="735" viewBox="0 0 1510 735">
<title>GIMBAL-01 三轴方向与工作范围</title>
<style>text{font:18px 'Microsoft YaHei','Noto Sans CJK SC',sans-serif;fill:#234153}
.title{font-weight:700;font-size:31px}.h{font-size:23px;font-weight:700}.s{font-size:16px;fill:#507080}</style>
<rect width="1510" height="735" fill="#f3f7f9"/>
<text x="38" y="57" class="title">GIMBAL-01　轴线与运动范围</text>
<text x="1470" y="57" text-anchor="end">其余轴置零　·　投影外包络　·　尺寸不按同一比例</text>''']


def pairs(pts):
    return ' '.join(f'{x:.1f},{y:.1f}' for x,y in pts)


def hull(points):
    return points[ConvexHull(points).vertices]


for j,(k,label,desc,dirs,ref) in enumerate([
    ('R','横滚','面向屏幕　绕 +Y',((1,0,0),(0,0,-1)),(0,0,1)),
    ('P','俯仰','从右往左看　绕 −X',((0,1,0),(0,0,-1)),(0,1,0)),
    ('Y','航向','从上往下看　绕 +Z',((1,0,0),(0,-1,0)),(0,1,0))]):
    x=26+495*j
    center=np.array([x+234,373])
    o,n=map(np.array,db['axes'][k])
    A=np.array(dirs)
    hard,soft=(limits[v][k] for v in ('hard_deg','soft_deg'))
    groups='RPY'[:j+1]
    shape={}
    for g in groups:
        pts=np.vstack([mesh[i['name']+'_v'] for i in db['items'] if i['group']==g and
                       i['role'] not in ('weight','reserve')])
        shape[g]=hull((pts-o)@A.T)
    clouds=hull(np.vstack(list(shape.values())))
    scale=152/np.linalg.norm(clouds,axis=1).max()
    def matrix(deg):
        return Rotation.from_rotvec(n*np.deg2rad(float(deg))).as_matrix()
    def arrow(deg,r):
        return center+r*(A@matrix(deg)@ref)
    svg.append(f'<rect x="{x}" y="87" rx="12" width="468" height="566" fill="white"/>')
    svg.append(f'<text x="{x+24}" y="127" class="h">{k}　{label}</text>')
    svg.append(f'<text x="{x+443}" y="127" class="s" text-anchor="end">{desc}</text>')
    for delta in (-hard,hard):
        t=A@matrix(delta)@A.T
        svg.append(f'<polygon points="{pairs(center+scale*clouds@t.T)}" fill="#e2e9ef" fill-opacity=".45" stroke="#93a6b4" stroke-width="1.6" stroke-dasharray="6 5"/>')
    for g in reversed(groups):
        c=dict(R='#da8349',P='#469d99',Y='#36638c')[g]
        svg.append(f'<polygon points="{pairs(center+scale*shape[g])}" fill="{c}" fill-opacity=".62" stroke="{c}" stroke-width="1.8"/>')
    for a,b,c in [(-hard,hard,'#d68b33'),(-soft,soft,'#087c75')]:
        arc=[arrow(v,181) for v in np.linspace(a,b,161)]
        svg.append(f'<polyline points="{pairs(arc)}" stroke="{c}" stroke-width="8" fill="none"/>')
    for d in [-hard,0,hard]:
        end=arrow(d,187)
        svg.append(f'<polyline points="{pairs([center,end])}" stroke="#153b52" stroke-width="{2 if not d else 1.5}" stroke-dasharray="{0 if not d else 5}" fill="none"/>')
        t=arrow(d,205)
        if k=='Y' and d: t[1]+=20
        l=(f"{d:+}°" if d else '0°')
        svg.append(f'<text x="{t[0]:.2f}" y="{t[1]+6:.2f}" text-anchor="middle">{l}</text>')
    svg.append(f'<circle cx="{center[0]}" cy="{center[1]}" r="7" stroke="#153b52" stroke-width="3" fill="white"/>')
    svg.append(f'<text x="{x+22}" y="627" style="fill:#087c75">软件范围 ±{soft}°</text>')
    svg.append(f'<text x="{x+445}" y="627" style="fill:#a85613" text-anchor="end">机械止挡 ±{hard}°</text>')
svg.append('''<text x="38" y="700">彩色为中位各运动组的凸包，虚线为两端极限。圆点为轴心，角度以右手规则计。俯仰正向朝下。</text>
<text x="1465" y="700" text-anchor="end" class="s">横拍　/　无连续旋转</text></svg>''')
(source/'motion.svg').write_text('\n'.join(svg)+'\n',encoding='utf8',newline='\n')
