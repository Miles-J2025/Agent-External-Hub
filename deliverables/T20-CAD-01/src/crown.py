"""SMA whip, switches and crown fittings of the June sample, U1 / U2 / U3."""

from core import (
    BASE,
    M,
    REST,
    V,
    axisq,
    box,
    cyl,
    group,
    joint,
    label,
    loft,
    plate,
    rect,
    ribs,
    ring,
    sheet,
    spin,
)
from housing import front


def switch(parent, s, top):
    x = s * (83.1 if top else 69.4)
    y = 59.46 if top else 53.7
    z = 0.0 if top else front(x, y)
    axis = V((s * 0.31, 0.95, 0.06) if top else (s * 0.105, 0.195, 0.976)).normalized()
    q = axisq(axis)
    origin = V((x, y, z))
    name = (("SA", "SB") if top else ("SC", "SD"))[s > 0]

    def at(t):
        return origin + axis * t

    a = group(
        "T." + name,
        at(-3),
        parent,
        "35  Switches",
        "A",
        "U1 D4",
        delta=None,
        note="Retained in cowl in the diagram. Nut and washer on the outside.",
    )
    box(name + " | body", a, at(-7.74), (6.9, 11.25, 10.9), "Red", 0.67, q)
    box(name + " | cage", a, at(-2.82), (7.1, 11.42, 1.45), "Zinc", 0.37, q)
    for i in (-1, 0, 1):
        offset = q @ V((0, 3 * i, 0))
        box(name + f" | tab{i:+}", a, at(-14.1) + offset, (1.22, 1.24, 2.45), "Pad", 0.14, q)
        if i != 1 or not top:
            cyl(name + f" | tin{i:+}", a, at(-15.11) + offset, 1.05, 1.3, "Nickel", 0.35, 16, q)
    cyl(name + " | collar", a, at(0.46), 3.11, 5.85, "Nickel", 0.15, 48, q)
    ring(name + " | gasket", a, at(0.78), 5.12, 3.11, 1.4, "Gate", 0.13, 64, q)
    spin(
        name + " | nut",
        a,
        at(1.55),
        [
            (4.36, 0),
            (4.48, 0.22),
            (4.33, 1.7),
            (3.57, 3.3),
            (3.12, 3.62),
            (2.08, 3.62),
            (2.0, 3.1),
            (2.0, 0),
        ],
        "Nickel",
        56,
        q,
        loop=True,
    )
    ring(name + " | mouth", a, at(5.0), 2.39, 1.72, 0.51, "Deep", 0.09, 40, q)
    l = joint(
        name + " | throw",
        at(4.45),
        a,
        "X",
        -19 if s > 0 else 19,
        (-20, 20),
        "U1 U3",
        "Local X at the mouth, illustrative throw.",
    )
    # Local basis aligns the lever length with the inclined socket axis.
    l.rotation_euler = q.to_euler()
    BASE[l.name] = M.Translation(at(4.45)) @ q.to_matrix().to_4x4()
    REST[l.name] = l.matrix_basis.copy()
    h = 11.5 if top else 14.5
    cyl(name + " | neck", l, at(6.11), 1.16, 4.1, "Nickel", 0.15, 32, q)
    rings = [
        (rect(0, 0, w, t, r, 5), z0)
        for z0, w, t, r in [
            (0, 2.53, 2.36, 1.0),
            (2, 2.95, 1.42, 0.48),
            (h - 0.46, 5.42, 1.28, 0.29),
            (h, 5.21, 1.16, 0.28),
        ]
    ]
    ob = loft(name + " | blade", l, rings, "Machined", 0.085, origin=(0, 0, 0))
    ob.location = (0, 0, 2.43)
    ob.rotation_euler = (0, 0, 0)
    tx = s * (80.7 if top else 65.6)
    ty = 53.22 if top else 47.5
    normal = V(
        (front(tx - 0.5, ty) - front(tx + 0.5, ty), front(tx, ty - 0.5) - front(tx, ty + 0.5), 1)
    ).normalized()
    label(
        name + " | relief",
        parent,
        (tx, ty, front(tx, ty) + 0.21),
        name,
        2.79,
        "Moulded",
        axis=normal,
        thick=0.085,
    )


