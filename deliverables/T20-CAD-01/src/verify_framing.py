"""Check that the orthographic service camera covers the entire linked model."""

import bpy, argparse, sys, json
from mathutils import Vector
from pathlib import Path


def coverage(sc):
    bpy.context.window.scene = sc
    camera = sc.camera
    ratio = sc.render.resolution_y / sc.render.resolution_x
    clips = []
    margins = []
    records = {}
    for t in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(t)
        bpy.context.view_layer.update()
        inv = camera.matrix_world.inverted()
        scale = camera.data.ortho_scale
        bounds = [1.0, 1.0, 1.0, 1.0]
        for o in sc.objects:
            if o.hide_render or o.type not in {"MESH", "CURVE", "FONT"}:
                continue
            mat = inv @ o.matrix_world
            for x in o.bound_box:
                u, v, d = mat @ Vector(x)
                u = u / scale + 0.5
                v = v / (scale * ratio) + 0.5
                bounds[0] = min(bounds[0], u)
                bounds[1] = min(bounds[1], 1 - u)
                bounds[2] = min(bounds[2], v)
                bounds[3] = min(bounds[3], 1 - v)
                if not camera.data.clip_start < -d < camera.data.clip_end:
                    clips.append([t, o.name])
        margins.append(min(bounds))
        if t in (1, 24, 48, 72, 94, 119, 164, 168) or min(bounds) < 0.025:
            records[t] = [round(v, 4) for v in bounds]
    return dict(
        scene=sc.name,
        frames=len(margins),
        minimum_fraction=round(min(margins), 5),
        minimum_at=margins.index(min(margins)) + sc.frame_start,
        depth_clips=clips,
        margins_left_right_bottom_top=records,
        method="Visible object bounding boxes in orthographic camera space. Normalised to image dimensions.",
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    dst = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :]).out
    dst.parent.mkdir(parents=True, exist_ok=True)
    result = coverage(bpy.data.scenes["04 | Motion • teardown"])
    dst.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")
    print(
        "Motion camera minimum fractional margin", result["minimum_fraction"], "frame", result["minimum_at"]
    )
    if result["frames"] != 168 or result["minimum_fraction"] < 0.025 or result["depth_clips"]:
        raise RuntimeError("Check camera framing")
