"""Small mechanical details traced in D3, D4, S1 and the R1 service footage."""

from core import (
    BOARDS,
    PARTS,
    ROOTS,
    V,
    add_ring,
    box,
    cos,
    cyl,
    group,
    hypot,
    line,
    mesh,
    plate,
    radians,
    rect,
    ring,
    screw,
    sheet,
    sin,
)
from pcb import Cluster


def display_tail(f):
    o = group(
        "W.OLED",
        (0, 20.24, 9.28),
        f,
        "50  Looms | front",
        "B",
        "R1",
        note="Short folded tail and separate black display tray. Hidden bend radii estimated.",
    )
    points = [
        (19.62, 8.95),
        (18.46, 8.93),
        (17.53, 9.02),
        (16.81, 9.38),
        (16.46, 10.28),
        (16.51, 11.45),
        (16.87, 12.04),
        (17.31, 12.5),
        (18.03, 12.71),
        (20.19, 12.85),
        (23.57, 13.13),
        (25.23, 13.84),
        (26.19, 14.38),
    ]
    vs = []
    fs = []
    for i, (y, z) in enumerate(points):
        a, b = V(points[min(i + 1, len(points) - 1)]) - V(points[max(0, i - 1)])
        r = hypot(a, b)
        for x, t in [(-4, -1), (4, -1), (4, 1), (-4, 1)]:
            vs.append((x, y - 0.076 * b * t / r, z + 0.076 * a * t / r))
        if i:
            add_ring(fs, (i - 1) * 4, i * 4, 4)
    fs.extend([(0, 1, 2, 3), tuple(range(len(vs) - 4, len(vs)))])
    mesh("W.OLED | amber flex", o, vs, fs, "Polyimide", smooth=True, repair=True, sharp=41)
    plate("W.OLED | insulator", o, (0, 23.97, 13.43), 8.31, 4.35, 0.23, 0.3, "Gate", 0.051)
    for j in range(2):
        box(
            f"W.OLED | fold edge {j}",
            o,
            ((j - 0.5) * 7.54, 19.5, 12.89),
            (0.23, 3.69, 0.11),
            "Brass",
            0.021,
        )
    a = group("H50 | display tray", (0, 33.65, 12), ROOTS["H00 | OLED cartridge"], grade="B", evidence="R1")
    sheet(
        "H51.Cradle",
        a,
        rect(0, 33.68, 36.07, 21.6, 1.14),
        [rect(0, 39.85, 10.62, 3.67, 0.61), rect(0, 25.71, 9.66, 3.79, 0.53)],
        13.91,
        13.1,
        "Graphite",
        0.12,
    )
    for i in (-1, 1):
        box(f"H52.Ear {i:+}", a, (i * 15.9, 25.0, 12.63), (1.11, 3.47, 1.61), "Gate", 0.22)
        cyl(f"H53.Standoff {i:+}", a, (i * 16.28, 43.0, 10.65), 0.85, 4.98, "Gate")


