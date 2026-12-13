"""Exercise PrusaSlicer CLI; keep toolpaths local, archive only test records."""
import argparse
import csv
import re
import subprocess
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def path_metrics(data):
    # Default PrusaSlicer uses absolute E with G92 resets. Count XY deposit only.
    assert 'M82' in data and '\nM83' not in data
    rx = re.compile(r'([XYE])(-?[0-9.]+)')
    e = 0
    part,other = 0.,0.
    accessory = False
    xmin=ymin=1e6
    xmax=ymax=-1e6
    for line in data.splitlines():
        if line.startswith(';TYPE:'):
            accessory=any(s in line for s in ('Support material','Skirt','Brim','Wipe'))
        if line.startswith(('G1 ','G92 ','G0 ')) and 'E' in line:
            cmd = dict(rx.findall(line.split(';')[0]))
            if 'E' not in cmd:
                continue
            val=float(cmd['E'])
            de=val-e
            e=val
            if line.startswith('G92') or de<=0 or not ('X' in cmd or 'Y' in cmd):
                continue
            if accessory: other+=de
            else: part+=de
            if 'X' in cmd:
                x=float(cmd['X'])
                xmin=min(x,xmin)
                xmax=max(x,xmax)
            if 'Y' in cmd:
                y=float(cmd['Y'])
                ymin=min(y,ymin)
                ymax=max(y,ymax)
    edge=round(min(xmin,ymin,220-xmax,220-ymax)-.225,3)
    assert part>0 and edge>=0, (part,edge)
    return part/(part+other),edge


def trial(tool, mesh, dest, support):
    out = dest/(mesh.stem+'.gcode')
    out.unlink(missing_ok=True)
    cmd = [tool, '--datadir', str(dest/'prefs'), '--load',str(ROOT/'print/fit.ini'),
           '--center','110,110','--export-gcode','--output',str(out)]
    if support:
        cmd.append('--support-material')
    result = subprocess.run(cmd+[str(mesh)],capture_output=True)
    if result.returncode != 0:
        raise RuntimeError((mesh,result.stdout[-1000:],result.stderr[-1000:]))
    data = out.read_text(encoding='utf-8',errors='replace')
    def field(key):
        return re.search(r'(?m)^; '+re.escape(key)+r' = (.*)$',data)[1]
    moves = len(re.findall(r'^G1\s.*[XY][\d.]+.* E[\d.]+',data,flags=re.M))
    layers = data.count(';LAYER_CHANGE')
    object_layers = len(set(re.findall(r'(?m)^;Z:([0-9.]+)',data)))
    length = float(field('filament used [mm]'))
    assert moves > 10 and layers > 0 and length > 0
    fraction,edge=path_metrics(data)
    return dict(part=mesh.stem,slicer=data.splitlines()[0].split(' on ')[0].lstrip('; '),
                exit=result.returncode,support='auto' if support else 'off',layer_changes=layers,z_levels=object_layers,
                extrude_moves=moves,filament_mm=length,filament_g=field('filament used [g]'),
                model_g=round(float(field('filament used [g]'))*fraction,3),
                bed_margin_mm=edge,time_est=field('estimated printing time (normal mode)'),
                support_sections=data.count(';TYPE:Support material\n'))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--slicer',default=os.environ.get('PRUSA_SLICER','prusa-slicer'))
    cli.add_argument('--gauges',action='store_true')
    cli.add_argument('--dir',type=Path,default=ROOT/'print/mesh')
    cli.add_argument('--out',type=Path,default=ROOT/'build')
    a = cli.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    files = sorted((a.dir/'gauges' if a.gauges else a.dir).rglob('*.stl'))
    support = set()
    if not a.gauges:
        with (a.out/'parts.csv').open(encoding='utf8') as fin:
            rows = list(csv.DictReader(fin))
        support = {r['part'] for r in rows if r['support']=='auto'}
        assert {m.stem for m in files} == {r['part'] for r in rows}
    assert len(files)==len({m.stem for m in files}) and files
    logs=[]
    for mesh in files:
        log=trial(a.slicer,mesh,a.out,mesh.stem in support)
        logs.append(log)
        print(log,flush=True)
    with (a.out/('gauge_slice.csv' if a.gauges else 'slice.csv')).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=logs[0],lineterminator='\n')
        w.writeheader()
        w.writerows(logs)


if __name__=='__main__':
    main()
