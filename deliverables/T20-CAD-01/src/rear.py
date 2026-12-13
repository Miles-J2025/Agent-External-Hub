"""Back shell hardware. Cover, cradle and grips come off independently."""

from core import (
    ROUTES,
    V,
    add_ring,
    box,
    circ,
    cos,
    cyl,
    densify,
    ease,
    group,
    hypot,
    joint,
    label,
    mesh,
    pi,
    plate,
    rect,
    ribs,
    ring,
    screw,
    sheet,
    sin,
    triangulate,
)
from housing import back, SCREWS, outer


def grip(b, s):
    p = "B.R" if s > 0 else "B.L"
    g = group(
        p + " | grip", (s * 76, -0.5, -35), b, "21  Grips & fasteners", "A", "U3 D2", delta=(s * 25, 0, -17)
    )
    # Parametric wrap continuing round the rolled rear edge. The developed
    # width is measured along the arc, not the straight projection.
    corners = rect(81.68, -0.95, 45.7, 73.55, 9.15, 15)
    pts0 = []
    for start, stop in zip(corners, corners[1:] + corners[:1]):
        n = max(1, int(hypot(stop[0] - start[0], stop[1] - start[1]) / 1.15))
        pts0.extend(tuple(V(start).lerp(V(stop), i / n)) for i in range(n))
    corners = pts0
    wall = [(x, y) for x, y in outer(6.0) if x > 78.0]

    def xwall(y):
        for (x1, y1), (x2, y2) in zip(wall, wall[1:]):
            if y2 <= y <= y1:
                return x1 + (x2 - x1) * (y1 - y) / (y1 - y2)
        raise ValueError("grip arc")

    pts, tri = triangulate([corners], 1.3)
    vs = []
    fs = []
    for lift in (0.197, 1.08):
        for u, y in pts:
            # same draft as the side columns, including upper and lower taper
            e = xwall(y)
            z0 = back(e, y)
            if u <= 86.5:
                X = u + (e - 86.5) * ease((u - 72) / 14.5)
                z = back(X, y) - lift
            elif u <= 98.46:
                t = (u - 86.5) * pi / (2 * 11.96)
                X = e + (5.55 + lift) * sin(t)
                z = z0 + 9.05 - (9.05 + lift) * cos(t)
            else:
                X = e + 5.55 + lift + 0.055 * (u - 98.46)
                z = z0 + 9.05 + u - 98.46
            vs.append((s * X, y, z))
    n = len(pts)
    fs.extend(tri)
    fs.extend(tuple(n + j for j in t) for t in tri)
    add_ring(fs, 0, n, len(corners))
    mesh(p + ".skin", g, vs, fs, "Overmould", smooth=True, repair=True, sharp=45)
    for k in range(3):
        yy = -21.0 + k * 20.3
        xx = s * 60.85
        zz = back(xx, yy)
        box(p + f".snap{k}", g, (xx, yy, zz + 1.25), (1.45, 5.3, 3.5), "Graphite", 0.21)
        box(p + f".tang{k}", g, (xx - s * 0.69, yy, zz + 2.8), (2.34, 5.14, 1.15), "Graphite", 0.21)
    return g


def fittings(f, b):
    group0 = group(
        "B02 | shell fasteners", (0, 0, 0), b, "21  Grips & fasteners", "A", "D2 D4 S1", delta=(0, 0, -13)
    )
    for i, (x, y) in enumerate(SCREWS):
        k = f"B02.{i:02}"
        side = abs(x) > 80
        bottom = y < 0 and not side
        seat = -3.2 if bottom else back(x, y) + 1.9 if side else -12.2
        top = 9.27 if not bottom else 15.5
        ring(k + ".pilot", f, (x, y, (top + 0.48) / 2), 2.5, 1.02, top - 0.48, "Marine ABS", 0.12, 32)
        if bottom:
            ring(k + ".seat", b, (x, y, -1.9), 1.96, 1.17, 2.82, "Edge", 0.11)
        elif side:
            ring(k + ".pillar", b, (x, y, (seat - 0.42) / 2), 2.94, 1.18, -seat - 0.42, "Edge", 0.13, 32)
        else:
            ring(k + ".pillar", b, (x, y, (seat - 0.38) / 2), 2.8, 1.16, -seat - 0.38, "Edge", 0.16)
        screw(
            k + ".case",
            group0,
            (x, y, seat - (0.279 if bottom else 0.168)),
            1.84,
            "-Z",
            "Screw",
            length=abs(seat) + 6,
        )
    for s in (-1, 1):
        grip(b, s)
        for j in range(6):
            y = 30 - j * 12.0
            x = s * (89.8 - 1.08 * ease(abs(y) / 33))
            box(f"B03.Web {s:+}.{j}", b, (x, y, -5.1), (1.92, 1.28, 8.4), "Edge", 0.21)
        for j in range(4):
            y = 29 - j * 15.12
            x = s * 59.95
            box(f"B04.Index {s:+}.{j}", b, (x, y, -35.32), (1.49, 4.73, 3.85), "Edge", 0.23)


