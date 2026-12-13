"""Editable board mechanics and generic packages. No nets or board artwork."""

from core import (
    BASE,
    BOARDS,
    MATS,
    PARTS,
    Quaternion,
    ROUTES,
    V,
    add_ring,
    box,
    circ,
    cos,
    cyl,
    group,
    label,
    line,
    mesh,
    mirror,
    path,
    pi,
    radians,
    rect,
    ribs,
    ring,
    screw,
    sheet,
    sin,
    spin,
)
from console import BUTTONS
from housing import TRIMS


class Cluster:
    """Group repeated facets of ONE package in a mesh with material slots."""

    def __init__(self):
        self.v = []
        self.f = []
        self.m = []

    def block(self, p, size, mat, angle=0):
        x, y, z = p
        dx, dy, dz = (u * 0.5 for u in size)
        k = len(self.v)
        for a in (z - dz, z + dz):
            for u, v in ((-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy)):
                self.v.append((x + cos(angle) * u - sin(angle) * v, y + sin(angle) * u + cos(angle) * v, a))
        self.f.extend([(k + 3, k + 2, k + 1, k), (k + 4, k + 5, k + 6, k + 7)])
        add_ring(self.f, k, k + 4, 4)
        self.m.extend([mat] * 6)

    def make(self, name, g, p=None, edge=0):
        materials = list(dict.fromkeys(self.m))
        ob = mesh(name, g, self.v, self.f, materials[0], origin=p, edge=edge)
        for m in materials[1:]:
            ob.data.materials.append(MATS[m])
        if len(materials) > 1:
            ob.data.polygons.foreach_set("material_index", [materials.index(m) for m in self.m])
        return ob


