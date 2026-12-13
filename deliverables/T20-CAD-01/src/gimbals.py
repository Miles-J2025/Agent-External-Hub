"""First-series black gimbals, seen from the pilot's seat.
D1 / D4 show white links and two adjacent brake leaves at pilot right.
Sensor type and hidden cams remain unassigned.
"""

from math import exp
from core import (
    BASE,
    M,
    REST,
    V,
    add_ring,
    bmesh,
    box,
    circ,
    cos,
    cyl,
    densify,
    group,
    joint,
    line,
    mesh,
    path,
    pi,
    plate,
    radians,
    rect,
    ribs,
    ring,
    rod,
    screw,
    sheet,
    sin,
    spin,
    tau,
)
from housing import GX, GY


def sector(name, parent, center, r, h, angle, width, mat, inner=False):
    # Thin moving guards, developed along an arc, with real stick windows.
    x, y, z = center
    Y = r * radians(angle)
    # Sample the perimeter too, so each rim follows the developed arc.
    outline = densify(rect(0, 0, width, Y * 2, 1.95), 0.93)
    holes = [circ(0, 0, 2.8, 32)] if inner else [densify(rect(0, 0, 24.3, 7.9, 0.55), 0.91)]
    obj = sheet(
        name, parent, outline, holes, r, r - h, mat, 0.065, step=1.02, origin=(0, 0, 0), smooth=True
    )
    for v in obj.data.vertices:
        a, b, rad = v.co
        if inner:
            v.co = (rad * sin(b / r), a, rad * cos(b / r))
        else:
            v.co = (a, rad * sin(b / r), rad * cos(b / r))
    if inner:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.to_mesh(obj.data)
        bm.free()
    obj.location = BASE[parent.name].inverted() @ V(center)
    obj.data.update()
    BASE[name] = M.Translation(V(center))
    REST[name] = obj.matrix_basis.copy()
    return obj


def crown(g, p, x, y, z):
    pos = (x, y, z)
    spin(
        p + " | silver collet",
        g,
        pos,
        [
            (2.16, 0),
            (2.36, 0.2),
            (2.36, 3.35),
            (2.52, 3.7),
            (2.52, 4.75),
            (2.3, 5),
            (2.3, 5.25),
            (2.68, 5.35),
            (2.68, 8.5),
            (3.04, 9.4),
            (3.15, 10.7),
            (3.05, 10.86),
            (1.72, 10.86),
            (1.68, 9.58),
            (1.56, 9.55),
            (1.56, 0),
        ],
        "Machined",
        64,
        loop=True,
    )
    ribs(p + " | lower flute", g, (x, y, z + 2), 2.4, 2.9, 28, 0.12, "Aluminum")
    ribs(p + " | knurl", g, (x, y, z + 7), 2.7, 2.93, 34, 0.14, "Machined")
    ring(p + " | lock collar", g, (x, y, z + 5.1), 2.55, 1.8, 0.34, "Screw")
    ring(p + " | tip recess", g, (x, y, z + 10.22), 1.69, 0.87, 0.8, "Steel", 0.03, 12)
    cyl(p + " | grub", g, (x, y, z + 10), 0.91, 0.8, "Deep", 0.02, 6)
    vs = []
    fs = []
    for j in range(12):
        phi = j * tau / 12
        k = len(vs)
        for rr, a, h in [
            (1.84, -0.222, 10.72),
            (3.13, -0.222, 10.72),
            (3.13, 0.222, 10.72),
            (1.84, 0.222, 10.72),
            (2.48, -0.044, 12.16),
            (2.85, -0.044, 12.33),
            (2.85, 0.044, 12.33),
            (2.48, 0.044, 12.16),
        ]:
            vs.append((x + rr * cos(phi + a), y + rr * sin(phi + a), z + h))
        add_ring(fs, k, k + 4, 4)
        fs.extend([(k + 3, k + 2, k + 1, k), (k + 4, k + 5, k + 6, k + 7)])
    mesh(p + " | twelve-point crown", g, vs, fs, "Nickel", pos, 0.045)


