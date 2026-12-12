"""Exercise PrusaSlicer CLI; keep toolpaths local, archive only test records."""
import argparse
import csv
import re
import subprocess
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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
    length = float(field('filament used [mm]'))
    assert moves > 10 and layers > 0 and length > 0
    return dict(part=mesh.stem,slicer=data.splitlines()[0].split(' on ')[0].lstrip('; '),
                exit=result.returncode,support='auto' if support else 'off',layers=layers,
                extrude_moves=moves,filament_mm=length,filament_g=field('filament used [g]'),
                time_est=field('estimated printing time (normal mode)'),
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
        with (ROOT/'print/parts.csv').open(encoding='utf8') as fin:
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