class Board:
    def __init__(
        self, key, name, parent, z, outline, holes, slots=(), delta=(0, 0, -26), source="D4", h=1.4
    ):
        x0, x1 = min(x for x, y in outline), max(x for x, y in outline)
        y0, y1 = min(y for x, y in outline), max(y for x, y in outline)
        self.center = ((x0 + x1) / 2, (y0 + y1) / 2, z)
        self.z = z
        self.h = h
        self.p = key
        self.g = group(
            "PCB." + key + " | " + name,
            self.center,
            parent,
            "4" + key[0] + "  PCB | " + name,
            "B",
            source,
            delta,
            note="Observed outline class. Thickness, in-plane dimensions, holes and package heights estimated.",
        )
        self.g["board_id"] = key
        self.g["drilled_holes"] = len(holes)
        self.g["openings"] = len(slots)
        self.g["footprint_mm"] = [x1 - x0, y1 - y0, h]
        drills = [circ(x, y, r, 28) for x, y, r in holes]
        self.stock = sheet(
            key + ".FR4",
            self.g,
            outline,
            drills + list(slots),
            z + h / 2,
            z - h / 2,
            "FR4",
            0.004 if key == "3.Panel" else 0.06,
            side="FR4 edge",
        )
        for i, (x, y, r) in enumerate(holes):
            for sign in (-1, 1):
                ring(
                    f"{key}.eye{i:02}.{sign:+}",
                    self.g,
                    (x, y, z + sign * (h / 2 + 0.018)),
                    r + 0.524,
                    r,
                    0.04,
                    "Pad",
                    0,
                    28,
                )
        self.fp = {-1: Cluster(), 1: Cluster()}
        self.serial = 0
        self.unknown = group(
            key + " | occluded face",
            self.center,
            self.g,
            grade="C",
            evidence=source,
            note="Replaceable inferred interfaces only. No verified circuit information.",
        )
        self.s = -1
        self.layer(False)
        BOARDS[key] = self

    def layer(self, positive, unknown=False):
        self.s = 1 if positive else -1
        self.z0 = self.z + self.s * self.h * 0.5
        self.a = self.unknown if unknown else self.g
        return self

    def at(self, x, y, offset):
        return (x, y, self.z0 + self.s * offset)

    def tag(self, s):
        self.serial += 1
        return f"{self.p}.{self.serial:03} {s}"

    def block(self, name, x, y, w, h, d, mat, offset=0, edge=0.06, rot=0):
        return box(
            self.tag(name),
            self.a,
            self.at(x, y, offset + 0.5 * d),
            (w, h, d),
            mat,
            edge,
            Quaternion((0, 0, 1), radians(rot)),
        )

    def dot(self, name, x, y, r, d, mat, offset=0):
        return cyl(
            self.tag(name), self.a, self.at(x, y, offset + 0.5 * d), r, d, mat, min(0.05, d * 0.2), 24
        )

    def legend(self, text, x, y, size=1.0, offset=0.035, mat="Silk", ang=0):
        return label(
            self.tag("mark"),
            self.a,
            self.at(x, y, offset),
            text,
            size,
            mat,
            "Z" if self.s > 0 else "-Z",
            ang,
            0.012,
        )

    def outline(self, x, y, w, h, weight=0.106):
        for t in (-1, 1):
            self.fp[self.s].block(self.at(x + t * w / 2, y, 0.019), (weight, h, 0.026), "Silk")
            self.fp[self.s].block(self.at(x, y + t * h / 2, 0.019), (w + weight, weight, 0.026), "Silk")

    def passive(self, kind, x, y, ang=0, scale=1.0):
        dims = {
            "C": (1.66, 0.86, 0.78, "Mica"),
            "R": (1.52, 0.81, 0.42, "IC"),
            "X": (3.32, 2.25, 0.79, "Nickel"),
            "L": (3.17, 2.58, 1.36, "Ferrite"),
            "Q": (2.15, 1.37, 0.79, "IC"),
            "D": (1.78, 1.03, 0.65, "Ceramic"),
        }
        w, h, d, mat = dims[kind]
        w *= scale
        h *= scale
        d *= scale
        a = radians(ang)
        if ang % 180:
            self.outline(x, y, h + 0.24, w + 0.41)
        else:
            self.outline(x, y, w + 0.41, h + 0.24)
        pack = Cluster()
        pack.block(self.at(x, y, 0.12 + d / 2), (w * 0.704, h, d), mat, a)
        for sign in (-1, 1):
            u = x + sign * w * 0.431 * cos(a)
            v = y + sign * w * 0.431 * sin(a)
            pack.block(self.at(u, v, 0.095), (w * 0.33, h * 1.08, 0.16), "Pad", a)
            pack.block(self.at(u, v, d / 2 + 0.12), (w * 0.177, h, d * 0.94), "Pad", a)
        pack.make(
            self.tag(
                {
                    "C": "ceramic",
                    "R": "resistor form",
                    "L": "ferrite",
                    "D": "pale chip",
                    "Q": "chip",
                    "X": "can",
                }[kind]
            ),
            self.a,
            self.at(x, y, 0),
            0.031,
        )

    def smd(self, parts):
        for args in parts:
            self.passive(*args)

    def pkg(self, name, x, y, w, h, d, rows=0, pitch=0.5, quad=False, ink="", pin=True):
        self.outline(x, y, w + 1.7, h + 1.7)
        mark = self.tag(name)
        p = self.at(x, y, 0.23 + d * 0.5)
        body = box(mark, self.a, p, (w, h, d), "IC", min(0.21, d * 0.16))
        body["scope"] = "Package envelope. No functional or net attribution."
        if rows:
            pins = Cluster()
            for k in range(4) if quad else (0, 2):
                a = k * pi / 2
                r = (w if k % 2 == 0 else h) / 2
                for j in range(rows):
                    t = pitch * (j - (rows - 1) / 2)

                    def lead(dist, tall, width, depth):
                        pins.block(
                            self.at(x + dist * cos(a) - t * sin(a), y + t * cos(a) + dist * sin(a), tall),
                            (width, 0.53 * pitch, depth),
                            "Pad",
                            a,
                        )

                    lead(r + 0.56, 0.085, 0.72, 0.112)
                    lead(r + 0.31, 0.25 * d + 0.075, 0.143, 0.5 * d)
                    lead(r + 0.15, 0.5 * d + 0.04, 0.39, 0.137)
            pins.make(mark + ".leads", self.a, p, 0.024)
        if pin:
            self.dot(
                "pin 1",
                x + self.s * (0.58 - w / 2),
                y + h / 2 - 0.55,
                min(0.36, w * 0.064),
                0.03,
                "Screw",
                d + 0.24,
            )
        if ink:
            self.legend(ink, x, y, min(w * 0.15, 2.13), d + 0.26, "Steel")

    def socket(self, name, x, y, n, turn=0, pitch=1.25, wall=3.15):
        """U-shaped header with visible individual contacts. Pins are graphic."""
        cluster = Cluster()
        a = radians(turn)
        w = pitch * (n - 1) + 2.7
        h = 3.48

        def add(u, v, z, dx, dy, dz, m):
            cluster.block(
                self.at(x + u * cos(a) - v * sin(a), y + u * sin(a) + v * cos(a), z), (dx, dy, dz), m, a
            )

        add(0, 0, 0.37, w, h, 0.71, "Socket")
        add(0, 1.54, wall * 0.5 + 0.23, w, 0.41, wall - 0.36, "Socket")
        for s in (-1, 1):
            add(s * (w * 0.5 - 0.22), 0, wall * 0.5 + 0.23, 0.45, h, wall - 0.36, "Socket")
            add(s * (w * 0.5 - 0.85), -1.53, wall * 0.39 + 0.48, 1.48, 0.49, wall - 0.64, "Socket")
            add(s * (w * 0.5 + 0.13), 0, 0.19, 0.58, 1.72, 0.31, "Pad")
        for k in range(n):
            u = (k - (n - 1) * 0.5) * pitch
            add(u, 0.11, 0.35 + wall * 0.41, 0.33, 0.35, wall * 0.81 - 0.26, "Contact")
            add(u, 1.91, 0.14, 0.42, 0.81, 0.22, "Pad")
        if turn % 180:
            self.outline(x, y, h + 0.46, w + 0.75)
        else:
            self.outline(x, y, w + 0.75, h + 0.49)
        ob = cluster.make(self.tag(name), self.a, (x, y, self.z0), 0.048)
        ob["pin_count_visual"] = n
        return ob

    def tact(self, x, y, d=3.45, size=6.1, angle=0):
        self.block("tactile base", x, y, size, size, 1.99, "Graphite", 0.07, 0.24, angle)
        self.block("stamping", x, y, size - 0.31, size - 0.31, 0.39, "Nickel", 2.05, 0.115, angle)
        self.dot("plunger", x, y, size * 0.266, d - 2.4, "Gate", 2.4)
        for i in (-1, 1):
            for j in (-1, 1):
                a = radians(angle)
                dx = i * 0.339 * size
                dy = j * 0.339 * size
                self.dot(
                    "stake",
                    x + dx * cos(a) - dy * sin(a),
                    y + dx * sin(a) + dy * cos(a),
                    0.32,
                    0.13,
                    "Gate",
                    2.455,
                )

    def end(self):
        for s, t in self.fp.items():
            if t.v:
                ob = t.make(f"{self.p}.silk {s:+}", self.g, self.center)
                ob["scope"] = (
                    "Placement outlines, reconstructed from package extents. No invented designators."
                )
        if self.unknown.name not in [o.parent.name for o in PARTS.values() if o.parent]:
            self.unknown["scope"] = (
                "Unseen or unpopulated in reference. Intentionally left clear for future measurements."
            )
        return self


