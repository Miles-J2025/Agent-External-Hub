"""Non-destructive inspection poses, using ordinary location and rotation keys."""

from core import BOARDS, JOINTS, PARTS, Quaternion, REST, ROLES, ROOTS, ROUTES, S, V, radians

# The board sheet is a temporary render pose. Each board moves as one object.
ATLAS = {
    "1.Main": (-67, 25),
    "2.IO": (1, 41),
    "3.Panel": (0, -33),
    "4.Encoder": (66, -33),
    "5.Menu": (-70, -32),
    "6.RF": (66, 41),
    "7.Ext": (66, 13),
    "8.Left": (-14, 11),
    "9.Right": (25, 11),
}
SEPARATE = {
    "B.Case": (0, 0, -258),
    "P • quick panel": (0, -30, 102),
    "H • instruments": (-12, 4, 85),
    "E • menu": (19, -15, 69),
    "GL • cassette": (-26, 79, -139),
    "GR • cassette": (18, 18, -96),
    "T • crown": (0, 44, 5),
    "B36 • slide cover": (0, -29, -153),
    "B41 • cradle": (0, -19, -78),
    "Cell -1": (0, -10, -29),
    "Cell +1": (0, 10, -29),
    "B15 | heat spreader": (0, 7, -55),
    "B10 • handle": (0, 54, -89),
    "B50 | accessory dock": (0, -11, -38),
    "B02 | shell fasteners": (0, 0, -6.65),
    "H40 • sounder": (-21, -53, -108),
}
PCB_LIFT = {
    1: (-5, -47, -180),
    2: (0, 59, -187),
    3: (0, 0, -22),
    4: (-4, -51, -118),
    5: (-16, -23, -144),
    6: (0, 53, 43),
    7: (0, 28, 45),
    8: (-10, 50, 55),
    9: (15, 50, 47),
}


def keyloc(o, frame, value):
    o.location = value
    o.keyframe_insert(data_path="location", frame=frame, group="Service path")