def handle(b):
    h = group("B10 • handle", (0, 50.3, -23), b, "22  Handle & heatsink", "A", "U3", delta=(0, 28, -23))
    # Bent aluminum U, flat-sided stock with two continuous corner radii.
    pts = [(s * 43.5, 50.3, -22.85) for s in (-1, 1)]
    centre = [pts[0], (-43.5, 50.3, -46.8)]
    for j in range(1, 13):
        a = pi * 0.5 * j / 12
        centre.append((-37.8 - 5.7 * cos(a), 50.3, -46.8 - 5.7 * sin(a)))
    centre.extend([(-x, y, z) for x, y, z in centre[::-1]])
    vs = []
    fs = []
    loop = rect(0, 0, 5.85, 6.13, 1.15, 5)
    n = len(loop)
    for i, vec in enumerate(centre):
        a = V(centre[min(i + 1, len(centre) - 1)]) - V(centre[max(0, i - 1)])
        if i in (1, len(centre) - 2):
            # Tangents on the straight legs have opposite signs. Reversing
            # either section twists the strip through its own centreline.
            a = V((0, 0, -1 if i == 1 else 1))
        if i in (13, len(centre) - 14):
            a = V((1, 0, 0))
        r = a.normalized().cross(V((0, 1, 0)))
        vs.extend(V(vec) + r * u + V((0, v, 0)) for u, v in loop)
        if i:
            add_ring(fs, (i - 1) * n, i * n, n)
    fs.extend((tuple(range(n)), tuple(range(len(vs) - n, len(vs)))))
    mesh("B11.Bail", h, vs, fs, "Aluminum", smooth=True, repair=True, sharp=32)
    for s in (-1, 1):
        x = 43.5 * s
        plate(f"B12.Foot {s:+}", h, (x, 50.3, -22.58), 6.1, 11.6, 9.56, 2.48, "Aluminum", 0.4, axis="Y")
        bolt = screw(f"B13.Anchor {s:+}", h, (x, 55.18, -20.21), 1.87, "Y", length=14.2)
        ROUTES[bolt.name] = (0, 19.0, 0)
        ring(f"B14.Sleeve {s:+}", b, (x, 42.39, -20.21), 3.44, 1.08, 6.15, "Edge", 0.115, 48, "Y")
    g = group(
        "B15 | heat spreader",
        (0, 35.25, -28.6),
        b,
        "22  Handle & heatsink",
        "A",
        "U3 D3",
        delta=(0, 0, -26),
    )
    drill = [(s * x, y) for s in (-1, 1) for x, y in [(18.8, 22.6), (18.8, 46.9), (8.1, 43.15)]] + [
        (0, 30.65),
        (0, 18.96),
    ]
    sheet(
        "B16.Extrusion",
        g,
        rect(0, 35.7, 58.75, 45.25, 5.85, 11),
        [circ(x, y, 1.17, 24) for x, y in drill],
        -27.24,
        -29.55,
        "Aluminum",
        0.26,
        smooth=True,
    )
    for i in range(-6, 7):
        x = i * 3.77
        # Leave a real break around each threaded insert.
        a = 15.02
        for j, y in enumerate(sorted(v for u, v in drill if abs(x - u) < 2.0) + [57.65]):
            end = y - 1.93
            if end - a > 0.96:
                plate(
                    f"B17.Fin {i:+}.{j}",
                    g,
                    (x, (a + end) / 2, -34.05),
                    1.39,
                    end - a,
                    9.1,
                    0.43,
                    "Aluminum",
                    0.21,
                )
            a = y + 1.93
    for i, (x, y) in enumerate(drill):
        ring(f"B18.Boss {i}", g, (x, y, -34.05), 2.13, 1.18, 9.1, "Aluminum", 0.12)
        ring(f"B18.Insert {i}", g, (x, y, -38.58), 1.16, 0.78, 0.36, "Steel", 0.06, 20)
        cyl(f"B18.Well {i}", g, (x, y, -35.65), 1.15, 0.72, "Screw", 0.04, 16)
    for s in (-1, 1):
        for j in range(11):
            w = 5.31 if j not in (0, 10) else 4.17
            box(
                f"B19.Lug {s:+}.{j:02}",
                g,
                (s * (23.95 + w / 2), 18.2 + 3.54 * j, -30.79),
                (w, 2.52, 2.88),
                "Aluminum",
                0.43,
            )
    # The extruded plate continues onto the curved crown (U3 07:38).
    plate("B19.Crown bridge", g, (0, 55.39, -24.98), 53.68, 5.38, 5.29, 2.19, "Aluminum", 0.67)
    for i in (-1, 1):
        screw(f"B19.Crown stop {i:+}", g, (i * 21.45, 58.11, -25.82), 1.31, "Y", "Steel")
    return g