def controller(f):
    # Rear photo at D4 05:02 is mirrored relative to +X in this model.
    # Neck relief for the lower FPC and two flared corners at the upper trims.
    shape = mirror(
        [
            (0, 48.85),
            (29.7, 48.85),
            (29.7, 41.8),
            (20.1, 32.2),
            (20.1, -7.5),
            (17.6, -10.28),
            (5.1, -10.28),
            (3.35, -8.51),
            (0, -8.51),
        ]
    )
    drill = [(s * x, y, 1.09) for s in (-1, 1) for x, y in [(13.42, -2.61), (20.61, 36.89)]]
    m = Board("1.Main", "logic", f, 6.37, shape, drill, source="D4 P1 S1 M3 M4 R1", delta=(0, 6, -49))
    m.pkg("MCU | LQFP144", 0, 21.55, 20, 20, 1.4, 36, 0.5, True)
    m.legend("STM32F407", 0, 22.72, 2.19, 1.655, "Steel", -90)
    m.legend("ARM", -3.9, 22.0, 1.48, 1.655, "Screw", -90)
    m.pkg("storage envelope", 0.1, 0.46, 6.18, 8.11, 1.11, 0, pin=False)
    m.dot("index", 2.37, 3.68, 0.32, 0.075, "Screw", 1.334)
    # Only the end contacts seen in the package close-up.
    pins = Cluster()
    for s in (-1, 1):
        for j in range(6):
            pins.block(m.at(-2.03 + j * 0.815, 0.46 + s * 4.12, 0.17), (0.37, 0.72, 0.24), "Pad")
    pins.make("1.Main.storage lands", m.g, edge=0.042)
    m.socket("stacking socket", 0, 46.19, 14, pitch=0.76, wall=4.66)
    for s in (-1, 1):
        m.socket("toggle", s * 20.3, 46.8, 5, 180)
        m.socket("angled toggle", s * 26.63, 42.45, 3, 45 * s)
        m.socket("gimbal", s * 18.01, 5.35, 5, 90)
        m.socket("aux", s * 14.53, -7.45, 4, 180)
        m.socket("lower loom", s * 18.06, -1.93, 3, 90)
    m.socket("speaker", -17.9, 15.1, 2, -90)
    m.smd(
        [
            ("C", 14.97, 26.0, 90, 1.68),
            ("C", 14.91, 19.96, 90, 1.78),
            ("R", 14.62, 23.0, 0, 0.71),
            ("C", 13.0, 29.3),
            ("C", 15.0, 29.3),
            ("R", 13.21, 27.65),
            ("R", 13.0, 23.0),
            ("R", 14.47, 17.47),
            ("Q", 11.9, 9.78),
            ("R", 9.2, 9.3, 0, 0.8),
            ("C", 9.46, 7.99),
            ("C", 6.74, 8.9, 0, 0.74),
            ("R", 5.24, 6.4),
            ("R", 1.77, 6.4),
            ("C", -0.26, 6.4),
            ("R", -3.54, 6.9),
            ("C", -3.58, 9.3),
            ("R", 1.97, -5.04),
            ("C", -0.19, -5.11),
            ("X", -13.92, 17.01, 90, 0.98),
            ("C", -14.0, 20.95, 90),
            ("C", -13.82, 23.48, 90),
            ("C", -13.96, 26.53, 90),
            ("C", -13.95, 29.44, 90, 1.21),
            ("X", -13.57, 13.28, 0, 0.86),
            ("R", -15.75, 11.53, 0, 0.73),
            ("Q", -13.4, 10.92, 0, 0.7),
            ("C", -13.9, 8.74),
            ("C", 9.27, 34.88, 0, 1.72),
            ("C", 4.94, 34.88, 0, 1.72),
            ("R", -1.71, 34.22),
            ("R", -6.3, 34.22),
            ("R", -9.32, 34.22),
            ("C", -12.63, 34.22),
            ("Q", 14.65, 43.1, 90),
            ("R", 12.6, 42.95, 90, 0.78),
            ("C", 9.42, 43, 90, 1.6),
            ("C", -9.44, 43, 90, 1.6),
            ("Q", -14.48, 43.1, 90),
            ("R", -12.21, 42.98, 90, 0.78),
        ]
    )
    for x in (-13.2, -8.32, -3.35):
        m.pkg("upper package", x, 38.31, 2.36, 2.15, 0.91, 3, 0.64, pin=False)
    # R1 (09:05–09:06 and 10:00), green service sample with its display removed.
    m.layer(True)
    m.a = group(
        "1.Main | display side",
        m.center,
        m.g,
        grade="B",
        evidence="R1 M4",
        note="Matched green service board. Optical layout only. No claim of identical revision.",
    )
    for x, y in TRIMS:
        m.tact(x, y, 3.1, 6.21, 45.0)
    m.block("power switch", 0, -2.9, 5.24, 2.76, 1.74, "Steel", edge=0.2)
    m.block("power actuator", 0, -2.9, 3.41, 1.62, 0.94, "Ceramic", 1.73, 0.14)
    for x in (-4.55, 4.55):
        for y in (-1.96, -3.83):
            m.block("indicator", x, y, 1.71, 1.45, 0.87, "Ceramic", edge=0.11)
            m.block("lens", x, y, 1.21, 0.91, 0.13, "Pilot", 0.88, 0.045)
    m.block("OLED flex latch", 0, 21.31, 12.45, 3.87, 1.87, "Socket", edge=0.18)
    m.block("OLED retainer", 0, 19.28, 12.85, 1.39, 0.89, "Gate", 1.08)
    m.block("FPC latch", 13.27, -7.84, 11.95, 3.69, 1.96, "Socket")
    m.block("FPC retainer", 13.28, -9.1, 11.55, 1.03, 0.49, "Gate", 1.94)
    m.block("edge can", -18.35, -5.17, 3.65, 6.65, 2.57, "Zinc", edge=0.27)
    cyl("1.Main | barrel", m.a, m.at(-18.35, -9.75, 1.38), 1.19, 2.63, "Nickel", 0.08, 32, "Y")
    m.pkg("lower SO form", -15.5, 16.06, 3.35, 4.72, 1.26, 4, 1.18)
    m.pkg("upper SO form", 5.55, 29.8, 4.0, 3.04, 1.19, 4, 0.77)
    m.pkg("small package", -13.93, 27.66, 2.11, 1.83, 0.84, 3, 0.57)
    m.pkg("small package", -8.89, 31.5, 1.63, 2.13, 0.79, 3, 0.61)
    m.pkg("small package", -5.29, 31.2, 1.58, 1.99, 0.79, 3, 0.61)
    m.smd(
        [
            ("C", -14.05, 31.71, 0, 0.7),
            ("R", -14.05, 30.72, 0, 0.7),
            ("R", -14.05, 32.72, 0, 0.7),
            ("R", -9.82, 28.48),
            ("C", -10.7, 25.97, 90, 1.08),
            ("C", -8.98, 25.97, 90, 1.08),
            ("C", -10.7, 23.65, 90, 1.08),
            ("C", -8.98, 23.65, 90, 1.08),
            ("C", -9.75, 21.6, 0, 1.09),
            ("R", -15.91, 21.67, 0, 0.82),
            ("C", -2.38, 28.21, 90),
            ("R", -0.62, 30.44, 90),
            ("R", -0.57, 32.61, 0, 0.82),
            ("C", 1.83, 26.45, 90),
            ("C", 4.11, 26.61),
            ("R", -1.14, 26.4),
            ("R", -0.87, 35.61),
            ("R", -0.52, 37.39),
            ("Q", -6.12, 5.46, 90),
            ("C", -6.36, 2.59),
            ("R", -6.46, 0.34),
            ("R", -9.61, 0.54),
            ("C", -13.42, 0.19),
            ("Q", -16.08, 0.58),
            ("R", 9.13, 12.14),
            ("C", 10.32, 13.49),
            ("R", 13.12, 11.92, 90),
            ("R", -9.83, 12.71),
            ("C", -7.62, 11.54, 90, 0.8),
        ]
    )
    # White placement marks. No copied reference image, guessed net or fake reference designator.
    for i in range(2):
        w = 15.45 + 0.29 * i
        y = 18.62 - 0.78 * i
        t = 44.83 + 0.76 * i
        line(
            f"1.Main.display ink {i}",
            m.a,
            [
                m.at(x, v, 0.044)
                for x, v in [
                    (-9, y),
                    (-w + 0.64, y),
                    (-w, y + 0.68),
                    (-w, t - 0.62),
                    (-w + 0.61, t),
                    (w - 0.66, t),
                    (w, t - 0.69),
                    (w, y + 0.62),
                    (w - 0.62, y),
                    (9, y),
                ]
            ],
            0.084,
            "Silk",
            False,
            section=1,
        )
    pins = Cluster()
    for i in range(20):
        for y0 in (23.62, -5.71):
            pins.block(
                m.at((i - 9.5) * 0.486 + (13.27 if y0 < 0 else 0), y0, 0.16), (0.23, 1.49, 0.18), "Pad"
            )
    for s in (-1, 1):
        for i in range(5):
            m.outline(s * 14.33, 40.95 - i * 0.916, 1.94, 0.881, 0.103)
            pins.block(m.at(s * 14.33, 40.95 - i * 0.916, 0.064), (1.14, 0.43, 0.077), "Pad")
    pins.make("1.Main | display contacts", m.a)
    return m.end()