def animate(root):
    s = S
    s.frame_start = 1
    s.frame_end = 168
    s.frame_preview_end = 168
    for n, name in [
        (1, "01 • Assembled"),
        (24, "02 • Controls"),
        (48, "03 • Neutral"),
        (72, "04 • Cover"),
        (94, "05 • Cradle"),
        (119, "06 • Open"),
        (164, "07 • Exploded"),
    ]:
        s.timeline_markers.new(name, frame=n)
    for name, (axis, val, bounds) in JOINTS.items():
        o = ROOTS[name]
        mat = REST[name]
        for t, v in [(1, 0), (24, val), (48, 0), (168, 0)]:
            if axis.startswith("T"):
                d = mat.translation.copy()
                d["XYZ".index(axis[-1])] += v
                o.location = d
                o.keyframe_insert(data_path="location", frame=t, group="Press")
            else:
                o.rotation_euler = (
                    mat.to_quaternion()
                    @ Quaternion(
                        V(("XYZ".index(axis) == 0, "XYZ".index(axis) == 1, "XYZ".index(axis) == 2)),
                        radians(v),
                    )
                ).to_euler()
                o.keyframe_insert(data_path="rotation_euler", frame=t, group="Travel")
    for key, brd in BOARDS.items():
        d = PCB_LIFT[int(key[0])]
        SEPARATE[brd.g.name] = d
        SEPARATE[key + " | hardware"] = tuple(V(d) + V((0, 0, 10 if int(key[0]) > 5 else -10)))
        brd.g["layout_center_xy_mm"] = ATLAS[key]
    for name, d in ROUTES.items():
        o = ROOTS[name]
        v = REST[name].translation
        delta = V(SEPARATE.get(name, d))
        o["separation_mm"] = list(delta)
        keyloc(o, 1, v)
        if name == "B36 • slide cover":
            keyloc(o, 48, v)
            keyloc(o, 55, v + V((0, 0, -6.5)))
            keyloc(o, 72, v + V((0, -18, -42)))
            keyloc(o, 118, v + V((0, -18, -69)))
        elif name == "B41 • cradle":
            keyloc(o, 72, v)
            keyloc(o, 94, v + V((0, 0, -33)))
            keyloc(o, 118, v + V((0, -4, -33)))
        elif name in ("B.R | grip", "B.L | grip"):
            keyloc(o, 62, v)
            keyloc(o, 70, v + V((0, 0, -6)))
            keyloc(o, 84, v + delta * 0.82)
        elif name == "B02 | shell fasteners":
            keyloc(o, 84, v)
            keyloc(o, 96, v + delta)
        elif name == "B.Case":
            keyloc(o, 97, v)
            keyloc(o, 119, v + V((0, 0, -119)))
        elif name.startswith("B13.Anchor"):
            keyloc(o, 120, v)
            keyloc(o, 128, v + delta)
        elif name == "B10 • handle":
            keyloc(o, 129, v)
            keyloc(o, 144, v + V((0, 0, -52)))
        elif name == "B15 | heat spreader":
            keyloc(o, 145, v)
            keyloc(o, 157, v + V((0, 0, -42)))
        elif name.startswith("Cell "):
            keyloc(o, 120, v)
            keyloc(o, 147, v + V((0, 0, -26)))
        elif name == "T • crown":
            keyloc(o, 120, v)
            keyloc(o, 130, v + V((0, 19, 0)))
        elif name == "H40 • sounder":
            keyloc(o, 120, v)
            keyloc(o, 126, v + V((0, 0, -36)))
            keyloc(o, 137, v + V((0, -48, -73)))
        elif name == "H00 | OLED cartridge":
            keyloc(o, 147, v)
            keyloc(o, 157, v + V((0, 0, -38)))
        else:
            t = 120
            if name.startswith(("GL •", "GR •", "5.Menu", "PCB.5.", "2.IO", "PCB.2.")):
                t = 131
            if name.startswith(("1.Main", "PCB.1.")):
                t = 137
            if name.startswith(
                ("PCB.6.", "PCB.7.", "PCB.8.", "PCB.9.", "6.RF", "7.Ext", "8.Left", "9.Right")
            ):
                keyloc(o, 120, v)
                keyloc(o, 142, v + V((0, 0, delta.z)))
            else:
                keyloc(o, t, v)
                normal = V((0, 0, delta.z)) if abs(delta.z) > 10 else delta
                # The cassette must clear the trim plunger before lateral motion.
                keyloc(o, max(t + 9, 139), v + normal * 0.65)
                if name.startswith("GL •"):
                    keyloc(o, 146, v + V((-12.6, 21, -112)))
        keyloc(o, 164, v + delta)
        keyloc(o, 168, v + delta)
    # Unplug leads before the housings travel. The flexible looms do not stretch.
    for o in PARTS.values():
        if not o.name.startswith("W."):
            continue
        if o.type == "EMPTY":
            continue
        cutoff = 72 if o.name.startswith("W.Battery") else 97 if ROLES[o.name].startswith("51") else 120
        for frame, hidden in [(1, False), (cutoff - 1, False), (cutoff, True)]:
            o.hide_render = hidden
            o.hide_viewport = hidden
            for prop in ("hide_render", "hide_viewport"):
                o.keyframe_insert(data_path=prop, frame=frame, group="Unplug")
    root["pose_frames"] = (
        "1 assembled | 24 test | 48 neutral | 72 cover | 94 cradle | 119 open | 164 diagram"
    )
    root["scope"] = "Visual reconstruction from June 2023 video. Estimated mm. Not manufacturing CAD."
    root["coordinates"] = "+X pilot right | +Y antenna | +Z toward pilot"
    root["license"] = "MIT for original model and code. Trademarks excluded."
    root["basis"] = "U = AVIC621 BV1cN411C7Tm | D = AVIC621 BV1cX4y1t7FB | R1 = BV1uj411L7kU"
    s.frame_set(1)
