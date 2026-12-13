"""Run the offline mechanical checks and optional PlatformIO builds in this tree."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parent


def invoke(*argv):
    print('RUN',*argv,flush=True)
    subprocess.run(list(argv),cwd=root,check=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--slicer',default=os.environ.get('PRUSA_SLICER','prusa-slicer'))
    parser.add_argument('--firmware',action='store_true')
    parser.add_argument('--variants',action='store_true')
    args=parser.parse_args()
    if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):
        raise RuntimeError('Do not disable assertions')
    os.environ.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1')
    for task in [
        ['cad/build.py'],['validation/fit.py'],['validation/walls.py'],
        ['validation/slice.py','--slicer',args.slicer],
        ['validation/loads.py','--step','2'],['validation/trim.py'],
        ['validation/margins.py'],['validation/sweep.py','--step','1'],
        ['validation/wires.py','--step','2'],['assembly/viewer.py'],
        ['assembly/motion.py'],['electronics/diagnose.py']]:
        invoke(sys.executable,'-u',*task)
    if args.variants: invoke(sys.executable,'validation/variants.py')
    if args.firmware: invoke('pio','run','-d','electronics/bench','-j','2')
    print('Finished. Compare build/ with validation/. No hardware used.')


if __name__=='__main__':
    main()
