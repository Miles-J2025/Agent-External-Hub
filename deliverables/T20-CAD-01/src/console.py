"""Pilot interface, OLED face and detachable piano-black fascia."""

from core import (
    BASE,
    V,
    bezel,
    box,
    circ,
    cos,
    cyl,
    group,
    joint,
    label,
    line,
    loft,
    mesh,
    pi,
    plate,
    rect,
    ribs,
    ring,
    screw,
    sheet,
    sin,
    spin,
    tau,
)
from housing import panel, TRIMS, FASCIA, front

BUTTONS = [
    (-39.6, -33.4, "FBWA"),
    (-39.6, -42.45, "ACRO"),
    (-39.6, -51.5, "AUTO"),
    (39.6, -33.4, "LAND"),
    (39.6, -42.45, "CRUISE"),
    (39.6, -51.5, "QRTL"),
]


def display(parent):
    d = group("H • instruments", (0, 33.7, 16), parent, "32  Screen & trim", "A", "U1 D1", delta=(0, 0, 29))
    screen = group(
        "H00 | OLED cartridge", (0, 33.7, 15), parent, "32  Screen & trim", "B", "R1", delta=(0, 10, -59)
    )
    plate("H01.Screen backplane", screen, (0, 33.7, 14.57), 35.9, 20.3, 1.3, 1.35, "Gate", 0.12)
    plate("H02.Emissive glass", screen, (0, 33.7, 16.5), 33.85, 17.97, 2.48, 1.2, "Glass", 0.22)
    bezel("H03.Screen seal", parent, (0, 33.7, 17.68), 34.51, 18.6, 1.51, 1.02, 0.55, "Graphite")
    # An original 128 by 64 demonstration readout, not a captured firmware image.
    glyph = {
        "M": (17, 27, 21, 21, 17, 17, 17),
        "O": (14, 17, 17, 17, 17, 17, 14),
        "D": (30, 17, 17, 17, 17, 17, 30),
        "E": (31, 16, 16, 30, 16, 16, 31),
        "L": (16, 16, 16, 16, 16, 16, 31),
        "0": (14, 17, 19, 21, 25, 17, 14),
        "1": (4, 12, 4, 4, 4, 4, 14),
        "2": (14, 17, 1, 6, 8, 16, 31),
        "4": (2, 6, 10, 18, 31, 2, 2),
        "7": (31, 1, 2, 4, 8, 8, 8),
        "V": (17, 17, 17, 17, 17, 10, 4),
        ":": (0, 4, 4, 0, 4, 4, 0),
        ".": (0, 0, 0, 0, 0, 4, 4),
    }
    pts = set()

    def pixel(x, y, w=1, h=1):
        for i in range(w):
            for j in range(h):
                pts.add((x + i, y + j))

    def frame(x, y, w, h):
        for v in (0, h - 1):
            pixel(x, y + v, w, 1)
        for u in (0, w - 1):
            pixel(x + u, y, 1, h)

    def text(x, y, s, n=1):
        for c in s:
            for j, row in enumerate(glyph[c]):
                for i in range(5):
                    if (16 >> i) & row:
                        pixel(x + i * n, y + j * n, n, n)
            x += 6 * n

    text(9, 2, "MODEL01", 2)
    frame(9, 19, 29, 9)
    pixel(38, 21, 2, 5)
    for x in (11, 17, 23):
        pixel(x, 21, 5, 5)
    text(10, 31, "7.4V")
    text(47, 56, "00:00")
    for a in (46, 91):
        frame(a, 24, 22, 22)
        for dx in (-1, 0, 1):
            pixel(a + 10 + dx, 32, 1, 5)
            pixel(a + 8, 34 + dx, 5, 1)
        pixel(a - 3, 50, 27)
        pixel(a + 10, 48, 2, 5)
    for i in (1, 125):
        pixel(i, 2, 1, 50)
        pixel(i - 1, 24, 3, 7)
        for j in range(4, 52, 8):
            pixel(i - 1, j, 3)
    for x in range(10, 38, 4):
        pixel(x, 50 - (x - 10) // 3, 3, 1 + (x - 10) // 3)
    vs = []
    fs = []
    for u, v in sorted(pts):
        k = len(vs)
        x = (u - 64) * 0.231
        y = 33.7 + (31 - v) * 0.231
        vs.extend(
            ((x, y, 17.748), (x + 0.211, y, 17.748), (x + 0.211, y + 0.211, 17.748), (x, y + 0.211, 17.748))
        )
        fs.append((k, k + 1, k + 2, k + 3))
    ui = mesh("H04.128 x 64 • sample", screen, vs, fs, "Pixel", (0, 33.7, 17.748))
    ui["open_graphic"] = True
    ui["scope"] = "Original illustrative pixel artwork. Hide for power off."
    for i, (x, y) in enumerate(TRIMS):
        a = f"H1{i}"
        h = front(x, y)
        t = joint(a + ".trim", (x, y, h), d, "TZ", -0.53, (-0.55, 0), "U1")
        ring(a + ".boot", d, (x, y, h - 0.22), 3.22, 2.68, 1.14, "Moulded", 0.19)
        cyl(a + ".cap", t, (x, y, h + 0.48), 2.5, 3, "Gate", 0.32)
        cyl(a + ".button", t, (x, y, h + 2.2), 1.99, 1.33, "Aluminum", 0.34)
        ribs(a + ".texture", t, (x, y, h + 2.84), 1.15, 0.11, 10, 0.64, "Nickel", width=0.19)
        cyl(a + ".pip", t, (x, y, h + 2.87), 0.47, 0.12, "Steel", 0.04, 16)
        cyl(a + ".stem", t, (x, y, (h + 10.78) / 2), 1.45, h - 10.78, "Graphite")
    t = joint("H20.Power", (0, -2.9, 17.9), d, "TZ", -0.41, (-0.45, 0), "U1")
    bezel("H21.Light pipe", d, (0, -2.9, 17.65), 19.28, 7.54, 3.76, 0.96, 1.25, "Pilot", 0.16)
    plate("H22.Power key", t, (0, -2.9, 17.45), 16.91, 5.3, 2.47, 2.64, "Key", 0.16, 11)
    line(
        "H23.Power ring",
        t,
        [
            (
                1.78 * cos(0.68 * pi + i * 1.64 * pi / 32),
                -2.97 + 1.78 * sin(0.68 * pi + i * 1.64 * pi / 32),
                18.72,
            )
            for i in range(33)
        ],
        0.185,
        "Ink",
        False,
    )
    line("H24.Power dash", t, [(0, -1.03, 18.72), (0, -2.98, 18.72)], 0.181, "Ink", False)
    cyl("H30.Strap socket", d, (0, 15.0, 17.3), 5.64, 1.46, "Gate", 0.27)
    spin(
        "H31.Strap hub",
        d,
        (0, 15.0, 18.0),
        [(4.35, 0), (4.25, 0.62), (3.8, 1.07), (2.51, 1.66)],
        "Graphite",
    )
    # A real transverse hole for a lanyard hook.
    a = sheet(
        "H32.Eye", d, rect(0, 0, 6.25, 8.22, 2.65), [circ(0.44, 0, 1.89, 40)], 1.47, -1.47, "Screw", 0.15
    )
    a.location = BASE[d.name].inverted() @ V((0, 15.0, 23.28))
    a.rotation_euler = (0, -pi / 2, 0)


def encoder(parent):
    p = group("E • menu", (61.65, -42.35, 16), parent, "33  Navigation", "A", "D4 U1", delta=(12, -13, 20))
    g = joint("E10.Navigation wheel", (61.75, -42.35, 16.95), p, "Y", 78, (-180, 180), "U1")
    axis = "Y"
    cyl("E11.Axle", g, (61.75, -42.35, 16.95), 1.38, 14.65, "Steel", 0.08, 24, axis)
    cyl("E12.Hub", g, (61.75, -42.35, 16.95), 5.09, 12.85, "Aluminum", 0.38, 64, axis)
    vs = []
    fs = []
    for i in range(18):
        for j in range(32):
            k = len(vs)
            for da, dy, r in [
                (0, -0.622, 5.05),
                (-0.096, 0, 5.05),
                (0, 0.622, 5.05),
                (0.096, 0, 5.05),
                (0, 0, 5.43),
            ]:
                t = tau * (j + 0.5 * (i % 2)) / 32 + da
                vs.append((61.75 + r * cos(t), -42.35 + (i - 8.5) * 0.631 + dy, 16.95 + r * sin(t)))
            fs.append((k + 3, k + 2, k + 1, k))
            for u in range(4):
                fs.append((k + u, k + (u + 1) % 4, k + 4))
    mesh("E13.Diamond knurl", g, vs, fs, "Machined", (61.75, -42.35, 16.95), repair=True)
    plate("E15.Nav liner", parent, (-63.48, -42.28, 15.67), 10.76, 22.16, 0.49, 1.04, "Gate", 0.13)
    p = group(
        "E • nav keys", (-64.38, -42.35, 20), parent, "33  Navigation", "A", "U1", delta=(-15, -15, 64)
    )
    for i, y in enumerate([-33.6, -42.35, -51.1]):
        x = -64.38
        n = f"E2{i}"
        b = joint(n + ".nav", (x, y, 20.0), p, "TZ", -0.5, (-0.54, 0), "U1")
        outline = [
            (x + 4.4, y),
            (x + 1.62, y + 2.36),
            (x - 2.76, y + 2.36),
            (x - 4.36, y + 1.12),
            (x - 4.36, y - 1.12),
            (x - 2.76, y - 2.36),
            (x + 1.62, y - 2.36),
        ]

        def shape(q):
            return [(x + (a - x) * q, y + (v - y) * q) for a, v in outline]

        loft(n + ".seat", p, [(shape(1.04), 19.27), (shape(1.018), 20.35)], "Edge", 0.4)
        loft(
            n + ".cap", b, [(shape(1), 20.95), (shape(0.99), 21.88), (shape(0.87), 22.34)], "Aluminum", 0.24
        )
        if i == 0:
            for k in range(3):
                box(n + ".rule" + str(k), b, (x, y + (k - 1) * 0.89, 22.37), (3.7, 0.37, 0.11), "Ink", 0.04)
                cyl(n + ".pip" + str(k), b, (x - 2.6, y + (k - 1) * 0.89, 22.38), 0.18, 0.14, "Ink", 0, 12)
        else:
            label(n + ".mark", b, (x - 0.4, y, 22.42), "< / >" if i == 1 else "|  -", 2.41, "Ink")


def fascia(parent):
    panel_root = group(
        "P • quick panel", (0, -37.0, 18), parent, "34  Console", "A", "D1 U1 P1", delta=(0, -24, 49)
    )
    # Shell return lip stiffens the opening. The escutcheon is removable.
    sheet("P00.Sill", parent, panel(1.5), [panel(-0.42)], 19.225, 17.69, "Edge", 0.22)
    holes = [circ(x, y, 1.57, 24) for x, y in FASCIA]
    for s in (-1, 1):
        holes.extend([circ(13 * s, -20.35, 4.15, 48), rect(s * 39.6, -42.45, 14.25, 26.15, 2.55)])
    holes += [rect(0, -42.45, 42.2, 18.5, 7.0)]
    sheet("P01.Fascia", panel_root, panel(-0.02), holes, 21.05, 19.27, "Piano", 0.19)
    for i, (x, y) in enumerate(FASCIA):
        ring(f"P02.Escutcheon.{i}", panel_root, (x, y, 21.04), 2.0, 1.54, 0.43, "Piano edge", 0.075, 32)
        screw(f"P03.Fastener.{i}", panel_root, (x, y, 21.18), 1.42, length=4.2)
    for s in (-1, 1):
        a = "P.L" if s < 0 else "P.R"
        x = 13 * s
        y = -20.35
        n = 1 if s < 0 else 2
        ring(a + ".boss", panel_root, (x, y, 21.55), 7.14, 4.08, 1.69, "Piano", 0.25, 64)
        ring(a + ".skirt", panel_root, (x, y, 22.6), 6.59, 5.86, 1.25, "Piano edge", 0.16, 64)
        j = joint(a + ".S" + str(n), (x, y, 22.3), panel_root, "Z", 75 * s, (-135, 135), "U1")
        cyl(a + ".spindle", j, (x, y, 20.38), 2.87, 5.12, "Steel", 0.1)
        spin(
            a + ".dial",
            j,
            (x, y, 22.7),
            [(5.66, 0), (5.7, 0.35), (5.7, 0.77), (5.14, 1.16), (5.14, 8.7), (4.86, 9.1), (4.48, 9.24)],
            "Machined",
            80,
        )
        ribs(a + ".splines", j, (x, y, 27.64), 5.13, 7.62, 44, 0.21, "Nickel")
        box(a + ".index", j, (x, y + 3.22, 31.955), (0.6, 2.12, 0.105), "Steel", 0.04)
        label(a + ".id", panel_root, (s * 21.45, -26.38, 21.08), "S" + str(n), 3.0, "Soft ink")
        plate(
            a + ".membrane", panel_root, (s * 39.6, -42.45, 19.87), 14.12, 25.94, 0.51, 2.37, "Gate", 0.18
        )
        label(a + ".slider id", panel_root, (s * 22.55, -53.0, 21.08), "S" + str(n + 2), 3.0, "Soft ink")
    for i, (x, y, t) in enumerate(BUTTONS):
        a = f"P.K{i + 1}"
        b = joint(a + "." + t, (x, y, 21.6), panel_root, "TZ", -0.42, (-0.48, 0), "U1")
        plate(a + ".rim", b, (x, y, 21.46), 13.28, 7.16, 1.63, 1.82, "Smoke", 0.3)
        plate(a + ".inlay", b, (x, y, 22.22), 12.49, 6.39, 0.44, 1.54, "Key", 0.11)
        label(a + ".type", b, (x, y, 22.49), t, 2.94 if t != "CRUISE" else 2.57, "Ink", thick=0.027)
    a = panel_root
    loft(
        "P30.Console rise",
        a,
        [
            (rect(0, -42.45, 44, 20.25, 8), 20.84),
            (rect(0, -42.45, 43.0, 19.45, 7.9), 21.96),
            (rect(0, -42.45, 40.5, 17.9, 7.5), 23.55),
            (rect(0, -42.45, 38.0, 14.0, 6.55), 24.1),
        ],
        "Piano",
        0.19,
    )
    for i in (-1, 1):
        x = i * 8.83
        n = "P.S3" if i < 0 else "P.S4"
        plate(n + ".slot", a, (x, -42.45, 24.15), 8.51, 14.2, 0.42, 1.83, "Deep", 0.12)
        j = joint(n + ".lever", (x, -42.45, 18.7), a, "X", i * 19, (-26, 26), "U1")
        cyl(n + ".roller", j, (x, -42.45, 18.7), 8.03, 6.94, "Graphite", 0.22, 56, "X")
        plate(n + ".paddle", j, (x, -42.45, 26.53), 6.56, 7.78, 2.58, 0.67, "Aluminum", 0.39)
        for k in range(6):
            box(n + f".tread{k}", j, (x, -45.49 + k * 1.21, 27.98), (6.73, 0.72, 0.63), "Machined", 0.17)
        for k in range(7):
            box(
                n + f".scale{k}",
                a,
                (i * 4.35, -48.12 + 1.89 * k, 24.18),
                (1.7 if k == 3 else 1.12, 0.37, 0.2),
                "Steel",
                0.064,
            )
    return panel_root