def powerbay(b):
    deck = group(
        "B30 • battery bay",
        (0, -34.18, -3),
        b,
        "23  Battery well",
        "A",
        "U4 D2",
        note="Nominal 21700 pair, illustrative seated connector.",
    )
    # Rear opening, passthrough to the navigation PCB and two deep screw tubes.
    sheet(
        "B31.Floor",
        deck,
        rect(0, -34.2, 96.9, 52.55, 2.14),
        [rect(-36.13, -38.1, 20.2, 14.57, 1.5), rect(0, -11.93, 17.52, 4.8, 0.58)]
        + [circ(s * 37.5, -58.02, 2.02, 24) for s in (-1, 1)],
        -1.15,
        -3.13,
        "Edge",
        0.13,
    )
    for i in (-1, 1):
        box(f"B32.Sidewall {i:+}", deck, (47.75 * i, -34.35, -14.55), (1.36, 50.44, 24.64), "Edge", 0.37)
    box("B33.Header", deck, (0, -8.72, -14.07), (95.54, 1.38, 24.42), "Edge", 0.34)
    box("B34.Sill", deck, (0, -59.73, -14.05), (95.8, 1.41, 24.45), "Edge", 0.28)
    for i in range(-3, 4):
        box(f"B35.Sill rib {i:+}", deck, (i * 10.0, -58.84, -10.9), (1.2, 2.18, 15.3), "Edge", 0.23)
    lid = group("B36 • slide cover", (0, -34.25, -27.2), b, "24  Cover", "A", "U3 U4", delta=(0, -41, -71))

    def shape(x, y):
        return back(x, y) - 0.05 - 2.31 * ease((-y - 40) / 17) * ease((48 - abs(x)) / 10)

    sheet(
        "B37.Lid",
        lid,
        densify(rect(0, -34.2, 96.0, 51.96, 1.94, 11)),
        [],
        lambda x, y: shape(x, y) + 1.71,
        shape,
        "Marine ABS",
        0.16,
        smooth=True,
        step=1.45,
    )
    for s in (-1, 1):
        box(f"B38.Catch {s:+}", lid, (s * 24, -8.46, -26.23), (10.5, 2.42, 0.71), "Marine ABS", 0.23)
        for j in range(4):
            plate(
                f"B39.Drag {s:+}.{j}",
                lid,
                (s * (24.7 - j * 0.77), -13 - j * 1.6, -27.26),
                10.8 - 1.54 * j,
                0.71,
                0.42,
                0.35,
                "Raised ABS",
                0.059,
            )
    label("B40.Emboss", lid, (0, -26.22, -27.21), "T20", 6.4, "Edge", "-Z", thick=0.09)
    carrier = group(
        "B41 • cradle", (0, -33.76, -14.32), b, "25  Battery pack", "A", "U4 S2", delta=(0, -24, -34)
    )
    for s in (-1, 1):
        box(f"B42.End {s:+}", carrier, (37.43 * s, -33.74, -14.47), (3.39, 44.14, 21.12), "Gate", 0.56)
        for j in (-1, 1):
            box(
                f"B43.Rail {s:+}.{j:+}",
                carrier,
                (0, -33.74 + 22.55 * s, -14.6 + j * 7),
                (71.44, 1.24, 4.38),
                "Graphite",
                0.47,
            )
        box(
            f"B44.Divider {s:+}", carrier, (s * 24.58, -33.74, -14.63), (22.24, 0.69, 5.5), "Graphite", 0.27
        )
    for i in (-1, 1):
        y = -33.74 + i * 10.89
        a = f"Cell {i:+}"
        c = group(
            a,
            (0, y, -14.55),
            carrier,
            grade="B",
            evidence="U4 S2",
            delta=(0, i * 5, -14),
            note="21 × 70 nominal envelope. Generic wrapper, no serial or capacity claim.",
        )
        cyl(a + ".sleeve", c, (0, y, -14.55), 10.5, 69.8, "Cell", 0.97, 64, "X")
        cyl(a + ".positive", c, (i * 34.94, y, -14.55), 5.62, 0.12, "Nickel", 0.045, 48, "X")
        ring(a + ".insulator", c, (i * 34.86, y, -14.55), 8.33, 5.68, 0.14, "Ceramic", 0.05, 48, "X")
        cyl(a + ".can", c, (-i * 34.93, y, -14.55), 8.46, 0.14, "Steel", 0.06, 48, "X")
        for s in (-1, 1):
            box(a + f".leaf {s:+}", carrier, (s * 35.31, y, -14.55), (0.65, 7.23, 11.3), "Nickel", 0.23)
        label(a + ".size", c, (0, y, -25.08), "21700", 3.92, "Moulded", "-Z", thick=0.014)
        for s in (-1, 1):
            label(
                a + f".polarity{s:+}",
                c,
                (s * 28, y, -25.08),
                "+" if i == s else "-",
                5.0,
                "Moulded",
                "-Z",
                thick=0.013,
            )
    return deck, carrier