def topboard(f):
    shape = mirror(
        path(
            [
                (0, 51.75),
                (9, 51.75),
                ((11.44, 51.75), (12.45, 55.56), (12.54, 57.11), 5),
                (12.63, 59.65),
                (24.15, 59.65),
                (28.8, 54.07),
                (31.25, 51.45),
                (31.25, 39.83),
                ((31.25, 36.21), (28.9, 34.27), (25.91, 34.27), 9),
                (0, 34.27),
            ]
        )
    )
    a = Board(
        "2.IO",
        "upper deck",
        f,
        -1.45,
        shape,
        [(s * 26.59, 54.07, 1.16) for s in (-1, 1)],
        delta=(0, 38, -67),
        source="D4 P1 S1",
    )
    for i, (x, y, t) in enumerate([(28.44, 45.3, "2R2"), (-26.0, 40.06, "4R7"), (3.56, 44.25, "15R0")]):
        w, h, d = (4.15, 4.23, 2.33) if i < 2 else (4.85, 2.47, 0.88)
        a.outline(x, y, w + 0.66, h + 0.44)
        a.block("marked block", x, y, w, h, d, "Ferrite" if i < 2 else "IC", edge=0.18)
        a.legend(t, x, y, 1.42 if i < 2 else 1.16, d + 0.025, "Moulded" if i < 2 else "Silk")
    a.socket("rear RF", -4.9, 37.12, 5)
    a.socket("rear interface", 7.08, 37.12, 5)
    a.socket("upper harness", -8.94, 49.81, 2, 180)
    a.pkg("QFN", 23.38, 45.04, 3.87, 3.88, 1.04, 7, 0.5, True)
    a.pkg("power package", -23.53, 46.25, 3.91, 4.39, 1.44, 4, 0.95)
    a.pkg("controller", -13.69, 46.0, 2.52, 2.76, 0.96, 4, 0.6)
    a.pkg("small IC", 15.68, 45.05, 2.56, 3.41, 1.12, 4, 0.66)
    a.smd(
        [
            ("C", 28.7, 49.72),
            ("R", 26.52, 49.65),
            ("C", 23.41, 51.04, 90, 1.62),
            ("R", 20.49, 50.86, 90),
            ("D", 23.52, 56.19, 90),
            ("C", 18.33, 52.71, 90),
            ("C", 16.1, 51.61, 90, 1.14),
            ("C", 14.02, 51.64, 90),
            ("R", 18.26, 49.34),
            ("R", 20.39, 48.63),
            ("R", 19.56, 46.42, 0, 0.71),
            ("R", 19.52, 44.82, 0, 0.74),
            ("R", 19.57, 43.29, 0, 0.81),
            ("R", 18.25, 41.75),
            ("Q", 23.8, 39.41),
            ("R", 20.48, 39.45),
            ("C", 21.96, 37.8),
            ("R", 19.72, 37.83),
            ("C", 14.6, 39.0, 90, 1.15),
            ("C", 12.17, 43.68, 90),
            ("C", 10.33, 43.65, 90),
            ("C", 8.34, 43.56, 90),
            ("R", 7.89, 46.21),
            ("R", 10.0, 47.8),
            ("Q", 12.12, 49.35, 90),
            ("C", 5.07, 50.9, 0, 1.33),
            ("R", 2.0, 51.3),
            ("R", 2.0, 49.75),
            ("C", 0.1, 47.66, 90),
            ("R", 4.42, 47.45),
            ("C", -2.61, 45.0, 90, 1.61),
            ("R", -5.76, 45.48, 90),
            ("R", -7.54, 45.44, 90),
            ("R", -10.11, 45.73, 90),
            ("C", -12.77, 40.01, 90, 1.94),
            ("C", -16.22, 40.01, 90, 1.94),
            ("C", -19.69, 40.01, 90, 1.94),
            ("C", -15.91, 50.9, 90, 1.79),
            ("Q", -15.96, 55.88, 0, 1.48),
            ("C", -19.83, 54.29, 90, 1.87),
            ("C", -23.4, 54.29, 90, 1.87),
            ("R", -18.52, 48.31),
            ("R", -18.58, 46.75),
            ("C", -28.87, 47.72, 90),
            ("R", -28.77, 45.02, 90),
            ("R", -21.3, 50.53),
            ("R", -23.51, 50.52),
        ]
    )
    a.layer(True)
    a.block("USB rear case", 18.76, 56.24, 9.04, 6.54, 2.94, "Nickel", 0.12, 0.24)
    a.block("Jack case", -21.45, 54.33, 6.1, 9.95, 4.88, "Graphite", edge=0.34)
    a.block("upper tact", 0, 50.44, 5.28, 2.81, 1.77, "Ceramic", edge=0.15)
    a.dot("button", 0, 50.44, 0.77, 0.51, "Screw", 1.78)
    for i in range(3):
        a.block("trainer contact", -17.74, 51.59 + 2.83 * i, 1.59, 1.49, 1.83, "Contact", edge=0.065)
    a.smd([("C", 24.76, 51.84, 0, 0.8), ("R", 22.07, 50.72, 0, 0.79), ("R", 19.83, 50.72, 0, 0.78)])
    a.layer(True, True)
    a.block("Stack plug", 0, 46.19, 12.92, 3.21, 1.76, "Gate")
    return a.end()


