"""Package the original Cycles PNGs. Pass --project to render all angles.

No image conversion: discard private text and EXIF blocks while checking PNG
chunk CRCs and requiring binary identity of all compressed image streams.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import zipfile
import zlib

VIEWS = [
    [1, 2560, 28, "整机"],
    [11, 2880, 20, "拆解全景"],
    [16, 2880, 20, "双壳展开"],
    [9, 2400, 20, "九板主控侧"],
    [10, 2400, 20, "九板显示侧"],
    [13, 2240, 24, "主控与线束"],
    [18, 2048, 20, "主板显示侧"],
    [7, 2240, 20, "前壳内装"],
    [8, 2048, 20, "后壳内装"],
    [2, 2048, 18, "正视"],
    [3, 2240, 22, "提手与散热片"],
    [4, 2048, 18, "后视"],
    [5, 2048, 20, "肩部与顶盖"],
    [6, 2048, 22, "控制面板"],
    [12, 2048, 22, "摇杆机构"],
    [14, 1728, 18, "右视"],
    [15, 2048, 20, "电池托架"],
    [17, 2048, 18, "操作姿态"],
]
HERE = Path(__file__).resolve().parent
SIGNATURE = b"\x89PNG\r\n\x1a\n"
KEEP = {b"IHDR", b"IDAT", b"IEND", b"pHYs", b"sRGB", b"gAMA", b"cHRM", b"cICP", b"oFFs", b"sBIT"}
DROP = {b"tEXt", b"iTXt", b"zTXt", b"eXIf", b"tIME"}


def chunks(data):
    if not data.startswith(SIGNATURE):
        raise ValueError("PNG signature")
    i = 8
    while i < len(data):
        n, tag = struct.unpack_from(">I4s", data, i)
        end = i + n + 12
        if (
            end > len(data)
            or zlib.crc32(data[i + 4 : end - 4]) != struct.unpack_from(">I", data, end - 4)[0]
        ):
            raise ValueError("Bad CRC or incomplete PNG")
        yield tag, data[i:end]
        i = end
        if tag == b"IEND":
            if i != len(data):
                raise ValueError("Unexpected PNG suffix")
            return
    raise ValueError("No IEND")


def strip(data):
    parts = list(chunks(data))
    if parts[0][0] != b"IHDR":
        raise ValueError("No image header")
    w, h, depth, color = struct.unpack_from(">IIBB", parts[0][1], 8)
    if depth != 8 or color != 2:
        raise ValueError("Expect RGB8 from Cycles")
    if any(tag not in KEEP | DROP for tag, _ in parts):
        raise ValueError("Review unexpected metadata")
    safe = SIGNATURE + b"".join(c for tag, c in parts if tag in KEEP)

    def pixels(items):
        return b"".join(c[8:-4] for tag, c in items if tag == b"IDAT")

    stream = pixels(parts)
    if not stream or stream != pixels(chunks(safe)):
        raise ValueError("Image payload changed")
    if len(zlib.decompress(stream)) != h * (1 + 3 * w):
        raise ValueError("Wrong scanline count")
    return safe, w, h


def render(blender, project, images):
    images.mkdir(exist_ok=True, parents=True)
    for i, width, samples, _ in VIEWS:
        subprocess.run(
            [
                blender,
                "-b",
                "-t",
                "3",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "7",
                str(project),
                "-P",
                str(HERE / "render.py"),
                "--",
                "--views",
                str(i),
                "--width",
                str(width),
                "--samples",
                str(samples),
                "--out",
                str(images),
            ],
            check=True,
        )


def pack(images, dest, index):
    dest.mkdir(exist_ok=True, parents=True)
    index.parent.mkdir(exist_ok=True, parents=True)
    records = []
    readme = [
        "Jumper T20 · 2023 年 6 月样机 · T20-CAD-01 v1.0.0",
        "",
        "下列图像由 Blender Cycles 从独立重建工程渲染，按 100% 查看。",
        "封面 01 单独提供。装配参考为 RcBoy 早期单天线绿板机。",
        "板形、器件和运动按公开影像估算。未知面留空或使用可替换的占位件。",
        "机械位置与电气功能均未经实物验证。商标权利归各权利人。",
        "https://github.com/Miles-J2025/Agent-External-Hub/issues/5",
        "",
    ]
    with zipfile.ZipFile(dest / "T20-previews.zip", "w", compression=zipfile.ZIP_STORED) as archive:
        for i, width, samples, label in sorted(VIEWS):
            image, w, h = strip((images / f"T20-{i:02}.png").read_bytes())
            if w != width:
                raise ValueError(f"Unexpected width for view {i}")
            filename = "T20-hero.png" if i == 1 else f"{i:02}_{label}.png"
            records.append(
                dict(
                    view=i,
                    name=filename,
                    width=w,
                    height=h,
                    max_samples=samples,
                    bytes=len(image),
                    sha256=hashlib.sha256(image).hexdigest(),
                )
            )
            if i == 1:
                (dest / filename).write_bytes(image)
            else:
                archive.writestr(filename, image)
                readme.append(f"{i:02}  {label}  {w} × {h}")
        archive.writestr("图组说明.txt", "\n".join(readme) + "\n")
        archive.writestr("LICENSE", (HERE.parent / "LICENSE").read_bytes())
    if len(set(r["sha256"] for r in records)) != len(records):
        raise ValueError("Duplicate preview")
    index.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--index", required=True, type=Path)
    ap.add_argument("--project", type=Path, help="Render all angles first, replacing files in --images")
    ap.add_argument("--blender", default="blender")
    args = ap.parse_args()
    if args.project:
        render(args.blender, args.project, args.images)
    pack(args.images, args.out, args.index)