def carriage(root, s):
    x = s * GX
    y = GY
    z = 1.6
    p = "GR" if s > 0 else "GL"
    g = group(
        p + " • cassette",
        (x, y, z),
        root,
        "31  Gimbal | " + ("right" if s > 0 else "left"),
        "A",
        "U1 D1 D4",
        (s * 47, 0, -36),
        note="June black frame. Parting pitch and hidden pivot dimensions estimated.",
    )
    square = []
    for k, (dx, dy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        radius = 9.15 if dx * s < 0 and dy > 0 else 3.5
        ax = x + dx * (26.9 - radius)
        ay = y + dy * (26.4 - radius)
        for j in range(13):
            t = pi / 2 * (k + j / 12)
            square.append((ax + radius * cos(t), ay + radius * sin(t)))
    holes = [rect(x, y, 42.9, 43.4, 6.2, 8)] + [
        circ(x + dx + (0 if dy < 0 or dx * s > 0 else s * 1.85), y + dy, 1.24, 22)
        for dx in (-24, 24)
        for dy in (-23.1, 23.1)
    ]
    sheet(p + ".01 | keeper", g, square, holes, 12.35, 9.8, "Gate", 0.15)
    # A circular face plate with faceted window and an inboard access scallop.
    window = path(
        [
            (-13.8, -16.4),
            (13.8, -16.4),
            (18.8, -10.3),
            (18.8, 10.3),
            (13.8, 16.4),
            (-13.8, 16.4),
            (-18.8, 10.3),
            (-18.8, -10.3),
        ]
    )
    access = x - s * 22.08
    sheet(
        p + ".02 | mask",
        g,
        circ(x, y, 26.49, 104),
        [[(x + dx, y + dy) for dx, dy in window], circ(access, y, 1.82, 32)],
        14.0,
        12.35,
        "Delrin",
        0.185,
    )
    ring(p + ".03 | witness lip", g, (x, y, 14.1), 24.31, 23.59, 0.45, "Gate", 0.105, 96)
    ring(p + ".04 | adjustment port", g, (access, y, 14.27), 3.17, 1.9, 0.7, "Gate", 0.1)
    cyl(p + ".05 | recess", g, (access, y, 11.85), 1.8, 0.62, "Deep")
    screw(p + ".06 | cam screw", g, (access, y, 12.18), 1.22, mat="Screw")
    for i in (-1, 1):
        a = p + (".A" if i == 1 else ".B")
        xx = x + i * 24.0
        # cassette pylons, axle, and the separate bearing lids
        box(a + " | standard", g, (xx, y, 1.0), (4.9, 35.2, 17.8), "Gate", 0.8)
        box(a + " | cap", g, (xx, y, -8.9), (5.1, 20.0, 2.85), "Delrin", 0.45)
        ring(a + " | bearing", g, (xx, y, z), 4.7, 3.09, 6.4, "Graphite", 0.13, 36, "X")
        ring(a + " | bushing", g, (xx, y, z), 3.0, 1.84, 6.91, "Steel", 0.17, 36, "X")
        cyl(a + " | axle", g, (x + i * 21.0, y, z), 1.74, 11.72, "Screw", 0.1, 32, "X")
        for j in (-1, 1):
            b = a + ("n" if j > 0 else "s")
            yy = y + j * 23.1
            ux = xx + (s * 1.85 if j > 0 and i * s < 0 else 0.0)
            ring(b + ".mount", g, (ux, yy, 5.2), 2.75, 1.22, 9.35, "Graphite")
            screw(b + ".stud", g, (ux, yy, 0.5), 1.82, "-Z", "Screw", length=9)
            screw(b + ".cap", g, (xx, y + j * 7.4, -10.36), 1.54, "-Z", "Zinc")
            box(b + ".tie", g, (x + i * 18.0, y + j * 19.65, 6.1), (9.4, 3.6, 8.1), "Gate", 0.51)
        box(a + " | upper rail", g, (x, y + i * 19.72, 5.1), (34.0, 4.4, 9.9), "Gate", 0.57)
    pt = (x, y, z)
    pitch = joint(
        p + ".X | fore aft",
        pt,
        g,
        "X",
        -13 if s > 0 else 16,
        (-21, 21),
        "U1 D4",
        "Right unit has friction leaves.",
    )
    roll = joint(p + ".Y | across", pt, pitch, "Y", s * 14, (-21, 21), "U1 D4")
    sector(p + ".10 | drum", pitch, pt, 15.24, 1.46, 76, 30.5, "Graphite")
    sector(p + ".11 | inner shutter", roll, pt, 12.94, 1.17, 75, 7.2, "Gate", True)
    for k in range(-5, 6):
        xx = x + 2 * k
        for j in (-1, 1):
            a = 0.306 * j
            length = 0.16 if k % 5 == 0 else 0.088
            line(
                f"{p}.scale.{k:+}.{j:+}",
                pitch,
                [
                    (xx, y + 15.24 * sin(a + j * b), z + 15.24 * cos(a + j * b))
                    for b in (0, length * 0.5, length)
                ],
                0.077,
                "Delrin",
                section=1,
            )
    for i in (-1, 1):
        a = p + (".C" if i > 0 else ".D")
        box(a + ".yoke", pitch, (x + i * 16.7, y, z), (2.68, 27.6, 12.9), "Gate", 0.69)
        box(a + ".yoke end", pitch, (x, y + i * 12.3, z - 1.7), (31, 3.34, 9.4), "Graphite", 0.49)
        box(a + ".lever", pitch, (x, y + i * 11.6, -6.5), (24.6, 3.15, 2.3), "Delrin", 0.28)
        ring(a + ".trunnion", pitch, (x, y + i * 9.25, z), 3.35, 1.84, 6.43, "Graphite", 0.12, 28, "Y")
        for j in (-1, 1):
            screw(a + f".clamp{j:+}", pitch, (x + 8 * j, y + i * 11.6, -7.68), 1.28, "-Z", "Zinc")
    cyl(p + ".12 | cross pin", roll, pt, 1.76, 20, "Steel", 0.12, 32, "Y")
    cyl(p + ".13 | pivot", roll, pt, 5.81, 11.75, "Graphite", 0.42, 48, "Y")
    spin(
        p + ".14 | stick",
        roll,
        pt,
        [
            (3.12, 4.9),
            (3.22, 5.2),
            (3.03, 8.4),
            (2.25, 9.7),
            (2.25, 18.3),
            (1.86, 19.2),
            (1.86, 25.28),
            (1.5, 25.44),
            (1.5, 31.86),
        ],
        "Steel",
        48,
    )
    ring(p + ".15 | washer", roll, (x, y, 18.94), 2.65, 2.27, 0.66, "Nickel")
    crown(roll, p, x, y, 26.65)
    # rear mechanical linkages, distinct sprung and friction units
    link = group(
        p + ".20 | link set",
        (x, y, -9),
        g,
        grade="B",
        evidence="D4",
        note="Visible arms only. Spring and cams inferred, no dynamic simulation.",
    )
    xx = x + s * 20.25
    box(p + ".21 | return bar", link, (xx, y, -10.6), (2.82, 30.0, 3.1), "POM", 0.65)
    box(p + ".22 | central rocker", pitch, (x, y + 3.0, -9.85), (26.0, 2.75, 2.7), "POM", 0.38)
    for i in (-1, 1):
        a = p + f".23{i:+}"
        rod(a + ".foot", link, (xx, y + i * 12, -10.2), (xx, y + i * 14.7, -5.1), 1.6, "POM")
        cyl(a + ".bush", link, (xx, y + i * 14.6, -8.4), 2.25, 5.8, "Delrin")
        screw(a + ".pin", link, (xx, y + i * 14.6, -11.3), 1.24, "-Z", "Zinc")
    if s > 0:
        for i in range(2):
            q = x - 20.3 + 4.3 * i
            a = p + f".brake{i + 1}"
            # bent steel leaves
            outline = densify(rect(q, y, 3.95, 39.82, 1.6, 6), 0.72)

            def bend(X, Y):
                return -11.85 - 3.55 * exp(-(((Y - y) / 9.2) ** 2))

            sheet(
                a + ".strip",
                link,
                outline,
                [circ(q, y + d, 1.04, 18) for d in (-17.5, 17.5)],
                bend,
                lambda u, v: bend(u, v) - 0.53,
                "Zinc",
                0.055,
                smooth=True,
                step=1,
            )
            for j in (-1, 1):
                screw(a + f".bolt{j:+}", link, (q, y + j * 17.5, -12.57), 1.56, "-Z", "Nickel")
                cyl(a + f".seat{j:+}", link, (q, y + j * 17.5, -6.35), 1.46, 11.04, "Gate")
    else:
        box(p + ".24 | sprung bar", link, (x + 19.3, y, -11.71), (2.12, 25.35, 2.21), "POM", 0.56)
        spring = [
            (x + 17.8 + 0.92 * cos(k * 0.52), y - 7 + k * 14 / 112, -11.15 + 0.92 * sin(k * 0.52))
            for k in range(113)
        ]
        line(p + ".25 | spring", link, spring, 0.155, "Steel", False, section=1)
    sensors = group(
        p + ".30 | sensor pair",
        (x, y, -5),
        g,
        grade="C",
        evidence="D4",
        note="Small sensing cards. IC and transfer principle unresolved. No RDC90 or Hall claim.",
    )
    xx = x - s * 27.55
    plate(p + ".31 | axis card", sensors, (xx, y, -1.5), 11, 21, 1.1, 1.4, "FR4", axis="X")
    box(p + ".32 | axis pickup", sensors, (xx - s * 1.28, y, -1.5), (1.4, 4.1, 3.4), "IC", 0.14)
    box(p + ".33 | port", sensors, (xx - s * 1.77, y - 6, -2.25), (2.7, 5.3, 3.45), "Socket", 0.21)
    tracking = group(
        p + ".36 | tracking pickup",
        (x, y, z),
        pitch,
        grade="C",
        evidence="D4",
        note="Orientation follows the drum. Exact fastening not visible.",
    )
    plate(
        p + ".34 | cross card", tracking, (x, y - s * 15.66, -1.64), 17.0, 6.28, 1.02, 1.3, "FR4", axis="Y"
    )
    box(p + ".35 | cross pickup", tracking, (x, y - s * 14.82, -2.12), (4.1, 1.2, 3.4), "IC", 0.15)
    for i, mat in enumerate(["Red", "POM", "PVC"]):
        line(
            p + f".lead {i}",
            tracking,
            [
                (x - 5 * s + i * 0.52, y - s * 15, -3),
                (x - 9 * s, y - s * 16.2, -5.6 - i * 0.5),
                (x - 13 * s, y - s * 16.0, -9 - i * 0.55),
                (x - 23 * s, y - s * 18.8, -11.3 - i * 0.53),
                (xx, y - s * 11, -7.4 - i * 0.45),
                (xx - s * 1.1, y - 6 + i, -3),
            ],
            0.265,
            mat,
        )
    return g