def looms(f, b):
    # Crimp housings at the visible wire ends. Widths estimated from pitch.
    def plug(g, name, p, n, turn=0):
        x, y, z = p
        w = 1.18 * n + 1.09
        c = Cluster()
        a = radians(turn)

        def add(u, v, t, d, mat):
            c.block((x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a), z + t), d, mat, a)

        add(0, 0, 0.36, (w, 2.48, 1.47), "Ceramic")
        add(0, 1.18, 0.1, (w * 0.62, 0.65, 0.61), "POM")
        for t in (-1, 1):
            add(t * (w / 2 - 0.27), 0, -0.51, (0.52, 2.46, 0.35), "Socket")
        for i in range(n):
            u = (i - (n - 1) / 2) * 1.13
            add(u, 0.73, -0.439, (0.61, 0.51, 0.22), "Screw")
        c.make(name, g, p, 0.064)

    for s in (-1, 1):
        k = "L" if s < 0 else "R"
        plug(ROOTS["W." + k + " gimbal"], "W." + k + " | receiver", (s * 18, 5.35, 2.12), 4, 90)
        plug(ROOTS["W." + k + " front switch"], "W." + k + " | switch", (s * 26.52, 42.81, 2.05), 3, 45 * s)
        plug(ROOTS["W." + k + " top switch"], "W." + k + " | toggle", (s * 20.3, 46.8, 2.05), 5)
    a = ROOTS["W.RTC"]
    plug(a, "W.RTC | base", (56.87, -19.32, 4.71), 4)
    plug(a, "W.RTC | head", (14.53, -7.45, 2.21), 4)
    a = ROOTS["W.Menu"]
    plug(a, "W.Menu | base", (-66.8, -46.12, 3.84), 4)
    plug(a, "W.Menu | head", (-14.53, -7.45, 2.21), 4)
    plug(ROOTS["W.Sounder"], "W.Sounder | head", (-17.9, 15.1, 2.28), 2, 90)
    for n, x, y, z, k in [
        ("RF", -4.9, 37.12, -5.92, 5),
        ("Expansion", 7.08, 37.12, -5.92, 5),
        ("Auxiliary", -8.94, 49.81, -5.92, 2),
    ]:
        plug(ROOTS["W." + n], "W." + n + " | head", (x, y, z), k)
    for i in (-1, 1):
        cyl(
            f"W.Sounder lug {i:+}",
            ROOTS["W.Sounder"],
            (-57.5, -26.7 + i * 1.19, -8.55),
            0.85,
            1.72,
            "Pad",
            0.13,
            16,
        )
    for i in (-1, 1):
        line(
            f"W.Tie {i:+}",
            ROOTS["W.RTC"] if i > 0 else ROOTS["W.Menu"],
            [
                (i * 35.07, -16.1 if i < 0 else -9.85, -0.63),
                (i * 35.16, -18.15 if i < 0 else -11.98, -2.57),
                (i * 35.49, -20.14 if i < 0 else -13.93, -0.61),
            ],
            0.33,
            "Gate",
        )
    # The unplugged case-side ends shown in D3. Only visible at the service pose.
    cases = [
        ("RF", (9.26, 21.03, -17.93), (-4.3, 33.2, -5.22), 5),
        ("Aux", (19.03, 4.88, -14.47), (29.7, 27.17, -7.52), 2),
        ("Ext", (-7.28, 3.59, -14.56), (-23.45, 22.27, -8.3), 5),
    ]
    for s in (-1, 1):
        cases.append(("L" if s < 0 else "R", (s * 55.16, 45.25, -7.22), (s * 40.42, 23.85, -8.28), 4))
    for name, pt, end, count in cases:
        g = group(
            "Open." + name,
            pt,
            b,
            "52  Service | loose ends",
            "B",
            "D3",
            note="Alternative unplugged display pose.",
        )
        for k in range(count):
            off = V(((k - (count - 1) / 2) * 0.79, 0, 0))
            halfway = V(pt) * 0.5 + V(end) * 0.5 + V((2.71, -2.4, 2.06))
            line(f"Open.{name}.wire{k}", g, [V(pt) + off, halfway + off, V(end) + off], 0.32, "PVC", res=7)
        plug(g, f"Open.{name}.plug", end, count)
        plate(
            f"Open.{name}.socket",
            g,
            V(pt) + V((0, 0, 0.78)),
            1.24 * count + 1.0,
            2.92,
            1.30,
            0.24,
            "Ceramic",
        )
    for obj in PARTS.values():
        if obj.name.startswith("Open."):
            for frame, hidden in [(1, True), (101, True), (102, False), (119, False), (120, True)]:
                obj.hide_render = hidden
                obj.hide_viewport = hidden
                obj.keyframe_insert(data_path="hide_render", frame=frame, group="Service display")
                obj.keyframe_insert(data_path="hide_viewport", frame=frame, group="Service display")


