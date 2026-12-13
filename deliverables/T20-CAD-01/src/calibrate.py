"""Optical landmarks read by hand in the source frames. No images required.

Apparent offsets are 2D projection residuals after a common nominal width.
They are not physical error tolerances or independent metrology.
"""

import argparse, math, sys, json
from pathlib import Path
import bpy

# Frame anchor (horizontal centre, vertical datum, apparent width, X sign).
# A reverse view has -X to the right. Do not use tilted stick tips as pivots.
FRAMES = [
    (
        "U1",
        682,
        (380.5, 246.6, 324, 1),
        [
            ("GL.X | fore aft", 288, 225),
            ("GR.X | fore aft", 471, 225),
            ("H02.Emissive glass", 382, 189),
            ("H20.Power", 382, 255),
            ("H10.trim", 338, 167),
            ("H11.trim", 426, 167),
            ("H12.trim", 360, 239),
            ("H13.trim", 406, 239),
            ("P.L.S1", 358, 289),
            ("P.R.S2", 406, 289),
            ("P.K1.FBWA", 310, 309),
            ("P.K4.LAND", 453, 309),
            ("P.K3.AUTO", 310, 341),
            ("P.K6.QRTL", 453, 341),
            ("E10.Navigation wheel", 488, 324),
            ("T29 | fold", 380, 78),
        ],
    ),
    (
        "D4",
        302,
        (317, 274, 508, -1),
        [
            ("1.Main.001 MCU | LQFP144", 320, 214),
            ("1.Main.005 storage envelope", 320, 273),
            ("4.Encoder.cell", 142, 349),
            ("E10.Navigation wheel", 154, 386),
            ("H40 • sounder", 496, 344),
            ("3.Panel.s0", 316, 339),
            ("3.Panel.s1", 386, 406),
            ("3.Panel.s2", 245, 404),
            ("2.IO.s0", 393, 118),
            ("2.IO.s1", 242, 119),
        ],
    ),
    (
        "U3",
        554,
        (460.3, 186.5, 312, -1),
        [
            ("B16.Extrusion", 464, 121),
            ("B51.Dock", 464, 178),
            ("B37.Lid", 461, 250),
            ("B18.Boss 6", 467, 133),
            ("B18.Boss 7", 467, 153),
        ],
    ),
]


def sample():
    sc = bpy.context.scene
    sc.frame_set(1)
    bpy.context.view_layer.update()
    results = []
    for source, time, (cx, cy, width, sign), features in FRAMES:
        residuals = []
        k = 185.0 / width
        for name, x, y in features:
            X, Y, Z = sc.objects[name].matrix_world.translation
            dx = X - sign * (x - cx) * k
            dy = Y - (cy - y) * k
            residuals.append(
                {
                    "object": name,
                    "px": [x, y],
                    "model_xy_mm": [round(X, 3), round(Y, 3)],
                    "planar_offset_mm": round(math.hypot(dx, dy), 3),
                }
            )
        errors = [row["planar_offset_mm"] for row in residuals]
        results.append(
            {
                "frame": source,
                "seconds": time,
                "frame_px": [852, 480],
                "datum_px": [cx, cy],
                "shell_px": width,
                "x_sign": sign,
                "features": residuals,
                "max_mm": max(errors),
                "rms_mm": round(math.sqrt(sum(d * d for d in errors) / len(errors)), 3),
            }
        )
    return {
        "basis_mm": 185,
        "scope": "Apparent offsets to hand-picked points. No lens, depth, tilt or perspective correction. No manufacturing accuracy claim.",
        "views": results,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    a.out.parent.mkdir(exist_ok=True, parents=True)
    result = sample()
    a.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")
    for r in result["views"]:
        print(r["frame"], r["rms_mm"], max(r["features"], key=lambda f: f["planar_offset_mm"]))