def panelboard(fascia):
    edge = mirror(
        path(
            [
                (0, -19.12),
                ((2.31, -19.12), (3.85, -17.18), (3.85, -15.2), 7),
                (3.85, -12.65),
                (15.71, -12.65),
                ((17.11, -12.65), (17.57, -14.3), (18.25, -17.3), 6),
                ((19.24, -23.56), (21.99, -27.22), (28.08, -27.22), 9),
                (43.72, -27.22),
                ((45.35, -27.22), (46.18, -27.54), (46.18, -28.95), 6),
                (46.18, -52.9),
                ((46.18, -54.21), (45.57, -55.18), (43.41, -55.18), 7),
                (4.08, -55.18),
                (4.08, -53.25),
                ((4.08, -51.04), (2.53, -49.4), (0, -49.4), 9),
            ]
        )
    )
    holes = [(x, y, 1.38) for x, y in [(0, -23.5), (-25.84, -47.84), (25.84, -47.84)]]
    a = Board(
        "3.Panel",
        "six keys & sliders",
        fascia,
        9.55,
        edge,
        holes,
        [rect(13.44, -34.33, 14.41, 2.82, 1.4)],
        delta=(0, 0, -4),
        source="D1 D4 P1",
    )
    for k, x in enumerate((-5.49, 5.49)):
        for i in range(3):
            a.dot("through solder", x, -14.81 - i * 2.36, 0.86, 0.45, "Pad")
        a.dot("shoulder post", x * 2.35, -22.86, 1.4, 0.63, "Pad")
    for y in (-37.91, -40.55, -43.19):
        for x in (-2.8, 2.8):
            a.dot("slider pin", x, y, 0.92, 0.49, "Pad")
    for y in (-32.82, -47.53):
        a.dot("anchor", 0, y, 1.86, 0.79, "Pad")
    a.layer(True, True)
    for x, y, t in BUTTONS:
        a.tact(x, y, 5.15, 6.28)
        a.block("key stem", x, y, 6.76, 4.8, 3.94, "Delrin", 5.1, 0.52)
    for s in (-1, 1):
        a.block("rotary body", s * 12.98, -20.36, 9.08, 8.56, 5.61, "Screw", edge=0.68)
        a.dot("shaft nut", s * 12.98, -20.36, 4.06, 1.75, "Zinc", 5.68)
        a.block("slider cheek", s * 3.46, -42.27, 1.95, 13.45, 8.51, "POM", edge=0.34)
    a.block("slider card", 0, -42.1, 1.57, 13.68, 8.51, "FR4", edge=0.12)
    a.block("flex anchor", 13.4, -31.41, 12.82, 2.67, 1.6, "Socket", edge=0.28)
    return a.end()