def crown(f, b):
    c = group("T • crown", (0, 59.1, 4), f, "36  Deck & antenna", "A", "U1 U2 U3 D2", delta=(0, 32, 0))
    # Raised tongue on the front edge, extending over both top jacks.
    plate("T01.Deck flange", c, (0, 55.03, 17.6), 116, 10.62, 1.95, 4.87, "Edge", 0.34, 10)
    plate("T02.Deck", c, (0, 58.98, 4.38), 61.3, 10.46, 27.85, 3.97, "Edge", 0.89, 8)
    plate("T03.Saddle", c, (0, 58.39, 18.33), 46.75, 10.88, 4.6, 2.44, "Graphite", 0.81)
    label("T04.Mark", c, (0, 58.15, 20.68), "T20", 6.65, "Moulded", thick=0.13)
    for i in (-1, 1):
        box(f"T05.Notch {i:+}", c, (i * 10.15, 50.58, 18.13), (4.0, 1.0, 0.74), "Deep", 0.22)
        cyl(f"T06.Blanking plug {i:+}", c, (i * 47, 59.23, 0.44), 4.81, 1.76, "Graphite", 0.32, 48, "Y")
    # Outside mouths. The matching PCB sockets are separate on the daughterboard.
    t = group("T08.USB-C mouth", (18.75, 64.32, 1.08), c, grade="A", evidence="U3 D4")
    ring("T09.Trainer seat", c, (-21.45, 64.36, 0.0), 3.46, 2.68, 0.77, "Graphite", 0.14, 52, "Y")
    ring("T10.Trainer bush", c, (-21.45, 64.75, 0), 2.69, 1.87, 0.97, "Screw", 0.11, 52, "Y")
    cyl("T11.Trainer bore", c, (-21.45, 64.25, 0), 1.88, 0.19, "Deep", 0, 40, "Y")
    plate("T12.USB seat", t, (18.75, 64.26, 1.08), 10.7, 4.92, 0.26, 2.31, "Gate", 0.058, 9, "Y")
    outer = rect(0, 0, 9.27, 3.52, 1.71, 10)
    inner = rect(0, 0, 8.53, 2.88, 1.38, 10)
    lip = sheet("T13.USB shroud", t, outer, [inner], 0.66, -0.66, "Nickel", 0.063, "Y", origin=(0, 0, 0))
    lip.location = (0, 0.1, 0)
    plate("T14.USB tongue", t, (18.75, 64.75, 1.08), 6.53, 0.81, 0.57, 0.26, "Delrin", 0.091, 6, "Y")
    for i in range(12):
        box(f"T15.Contact {i:02}", t, (16 + i * 0.5, 65.05, 1.16), (0.21, 0.08, 0.31), "Contact", 0.03)
    for s in (-1, 1):
        switch(f, s, False)
        switch(f, s, True)
    # RF connector and the detachable hinged rod, as worn at U1 11:22.
    cyl("T20.SMA boss", c, (0, 64.23, 7.42), 5.15, 1.87, "Graphite", 0.39, 52, "Y")
    cyl("T21.SMA nut", c, (0, 66.23, 7.42), 4.92, 2.35, "Brass", 0.24, 6, "Y")
    cyl("T22.SMA barrel", c, (0, 68.98, 7.42), 3.24, 4.5, "Brass", 0.18, 48, "Y")
    for i in range(6):
        ring(f"T23.Thread {i}", c, (0, 67.83 + i * 0.55, 7.42), 3.52, 3.18, 0.28, "Brass", 0.07, 44, "Y")
    a = group("T24 • whip", (0, 68.35, 7.42), c, grade="A", evidence="U1 U2", delta=(0, 21, 0))
    spin(
        "T25.Ferrule",
        a,
        (0, 68.1, 7.42),
        [
            (5, 0),
            (5.26, 0.42),
            (5.26, 6.48),
            (4.81, 7.07),
            (4.55, 7.35),
            (4.55, 21.77),
            (4.24, 22.21),
            (1.24, 22.21),
            (1.24, 4.45),
            (3.63, 4.45),
            (3.63, 0),
        ],
        "Graphite",
        56,
        "Y",
        loop=True,
    )
    ribs("T26.Flutes", a, (0, 71.74, 7.42), 5.24, 5.4, 57, 0.13, "Gate", "Y")
    for s in (-1, 1):
        ring(f"T27.Cheek {s:+}", a, (0, 95.2, 7.42 + s * 3.45), 4.83, 1.33, 2.47, "Gate", 0.19, 52)
        plate(f"T27.Bridge {s:+}", a, (0, 91.38, 7.42 + s * 3.22), 6.37, 4.33, 2.01, 0.92, "Graphite", 0.23)
    cyl("T28.Pivot", a, (0, 95.2, 7.42), 1.265, 9.79, "Steel", 0.13, 28)
    j = joint(
        "T29 | fold",
        (0, 95.2, 7.42),
        a,
        "Z",
        45,
        (0, 90),
        "U1 U2",
        "Positive rotation unfolds the rod toward +Y.",
    )
    ring("T29.Drum", j, (0, 95.2, 7.42), 4.28, 1.39, 4.16, "Graphite", 0.18, 52)
    plate("T29.Tongue", j, (3.97, 95.2, 7.42), 4.81, 5.48, 4.09, 0.96, "Graphite", 0.16)
    spin(
        "T30.Whip tube",
        j,
        (0, 95.2, 7.42),
        [
            (3.52, 4.92),
            (4.44, 5.25),
            (4.58, 6.02),
            (4.67, 16.4),
            (4.46, 16.85),
            (4.36, 17.42),
            (4.58, 18.12),
            (4.34, 50.7),
            (4.18, 51.1),
            (4.16, 52.7),
            (4.41, 53.1),
            (4.41, 58.82),
            (4.28, 60.12),
            (3.9, 61.23),
            (3.15, 62.38),
            (2.1, 63.12),
            (0.68, 63.59),
        ],
        "Graphite",
        56,
        "X",
    )
    for i in range(2):
        ring(f"T31.Band {i}", j, (51.2 + i * 1.4, 95.2, 7.42), 4.38, 4.16, 0.32, "Gate", 0.062, 52, "X")
    return c