def io(b):
    module = group("B50 | accessory dock", (0, 1.6, -25.8), b, "26  Module interface", "A", "U3 D3 S2")
    a = rect(0, 1.6, 50.92, 13.12, 2.37, 7)
    holes = [rect(8.1, 1.61, 11.55, 6.53, 1.34), rect(-8.22, 1.61, 11.8, 7.1, 0.38)]
    holes.extend(circ(s * 20, 1.6 - s * 2.82, 1.55, 24) for s in (-1, 1))
    sheet("B51.Dock", module, a, holes, -24.85, -27.1, "Graphite", 0.018)
    for s in (-1, 1):
        ring(f"B52.Stand {s:+}", module, (s * 20, 1.6 - s * 2.82, -22.53), 2.16, 1.19, 4.66, "Edge")
    label("B53.Mark", module, (9.46, 6.31, -27.14), "OUTPUT", 2.4, "Moulded", "-Z")
    # Cover supplied loose, stored separately to show the ports.
    plug = group(
        "B54 | dust cover", (0, 1.6, -28.33), b, "27  Removable plug", "B", "U3 S2", delta=(0, 3, -55)
    )
    plate("B55.Seal", plug, (0, 1.6, -28.44), 50.74, 12.85, 2.34, 2.35, "Overmould", 0.44)
    for s in (-1, 1):
        cyl(f"B56.Spigot{s:+}", plug, (s * 20, 1.6 - s * 2.82, -25.79), 1.41, 3.41, "Overmould")
    for obj in [plug, *plug.children]:
        obj.hide_render = True
        obj.hide_viewport = True
    return module


def shoulders(b):
    for s in (-1, 1):
        x = s * 66.6
        side = "L" if s < 0 else "R"
        p = "B6" + side
        c = group(
            p + " | shoulder", (x, 55.25, -17.25), b, "28  Shoulder controls", "A", "U3 D3", delta=None
        )
        # Knurled wheel seen edge-on from +Y. Its own local axis is Z.
        y = 54.8
        z = -22.0
        plate(p + ".seat", c, (x, 62.96, z), 20.13, 6.77, 1.08, 1.26, "Gate", 0.16, 7, "Y")
        g = joint(p + ".SL" if s < 0 else p + ".SR", (x, y, z), c, "Z", s * 65, (-110, 110), "U3 D3")
        cyl(p + ".axle", g, (x, y, -18.75), 1.88, 8.24, "Screw")
        cyl(p + ".wheel", g, (x, y, z), 10.62, 4.68, "Aluminum", 0.45, 64)
        ribs(p + ".edge", g, (x, y, z), 10.65, 3.54, 44, 0.38, "Machined")
        # narrow shoulder button and rocker stem
        x = s * 68.15
        z = -13.65
        plate(p + ".button recess", c, (x, 63.15, z), 23.81, 4.45, 1.38, 1.76, "Gate", 0.16, 8, "Y")
        t = joint(p + ".push", (x, 63.66, z), c, "TY", -0.61, (-0.75, 0), "U3 D3")
        plate(p + ".paddle", t, (x, 63.91, z), 21.26, 3.22, 2.03, 1.57, "Aluminum", 0.38, 8, "Y")
        label(
            p + ".id",
            c,
            (s * 53.45, 59.01, -12.47),
            "SE" if s < 0 else "SF",
            2.5,
            "Moulded",
            "Y",
            thick=0.074,
        )
        label(
            p + ".id2",
            c,
            (s * 53.45, 58.99, -20.41),
            "SL" if s < 0 else "SR",
            2.5,
            "Moulded",
            "Y",
            thick=0.074,
        )