def navigation(f):
    a = Board(
        "4.Encoder",
        "scroll & RTC",
        f,
        8.81,
        rect(62.2, -36.37, 22.57, 40.25, 6.31, 9),
        [(x, y, 1.09) for x, y in [(54.24, -54.03), (69.9, -42.97), (54.09, -28.68)]],
        [rect(61.76, -42.35, 11.98, 15.68, 0.38)],
        delta=(22, -13, -32),
    )
    a.socket("loom", 56.87, -19.21, 4, 180)
    a.dot("locator", 62.85, -20.23, 0.97, 0.11, "Pad")
    a.dot("locator", 66.75, -20.23, 0.97, 0.11, "Pad")
    a.dot("spring landing", 70.7, -29.92, 1.43, 0.39, "Pad")
    a.smd([("R", 54.11, -24.82), ("C", 54.11, -23.26)])
    t = group("4.Encoder | RTC holder", (63.4, -27.6, 7.0), a.g, grade="B", evidence="D4 S1")
    ring("4.Encoder.holder", t, (63.4, -27.62, 6.48), 6.98, 6.07, 2.97, "Mica", 0.23, 54)
    ribs("4.Encoder.ridges", t, (63.4, -27.62, 6.52), 6.91, 2.57, 32, 0.19, "Mica")
    cyl("4.Encoder.cell", t, (63.4, -27.62, 6.21), 6.04, 2.0, "Nickel", 0.14, 56)
    label("4.Encoder.type", t, (63.4, -27.62, 5.16), "CR1220", 2.12, "Screw", "-Z")
    label("4.Encoder.polarity", t, (63.4, -30.67, 5.16), "+", 2.06, "Screw", "-Z")
    box("4.Encoder.clip", t, (68.76, -27.62, 5.03), (1.46, 10.4, 0.47), "Brass", 0.12)
    a.layer(True, True)
    a.block("encoder body", 61.77, -31.81, 10.7, 4.98, 6.32, "Gate", edge=0.47)
    a.block("axle stay", 61.77, -51.65, 8.36, 2.41, 5.67, "Delrin", edge=0.38)
    for k in range(2):
        a.dot("bush", 54.21, -39.0 + k * 4.0, 0.9, 0.32, "Zinc")
    a.end()
    edge = path(
        [
            (-46.63, -26.18),
            (-47.28, -26.18),
            (-51.3, -31.29),
            (-74.38, -31.29),
            (-74.38, -53.65),
            ((-74.38, -55.72), (-73.31, -56.78), (-71.64, -56.78), 5),
            (-48.62, -56.78),
            ((-47.31, -56.78), (-46.63, -56.03), (-46.63, -54.21), 7),
        ]
    )
    k = Board(
        "5.Menu",
        "menu & power input",
        f,
        7.94,
        edge,
        [(-53.97, -53.56, 1.18), (-70.37, -41.72, 1.12)],
        delta=(-21, -18, -33),
        source="D4 P1 U4",
    )
    k.socket("speaker side", -66.8, -46.05, 4)
    k.socket("input", -64.8, -53.51, 2)
    k.socket("service", -59.74, -53.51, 2)
    k.block("battery socket", -49.67, -37.09, 5.57, 10.52, 4.19, "Socket", edge=0.47)
    k.block("battery mouth", -49.67, -37.09, 4.48, 8.57, 0.21, "Gate", 4.18, 0.08)
    k.layer(True, True)
    for y in (-42.35, -51.1):
        k.tact(-63.51, y, 5.95, 5.56)
    # The top key is occluded by the sounder in the inside photo.
    k.block("top key support", -61.04, -35.36, 8.04, 6.46, 2.7, "Delrin", edge=0.53)
    k.block("side actuator", -63.39, -33.55, 4.97, 3.47, 3.34, "POM", 2.71, 0.35)
    return a, k.end()