def case_details(b):
    g = group("B70 | moulded rails", (0, 28, -24), b, "20  Shell | rear", "B", "D2 D3 R1")
    # Recess behind the RF card, surrounded by a rounded skirt.
    sheet(
        "B71.RF frame",
        g,
        rect(0, 31.33, 55.92, 41.94, 4.12, 10),
        [rect(0, 31.56, 45.63, 28.06, 3.06, 10)],
        -23.83,
        -26.97,
        "Edge",
        0.34,
        smooth=True,
    )
    for s in (-1, 1):
        box(f"B72.Stop {s:+}", g, (s * 23.72, 31.5, -22.47), (1.48, 15.48, 3.07), "Graphite", 0.24)
        ring(f"B73.Mount {s:+}", g, (s * 18.72, 48.6, -22.74), 2.05, 0.87, 2.55, "Graphite", 0.1)
        screw(f"B74.Screw {s:+}", g, (s * 18.72, 48.6, -21.38), 1.46, mat="Screw", length=3.5)
        ring(f"B75.Seat {s:+}", g, (s * 56.21, -21.55, -28.44), 6.42, 5.72, 5.48, "Edge", 0.18, 48)
        for j in (-1, 1):
            ring(
                f"B76.Pin {s:+}.{j:+}",
                g,
                (s * (56.21 + j * 6.51), -21.55, -28.44),
                1.03,
                0.49,
                5.48,
                "Edge",
                0.12,
                20,
            )
        for j in range(6):
            box(
                f"B77.Key rib {s:+}.{j}",
                g,
                (s * 87.4, 32.0 - j * 12.0, -9.36),
                (3.98, 1.0, 17.42),
                "Marine ABS",
                0.15,
            )
        for j in range(3):
            box(
                f"B78.Well web {s:+}.{j}",
                g,
                (s * (5.4 + 10.17 * j), -56.92, -0.66),
                (1.52, 6.09, 0.98),
                "Edge",
                0.14,
            )
        for j in range(2):
            plate(
                f"B79.Clips {s:+}.{j}",
                g,
                (s * 18.41, -10.44 - j * 47.85, -0.72),
                9.92,
                1.28,
                0.83,
                0.54,
                "Edge",
                0.13,
            )
    return g


