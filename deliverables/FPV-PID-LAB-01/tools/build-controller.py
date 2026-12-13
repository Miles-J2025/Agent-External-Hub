"""Build the real Betaflight control objects from local, pinned sources.
Python 3.10+ and WASI SDK 25. No downloads or writes into the upstream source.
"""
import argparse
import base64
import concurrent.futures
import hashlib
from pathlib import Path
import subprocess
import os
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BF = "77d01ba3b76a22909d5f09cb0628820141f95eaa"
UNITS = """
sensors/gyro sensors/gyro_init sensors/boardalignment config/simplified_tuning
fc/rc fc/rc_controls fc/rc_modes fc/controlrate_profile fc/runtime_config
flight/pid flight/pid_init flight/mixer flight/mixer_init flight/dyn_notch_filter
flight/rpm_filter common/maths common/filter common/sdft common/bitarray
pg/rx pg/motor pg/dyn_notch pg/rpm_filter config/feature build/debug
""".split()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("betaflight", type=Path, help="clean tag 4.5.1 or source pack")
    p.add_argument("sdk", type=Path, help="extracted wasi-sdk-25 directory")
    p.add_argument("--jobs", default=3, type=int)
    p.add_argument("--out", type=Path, default=ROOT / "app/controller.js")
    p.add_argument("--source-dir", type=Path, help="new folder for redistributable BF compilation inputs")
    args = p.parse_args()
    src, sdk = args.betaflight.resolve(), args.sdk.resolve()
    if (src / ".git").exists():
        head = subprocess.check_output(["git", "-C", src, "rev-parse", "HEAD"],text=True).strip()
        if head != BF or subprocess.call(["git","-C",src,"diff","--quiet","HEAD","--","src/main"]):
            raise SystemExit("Expected pristine Betaflight " + BF)
    elif (src / "REVISION").read_text().strip() != BF:
        raise SystemExit("Source pack has the wrong revision")
    cc = sdk / "bin" / ("clang.exe" if os.name == "nt" else "clang")
    controller = ROOT / "controller"
    inc = src / "src/main"
    flags = ["-std=gnu17","-O2","-ffp-contract=off","-fno-fast-math","-fvisibility=hidden",
             "-DSIMULATOR_BUILD","-I",inc/"target/SITL","-I",inc,
             "-include",controller/"single_thread.h"]
    files = [inc / (unit + ".c") for unit in UNITS] + [controller/"bf_stubs.c",controller/"lab.c"]
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        def build(pair):
            i, source = pair
            obj = work / f"unit{i}.o"
            subprocess.run([cc,*flags,"-MMD","-MF",obj.with_suffix(".d"),"-c",source,"-o",obj],check=True)
            return obj
        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            objects = list(pool.map(build,enumerate(files)))
        dest = work / "controller.wasm"
        subprocess.run([cc,*objects,"-mexec-model=reactor","-Wl,--strip-all","-Wl,--export-memory",
                        "-Wl,--initial-memory=1048576","-Wl,--max-memory=1048576","-o",dest],check=True)
        data = dest.read_bytes()
        if args.source_dir:
            pack = args.source_dir.resolve()
            pack.mkdir(exist_ok=False,parents=True)
            deps = set()
            for d in work.glob("*.d"):
                line = d.read_text(encoding="utf8").replace("\\\n"," ").replace("\\ ","\x1f")
                for item in line.split(": ",1)[1].split(" "):
                    if not item.strip():
                        continue
                    path = Path(item.strip().replace("\x1f"," ")).resolve()
                    if path.is_relative_to(src):
                        deps.add(path)
            assert all(p in deps for p in files if p.is_relative_to(src))
            for path in sorted(deps | {src / "LICENSE",src / "DEFAULT_LICENSE.md"}):
                target = pack / path.relative_to(src)
                target.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(path,target)
            (pack / "REVISION").write_text(BF+"\n",encoding="ascii")
            print("Betaflight sources and headers",len(deps))
    print("Betaflight",BF,"WASM bytes",len(data),"SHA-256",hashlib.sha256(data).hexdigest())
    with args.out.open("w",encoding="ascii",newline="\n") as f:
        f.write("// GPL-3.0-or-later | Betaflight 4.5.1 + FPV-PID-LAB-01. See COPYING and SOURCES.md.\n")
        f.write("// Generated with tools/build-controller.py and WASI SDK 25\n")
        f.write('globalThis.BF451 = "' + base64.b64encode(data).decode("ascii") + '";\n')

if __name__ == "__main__":
    main()