def sounder(f):
    x, y = -65.6, -21.65
    g = group("H40 • sounder", (x, y, 6), f, "37  Sounder", "B", "D4 P1", delta=(-32, -15, -36))
    spin(
        "H41.Enclosure",
        g,
        (x, y, -5.36),
        [
            (10.33, -5.5),
            (12.44, -5),
            (13.01, -4.33),
            (13.24, -3.53),
            (13.24, 6.89),
            (13.42, 7.29),
            (13.42, 10.27),
            (12.66, 10.96),
        ],
        "Graphite",
        64,
    )
    ring("H42.Acoustic gasket", g, (x, y, 10.74), 9.02, 7.85, 10.29, "Foam", 0.31, 56)
    cyl("H43.Diaphragm", g, (x, y, 5.87), 7.72, 0.43, "Screw", 0.2, 52)
    ring("H44.Suspension", g, (x, y, 6.15), 7.52, 6.23, 0.48, "Gate", 0.2, 52)
    for s in (-1, 1):
        xx = x + 15.08 * s
        yy = y - s * 2.3
        sheet(
            f"H45.Ear {s:+}",
            g,
            rect(xx - s * 0.86, yy, 8.03, 5.98, 2.97),
            [circ(xx, yy, 1.21, 24)],
            1.78,
            -0.88,
            "Graphite",
            0.21,
        )
        screw(f"H46.Sounder {s:+}", g, (xx, yy, -0.89), 1.89, "-Z", length=7)
        ring(f"H47.Post {s:+}", f, (xx, yy, 8.91), 1.75, 1.05, 14.24, "Edge", 0.11)
    return g