def board_finish():
    """Selected optical features only. The relief curves are short, open fragments
    visible in U/D and R1. They deliberately stop short of electrical terminals.
    """

    def fragment(b, tag, side, points, n=1, pitch=0.38, width=0.093, dir=(0, 1)):
        g = group(
            b.p + ".mask | " + tag,
            b.center,
            b.g,
            grade="B",
            evidence="R1 D4 S1 S2",
            note="Visible relief envelope only. Not a net or artwork for fabrication.",
        )
        for k in range(n):
            line(
                b.p + ".relief " + tag + str(k),
                g,
                [
                    (x + dir[0] * pitch * k, y + dir[1] * pitch * k, b.z + side * (b.h / 2 + 0.042))
                    for x, y in points
                ],
                width,
                "Mask relief",
                False,
                section=1,
            )

    def annuli(b, side, points):
        g = group(
            b.p + f".marks {side:+}",
            b.center,
            b.g,
            grade="B",
            evidence="D4 R1 S2",
            note="Visible circular marks only. No functional via assignment.",
        )
        for j, (x, y, r) in enumerate(points):
            pos = (x, y, b.z + side * (b.h / 2 + 0.018))
            cyl(f"{b.p}.pit {side:+}.{j}", g, pos, r, 0.028, "Via", 0, 16)
            ring(f"{b.p}.ring {side:+}.{j}", g, pos, r + 0.094, r, 0.036, "Mask relief", 0, 16)

    m = BOARDS["1.Main"]
    # Front of the green board. R1 09:06.
    annuli(
        m,
        1,
        [
            (-16.84, 43.61, 0.45),
            (16.78, 43.61, 0.45),
            (-4.55, 42.41, 0.29),
            (4.68, 42.41, 0.29),
            (7.66, 40.79, 0.25),
            (10.25, 40.02, 0.22),
            (11.87, 38.68, 0.27),
            (13.6, 36.23, 0.23),
            (14.18, 32.88, 0.22),
            (12.91, 29.27, 0.21),
            (-12.22, 38.47, 0.22),
        ],
    )
    fragment(
        m,
        "upper bus",
        1,
        [(-14.87, 41.41), (-11.45, 41.41), (-9.43, 39.39), (-6.45, 39.39), (-4.74, 41.1)],
        4,
        0.33,
        0.061,
    )
    fragment(
        m, "upper angle", 1, [(7.57, 31.91), (10.88, 32.01), (13.63, 34.81), (14.27, 34.81)], 4, 0.32, 0.071
    )
    fragment(
        m,
        "lower arc",
        1,
        [(8.76, 28.88), (10.44, 27.13), (10.44, 25.85), (11.69, 24.6), (11.69, 20.28)],
        4,
        0.31,
        0.066,
        (1, 0),
    )
    # Rear MCU close-up D4 04:09 and S1. Short highlights, never routed nets.
    annuli(
        m,
        -1,
        [
            (5.42, 3.23, 0.195),
            (5.67, 1.63, 0.185),
            (6.58, 2.1, 0.164),
            (8.28, 5.22, 0.195),
            (-6.4, 3.75, 0.19),
            (-6.43, 1.85, 0.21),
            (-7.31, 4.79, 0.19),
            (-7.81, 3.75, 0.145),
            (-7.55, 6.45, 0.14),
            (-8.83, 5.97, 0.19),
            (-10.55, 8.02, 0.21),
            (-11.99, 8.81, 0.175),
            (11.25, 14.54, 0.19),
            (14.76, 15.22, 0.18),
            (12.68, 16.03, 0.154),
        ],
    )
    fragment(
        m,
        "fan",
        -1,
        [(-9.1, 10.02), (-9.1, 8.89), (-10.23, 7.76), (-10.23, 3.15), (-6.74, -0.34)],
        4,
        0.39,
        0.063,
        (1, 0),
    )
    fragment(
        m,
        "lower",
        -1,
        [(5.43, 9.95), (5.43, 7.61), (6.8, 6.24), (6.8, 4.12), (8.81, 2.1), (8.81, -2.58)],
        3,
        0.42,
        0.072,
        (1, 0),
    )
    fragment(
        m,
        "foot",
        -1,
        [(-7.44, -3.7), (-6.15, -4.99), (-4.14, -4.99), (-2.64, -6.54), (4.1, -6.54)],
        3,
        0.39,
        0.071,
        (0, -1),
    )
    t = BOARDS["2.IO"]
    fragment(
        t,
        "upper",
        1,
        [(-12.67, 49.17), (-9.01, 48.81), (7.44, 48.81), (10.34, 47.12)],
        4,
        0.32,
        0.069,
        (0, -1),
    )
    p = BOARDS["3.Panel"]
    fragment(
        p,
        "left leaf",
        -1,
        [(16.55, -29.4), (21.84, -29.4), (29.49, -37.07), (29.49, -45.67)],
        2,
        0.36,
        0.091,
        (1, 0),
    )
    fragment(
        p,
        "centre",
        -1,
        [(-5.36, -20.18), (-6.2, -20.97), (-6.2, -29.57), (-3.83, -31.74)],
        3,
        0.37,
        0.092,
        (-1, 0),
    )
    fragment(
        p, "bend", -1, [(3.77, -19.18), (3.74, -24.53), (4.76, -25.47), (4.76, -30.17)], 3, 0.31, 0.089
    )
    for key, s in [("8.Left", -1), ("9.Right", 1)]:
        b = BOARDS[key]
        fragment(
            b,
            "elbow",
            1,
            [(s * 58.64, 45.3), (s * 60.35, 45.14), (s * 62.91, 47.05), (s * 65.0, 46.77)],
            3,
            0.44,
            0.081,
        )
        fragment(
            b,
            "return",
            1,
            [(s * 65.0, 48.35), (s * 71.21, 47.46), (s * 73.08, 45.75), (s * 75.58, 45.31)],
            2,
            0.48,
            0.081,
        )
    for b in BOARDS.values():
        b.stock["observed"] = b.g["source_id"]
        b.stock["qualification"] = "Visual reverse model in mm. No electrical route or board netlist."
