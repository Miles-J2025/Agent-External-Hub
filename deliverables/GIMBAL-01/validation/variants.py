"""Two independent CAD rebuilds at opposite trim settings. Synthetic inputs only."""
import json
import sys
import argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'cad'))
from model import build,read
from check import static_check
from fit import delayed


def check_variant(sign):
    p=read()
    a=p['mechanism']
    a.update(roll_x=sign*5,roll_z=sign*1,pitch_y=sign*6,pitch_z=sign*2,
             yaw_x=18+sign*9,yaw_y=sign*5)
    if sign==1:
        p['motor'].update(diameter=45.8,rotor_pcd=22.4,stator_pcd=21.6)
        p['encoder']['air_gap']=1.25
        p['phone'].update(case_side=1.1,case_back=2.0)
    model=build(p,True)
    check=static_check(model)
    report=dict(input=p,rigid_items=check['items'],print_codes=sorted(model.meshes),
                invalid=check['invalid'],overlaps=check['overlaps_mm3'],
                tool_conflicts=[t for t in check['tools'] if set(t['remove_or_fit_later'])-delayed(t)],
                method='synthetic corner at joint zero, BRep and staged tools only')
    return report


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--dir',type=Path,default=ROOT/'build')
    opt=args.parse_args()
    opt.dir.mkdir(parents=True,exist_ok=True)
    summary=[]
    for sign in (-1,1):
        row=check_variant(sign)
        summary.append(row)
        print('CORNER',sign,row['overlaps'],row['tool_conflicts'],flush=True)
    (opt.dir/'variants.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8',newline='\n')
    assert all(not r[k] for r in summary for k in ('overlaps','invalid','tool_conflicts'))