def rear_boards(b):
    # D3 03:53 looks from the open front into the rear housing. +X is right.
    r = Board(
        "6.RF",
        "RF",
        b,
        -21.8,
        rect(0, 31.65, 44.65, 27.16, 2.31, 9),
        [(0, 20.19, 1.11)],
        source="D3",
        delta=(0, 24, 18),
    )
    r.layer(True)
    r.block("shield", -9.07, 33.84, 16.21, 10.54, 2.36, "Zinc", edge=0.38)
    r.legend("AION", -9.07, 32.18, 2.45, 2.405, "Screw", 180)
    r.legend("JUMPER-ELRS 2.4", -9.07, 35.56, 1.23, 2.405, "Screw", 180)
    r.pkg("square IC", 3.78, 31.81, 6.53, 6.52, 1.14, 0)
    r.dot("coax base", -16.94, 41.47, 1.82, 0.41, "Ceramic")
    ring("6.RF.Coax", r.g, r.at(-16.94, 41.47, 0.91), 1.16, 0.71, 1.17, "Brass", 0.09, 32)
    r.dot("centre contact", -16.94, 41.47, 0.27, 1.1, "Contact")
    r.socket("five way", 9.26, 21.03, 5, 180)
    r.block("ferrite", -15.26, 21.31, 3.91, 4.09, 2.31, "Ferrite", edge=0.15)
    r.legend("2R2", -15.26, 21.31, 1.54, 2.35, "Moulded", 180)
    r.smd(
        [
            ("C", -19.57, 22.1, 90, 1.86),
            ("C", -10.16, 25.3, 0, 1.48),
            ("R", -11.83, 21.66),
            ("Q", -7.36, 21.4, 0, 1.28),
            ("C", -4.47, 23.86, 90),
            ("C", -1.55, 24.37, 90, 1.39),
            ("Q", 5.23, 25.55, 0, 0.97),
            ("R", 2.18, 26.1),
            ("R", 9.46, 29.09),
            ("Q", 11.18, 31.73, 90),
            ("C", 9.69, 34.46),
            ("R", 8.85, 36.26),
            ("C", 7.91, 38.17),
            ("R", 8.32, 40.52),
            ("C", -4.56, 41.97),
            ("R", -1.23, 41.96),
        ]
    )
    r.layer(False, True)
    r.block("thermal interface", -8.0, 33.21, 21.9, 16.96, 4.08, "Foam", edge=0.35)
    r.end()
    a = Board(
        "7.Ext",
        "rear interface",
        b,
        -18.57,
        rect(0, 1.6, 45.9, 12.97, 1.02),
        [(s * 20, 1.6 - s * 2.82, 1.1) for s in (-1, 1)],
        source="D3 S2",
        delta=(0, -3, 23),
    )
    a.layer(True)
    a.socket("power lead", 19.02, 4.88, 2)
    a.socket("five way", -7.28, 3.59, 5)
    a.smd([("R", 14.32, 5.04), ("Q", 8.17, 5.51), ("C", 4.38, 5.61), ("R", 1.85, 4.48, 90)])
    for x in (5.61, 10.61):
        a.dot("power landing", x, 0.72, 1.29, 0.88, "Pad")
    a.layer(False)
    # Twin sockets visible when the removable cover comes off.
    a.block("XT30 body", 8.1, 1.61, 10.29, 5.44, 5.48, "Sun", edge=0.79)
    for k, x in enumerate((5.65, 10.55)):
        ring(f"7.Ext.Shroud{k}", a.g, a.at(x, 1.61, 6.11), 2.23, 1.46, 2.06, "Sun", 0.12, 36)
        ring(f"7.Ext.Brass{k}", a.g, a.at(x, 1.61, 6.13), 1.41, 1.04, 1.74, "Brass", 0.13, 36)
        a.dot("bore", x, 1.61, 1.11, 0.12, "Screw", 5.54)
    a.socket("external five way", -8.22, 1.61, 5, 180, wall=5.95)
    a.block("locator", -8.22, 1.62, 8.8, 4.17, 2.18, "Socket")
    a.end()
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        p = "8.Left" if s < 0 else "9.Right"

        def pt(x, y):
            return (x * s, 47.27 + y - (x - 67.2) * 0.128)

        outline = [pt(x, y) for x, y in rect(68.1, 0, 34.37, 12.82, 1.96, 6)]
        holes = [
            (*pt(x, y), q) for x, y, q in [(53.08, 3.83, 0.91), (82.36, 2.03, 1.01), (75.27, 3.64, 1.62)]
        ]
        m = Board(
            p, "shoulder " + side, b, -11.14, outline, holes, source="D3 S1", delta=(s * 15, 14, 14), h=1.19
        )
        m.layer(True)
        m.socket("shoulder loom", *pt(55.16, -3.53), 4, 180)
        for i in range(3):
            m.dot("wheel pins", *pt(64, -2.85 + i * 2.45), 0.82, 0.66, "Pad")
        for i in (-1, 1):
            m.dot("anchor", *pt(69.76, i * 4.46), 1.05, 0.71, "Pad")
        m.dot("switch pin", *pt(76.74, -2.52), 0.71, 0.51, "Pad")
        m.dot("switch pin", *pt(79.38, -2.52), 0.71, 0.51, "Pad")
        m.layer(False, True)
        m.block("wheel body", s * 66.62, 53.15, 10.66, 7.63, 6.23, "Screw", edge=0.49)
        m.block("push switch", s * 75.74, 51.76, 5.81, 6.52, 5.74, "Delrin", edge=0.63)
        m.end()
    return r, a


def fixings(f, b):
    for key, board in BOARDS.items():
        i = int(key[0])
        side = 1 if i >= 6 else -1
        if i == 3:
            host = board.g.parent
        else:
            host = b if side > 0 else f
        g = group(
            key + " | hardware",
            board.center,
            host,
            "38  Board supports" if i < 6 else "29  Board supports",
            "B",
            evidence="D4 D3 P1",
            delta=tuple(V(ROUTES[board.g.name]) + V((0, 0, side * 7))),
        )
        eyelets = [v for v in board.g.children if ".eye" in v.name and v.name.endswith(".+1")]
        for j, eye in enumerate(eyelets):
            if i >= 8 and j == 2:
                continue
            x, y, _ = BASE[eye.name].translation
            z = board.z + side * board.h / 2
            r = 1.65 if i < 8 else 1.44
            screw(
                f"{key}.s{j}",
                g,
                (x, y, z + side * 0.161),
                r,
                "Z" if side == 1 else "-Z",
                "Zinc",
                length=4.1,
            )
            to = {
                1: 13.025,
                2: 15.94,
                3: 19.31,
                4: 15.94,
                5: 15.94,
                6: -26.7,
                7: -24.83,
                8: -27.97,
                9: -27.97,
            }[i]
            start = board.z - side * (board.h / 2 + 0.044)
            if i != 7:
                ring(
                    f"{key}.post{j}",
                    host,
                    (x, y, (to + start) / 2),
                    2.03,
                    0.92,
                    abs(to - start),
                    "Edge" if i != 3 else "Piano",
                    0.11,
                    32,
                )
