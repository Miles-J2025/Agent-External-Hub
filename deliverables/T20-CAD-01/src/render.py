"""Render the saved file in an independent background process."""

import bpy, sys, argparse
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--views", default="1")
ap.add_argument("--width", default=1920, type=int)
ap.add_argument("--samples", default=24, type=int)
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--prefix", default="T20")
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
args.out.mkdir(parents=True, exist_ok=True)
s = bpy.context.scene
s.render.resolution_percentage = 100
s.render.resolution_x = args.width
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = args.samples
s.cycles.use_denoising = True
s.render.threads_mode = "FIXED"
s.render.threads = 3
s.render.use_persistent_data = False


def show(i):
    frame = {5: 24, 8: 119, 11: 164, 16: 119, 17: 24}.get(i, 1)
    s.objects["B.Case"].delta_location = (0, 0, 119 if i == 8 else 0)
    s.objects["F.Cowl"].delta_location = (0, 0, 0)
    s.objects["B.Case"].delta_rotation_euler.y = 0
    if i == 16:
        s.objects["F.Cowl"].delta_location.x = 103.0
        s.objects["B.Case"].delta_location = (-103, 0, 119.0)
        s.objects["B.Case"].delta_rotation_euler.y = 3.14159265
    for o in s.objects:
        if "layout_center_xy_mm" in o:
            o.delta_location = (0, 0, 0)
    s.frame_set(frame)
    # Detach the folded view without modifying the source asset.
    for c in bpy.data.collections:
        if c.name.startswith("9"):
            continue
        c.hide_render = (
            c.name.startswith("27")
            or (i in (7, 13) and c.name.startswith(("2", "46", "47", "48", "49", "51")))
            or (
                i == 8
                and (
                    not c.name.startswith(("2", "46", "47", "48", "49", "52"))
                    or c.name.startswith(("21", "24", "25"))
                )
            )
            or (i in (9, 10) and not c.name.startswith("4"))
            or (i == 15 and c.name.startswith("24"))
            or (i == 16 and c.name.startswith(("21", "24", "25")))
            or (i == 18 and not c.name.startswith(("41", "42")))
        )
    for o in s.objects:
        if "layout_center_xy_mm" not in o:
            continue
        mat = o.matrix_world.copy()
        if i in (9, 10):
            u, v = o["layout_center_xy_mm"]
            x, y, z = mat.translation
            o.delta_location = (u - x, v - y, -z)
    bpy.context.view_layer.update()
    paper = s.objects.get("Studio • paper")
    if paper is not None:
        z = {
            1: -55.69,
            2: -56.0,
            3: 40.8,
            4: 40.8,
            6: -56,
            7: 39.0,
            8: -56,
            9: 8.0,
            10: -8.5,
            12: -56,
            13: 39.0,
            15: 40.8,
            16: 56.0,
            17: -55.69,
            18: -9.0,
        }.get(i)
        paper.hide_render = z is None
        if z is not None:
            paper.location.z = z
            paper.rotation_euler.y = 3.14159265 if z > 0 else 0.0
    s.camera = next(o for o in s.objects if o.type == "CAMERA" and o.name.startswith(f"{i:02} "))
    s.render.resolution_y = round(
        args.width
        * {
            1: 0.83,
            2: 0.86,
            3: 0.83,
            4: 0.86,
            5: 0.68,
            6: 0.59,
            7: 0.78,
            8: 0.77,
            9: 0.79,
            10: 0.79,
            11: 0.64,
            12: 0.77,
            13: 0.78,
            14: 1.0,
            15: 0.77,
            16: 0.48,
            17: 0.88,
            18: 0.96,
        }.get(i, 0.83)
    )
    s.render.filepath = str(args.out.resolve() / f"{args.prefix}-{i:02}.png")
    print("T20 view", i, s.camera.name, flush=True)
    bpy.ops.render.render(write_still=True)


for index in args.views.split(","):
    show(int(index))
