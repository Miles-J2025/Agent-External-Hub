"""T20 enclosure, grip wraps, service ports and removable packs."""

from math import exp
from core import (
    PARTS,
    V,
    add_ring,
    circ,
    cos,
    densify,
    ease,
    group,
    hypot,
    mesh,
    mirror,
    path,
    pi,
    rect,
    sheet,
    sin,
    triangulate,
)

GX, GY = 52.0, 14.0
TRIMS = [(-24.3, 41.25), (24.3, 41.25), (-13.0, 6.8), (13.0, 6.8)]
SCH = [(-69.4, 53.7), (69.4, 53.7)]
DISPLAY = (0, 33.7)
SCREWS = [
    (s * x, y) for s in (-1, 1) for x, y in [(6.8, 55), (33.8, 53.6), (83, 27.7), (83, -32), (37.5, -58.02)]
]
FASCIA = [(s * x, y) for s in (-1, 1) for x, y in [(54, -31.4), (54, -53.7)]] + [(0, -14.9), (0, -53.7)]


def outer(d):
    # Broad shoulder, two crowns over the toggle seats and a clipped bottom.
    # Same vertex correspondence in draft, fillet and shell return.
    h = 58.8 - d
    y = -64.1 + min(d, 3.05)
    a = 92.5 - d
    half = path(
        [
            (0, h),
            (56, h),
            ((61, h), (60.5, 63.35 - d), (67.1, 63.35 - d), 15),
            ((71, 63.35 - d), (77, 61.6 - d), (81.4 - 0.36 * d, 60.0 - d), 10),
            ((87.4 - 0.52 * d, 58.5 - d), (89.7 - d, 57.5 - d), (90 - d, 51 - 0.38 * d), 12),
            ((91.8 - d, 30), (a, 14), (a, -11), 35),
            ((a, -25), (a - 0.33, -34), (a - 1, -41.9 + 0.4 * d), 19),
            (
                (a - 1.4, -49 + 0.4 * d),
                (88.7 - d, -52.2 + 0.45 * d),
                (83.7 - 0.86 * d, -55.1 + 0.44 * d),
                13,
            ),
            (
                (78.3 - 0.85 * d, -58.6 + 0.45 * d),
                (70.6 - 0.52 * d, -62 + 0.46 * d),
                (65.1 - 0.4 * d, y + 0.66),
                11,
            ),
            ((63.4 - 0.37 * d, y + 0.18), (62 - 0.3 * d, y), (59.9 - 0.2 * d, y), 6),
            (0, y),
        ]
    )
    # Sample the two long deck edges too. A single chord would cut across the
    # changing grip depth and intrude on the heatsink at each shoulder.
    half[1:1] = [(56.0 * i / 44, h) for i in range(1, 44)]
    half[-1:-1] = [((59.9 - 0.2 * d) * (1 - i / 48), y) for i in range(1, 48)]
    return mirror(half)


def panel(d=0):
    # Recess outline, with riser for the pots.
    h = -11.4 + d
    a = 61.0 + d
    y = -57.6 - d
    outline = mirror(
        path(
            [
                (0, h),
                (12.6, h),
                ((19.2 + d, h), (20 + d, -16.6), (21.8 + d, -20.2), 12),
                ((23.2 + d, -24.5 + d), (25 + d, -26.3 + d), (30.5 + d, -26.3 + d), 10),
                (55.6, -26.3 + d),
                ((59.0, -26.3 + d), (a, -28.0), (a, -31.45), 7),
                (a, -52.35),
                ((a, -55.9), (59, y), (55.7, y), 7),
                (0, y),
            ]
        )
    )

    if d > 0:
        k = next(k for k, (x, v) in enumerate(outline) if abs(x - a) < 0.01 and abs(v + 31.45) < 0.01)
        outline[k + 1 : k + 1] = [
            (a, -32.95),
            (67.75 + d, -33.04),
            (68.07 + d, -33.55),
            (68.07 + d, -51.25),
            (67.68 + d, -51.66),
            (a, -51.8),
        ]
        k = next(k for k, (x, v) in enumerate(outline) if abs(x + a) < 0.01 and abs(v + 52.35) < 0.01)
        outline[k + 1 : k + 1] = [(-68.36 - d, -52.35), (-68.36 - d, -32.1), (-a, -32.1)]
    if d <= 0:
        for direction in (-1, 1):
            i = next(
                i
                for i, (x, y) in enumerate(outline)
                if abs(x - direction * a) < 0.0001
                and abs(y - (-52.35 if direction < 0 else -31.45)) < 0.0001
            )
            if direction > 0:
                add = [
                    (a, -34.5),
                    (60.45, -35.0),
                    (56.35, -35.0),
                    (56.0, -35.42),
                    (56.0, -49.36),
                    (56.4, -49.8),
                    (60.5, -49.8),
                    (a, -50.3),
                ]
            else:
                add = []
                for cy in (-51.1, -42.35, -33.6):
                    for x1, y1 in [(-60.48, -2.52), (-58.23, -0.51), (-58.23, 0.51), (-60.48, 2.52)]:
                        if -52.2 < cy + y1 < -31.54:
                            add.append((x1, cy + y1))
            outline[i + 1 : i + 1] = add
    return outline


def front(x, y):
    rad = hypot(abs(x) - GX, y - GY)
    mound = 8.65 * exp(-(((rad - 27.0) / 9.1) ** 2))
    return (
        17.8
        + mound * ease((abs(x) - 15.85) / 10) * ease((y + 26.0) / 7.6)
        + 0.65 * ease((abs(x) - 62) / 27) * ease((y + 53) / 17)
    )


def back(x, y):
    u = abs(x)
    return (
        -27.1
        - 10.8 * ease((u - 34.0) / 23.0) * (1 - 0.35 * ease((y - 31) / 21.0))
        + 3.95 * ease((u - 74) / 15.5)
        + 2.55 * ease((-y - 39) / 19) * ease((u - 43) / 17)
    )


def vents(s):
    return [
        rect(
            s * (62.8 + u * cos(0.34) - v * sin(0.34)),
            -20.25 + u * sin(0.34) + v,
            w,
            1.32,
            0.66,
            5,
            s * 0.34,
        )
        for u, v, w in [
            (-3.8, 2.46, 4),
            (2.0, 2.46, 4.5),
            (-6, 0, 3.45),
            (-0.4, 0, 5),
            (5.5, 0, 3.55),
            (-3.9, -2.46, 4),
            (2.1, -2.46, 4.55),
        ]
    ]


def apertures(face):
    if face:
        holes = [circ(s * GX, GY, 28.35, 144) for s in (-1, 1)]
        holes.extend(
            [
                rect(*DISPLAY, 34.35, 18.35, 1.55, 8),
                circ(0, 15.0, 5.66, 64),
                rect(0, -2.9, 19.55, 7.8, 3.89, 10),
                panel(0.1),
            ]
        )
        holes.extend(circ(x, y, 2.79, 42) for x, y in TRIMS)
        holes.extend(circ(x, y, 3.4, 42) for x, y in SCH)
        holes += vents(-1) + vents(1)

    else:
        holes = [
            rect(0, -34.2, 96.6, 52.5, 2.25, 8),
            rect(0, 31.3, 55.8, 41.75, 4.0, 9),
            rect(0, 1.6, 51.2, 13.25, 2.5, 7),
        ]
        holes.extend(circ(x, y, 2.02, 24) for x, y in SCREWS if abs(x) == 83)
    return holes


def skin(parent, face):
    """Closed, two-sided moulding. Both well returns are part of the front mesh."""
    fn = front if face else back
    s = 1 if face else -1
    mm = 4.65 if face else 6.0
    outline = outer(mm)
    holes = [h if face and i < 2 else densify(h) for i, h in enumerate(apertures(face))]
    loops = [outline] + holes
    seeds = []
    if face:
        for dx in (-GX, GX):
            for rad in [29.2, 30.25, 31.5, 33.0, 35.0, 37.0, 39.0]:
                seeds.extend(circ(dx, GY, rad, 144))
    points, tris = triangulate(loops, 1.43 if face else 1.75, seeds)
    n = len(points)
    vs = [(x, y, fn(x, y) - s * d) for d in (0.0, 1.85) for x, y in points]
    fs = tris + [tuple(j + n for j in t[::-1]) for t in tris]
    k = len(outline)
    for i, h in enumerate(holes):
        if face and i < 2:
            dx = (-GX, GX)[i]
            prev = k
            for rad, z in [
                (27.88, 26.29),
                (27.33, 26.07),
                (27.03, 25.56),
                (26.95, 25.12),
                (25.66, 18.05),
                (25.45, 16.25),
                (25.39, 14.76),
                (25.52, 14.25),
                (25.91, 14.06),
                (27.0, 14.06),
                (27.33, 14.35),
                (27.52, 16.95),
                (28.07, 21.68),
                (28.35, 24.21),
            ]:
                j = len(vs)
                vs.extend((x, y, z) for x, y in circ(dx, GY, rad, len(h)))
                add_ring(fs, prev, j, len(h))
                prev = j
            add_ring(fs, prev, k + n, len(h))
        else:
            add_ring(fs, k, n + k, len(h))
        k += len(h)
    prev = 0
    # Tangent-continuous roll out to the split, a small reveal and the inner wall.
    radius = mm - 0.45
    for j in range(1, 14):
        t = pi * 0.5 * j / 13
        u = mm - radius * sin(t)
        i = len(vs)
        for (x, y), (a, b) in zip(outer(u), outline):
            vs.append((x, y, fn(a, b) - s * (radius + (3.5 if not face else 0)) * (1 - cos(t))))
        add_ring(fs, prev, i, len(outline))
        prev = i
    for u, h in [
        (0.085, 1.35),
        (0.12, 0.73),
        (0.28, 0.36),
        (0.55, 0.18),
        (1.82, 0.18),
        (2.04, 0.38),
        (2.15, 1.35),
    ]:
        i = len(vs)
        vs.extend((x, y, s * h) for x, y in outer(u))
        add_ring(fs, prev, i, len(outline))
        prev = i
    for j in range(13, -1, -1):
        t = pi * 0.5 * j / 14
        u = mm - (radius - 1.85) * sin(t)
        i = len(vs)
        if j == 0:
            i = n
        else:
            for (x, y), (a, b) in zip(outer(u), outline):
                vs.append(
                    (
                        x,
                        y,
                        fn(a, b) - s * (1.85 + (radius - 1.85 + (3.5 if not face else 0)) * (1 - cos(t))),
                    )
                )
        add_ring(fs, prev, i, len(outline))
        prev = i
    return mesh(
        "F01.Front tub" if face else "B01.Rear tub",
        parent,
        vs,
        fs,
        "Marine ABS",
        (0, 0, 0),
        smooth=True,
        repair=True,
        sharp=42,
    )


def finish_normals():
    """Fair highlights around the two wells without moving mounting surfaces.

    A constrained triangulation can make a ridge look stepped under a strip
    light. Average normals over smooth neighbours, leaving hard splits alone.
    """
    for key in ("F01.Front tub", "B01.Rear tub"):
        data = PARTS[key].data
        normals = [v.normal.copy() for v in data.vertices]
        neighbours = [[] for _ in normals]
        protected = set()
        for edge in data.edges:
            a, b = edge.vertices
            if edge.use_edge_sharp or normals[a].dot(normals[b]) < 0.75:
                protected.update((a, b))
            if (data.vertices[a].co - data.vertices[b].co).length < 2.52:
                neighbours[a].append(b)
                neighbours[b].append(a)
        for p in data.polygons:
            if not p.use_smooth:
                protected.update(p.vertices)
        free = [i for i, adj in enumerate(neighbours) if i not in protected and len(adj) >= 3]
        for _ in range(4):
            update = normals.copy()
            for i in free:
                around = V((0, 0, 0))
                for j in neighbours[i]:
                    if j not in protected:
                        around += normals[j]
                if around.length_squared > 0.1:
                    update[i] = normals[i].lerp(around.normalized(), 0.48).normalized()
            normals = update
        # Keep the original corner normals on apertures and the well returns.
        # Only the outer shoulder roll needs fairing. Per-vertex assignment
        # would collapse the split normals at a sharp edge.
        target = {}
        for i in free:
            vertex = data.vertices[i]
            x, y, z = vertex.co
            w = ease((abs(x) - 80.0) / 6.0)
            if key.startswith("B"):
                w = max(w, ease((abs(x) - 52.0) / 10.0) * ease((-y - 41.0) / 8.0))
            if w > 0 and normals[i].dot(vertex.normal) > 0.97:
                target[i] = vertex.normal.lerp(normals[i], w).normalized()
        old = [n.vector.copy() for n in data.corner_normals]
        split = [target.get(loop.vertex_index, n) for loop, n in zip(data.loops, old)]
        data.normals_split_custom_set(split)
        data.update()
        for loop, n, result in zip(data.loops, old, data.corner_normals):
            if loop.vertex_index not in target and n.dot(result.vector) < 0.9999:
                raise ValueError("Changed a protected normal on " + key)
        data.update()
    # Do not interpolate the flat underside of the crown across its socket cuts.
    deck = PARTS["T02.Deck"].data
    for face in deck.polygons:
        if abs(face.normal.z) > 0.99999:
            face.use_smooth = False
    deck.update()


def housing(root):
    f = group(
        "F.Cowl",
        (0, 0, 0),
        root,
        "10  Shell | front",
        "A",
        "U1 U2 D1",
        note="Local +Z toward sticks. Geometry is estimated in mm.",
    )
    b = group("B.Case", (0, 0, 0), root, "20  Shell | rear", "A", "U3 D2 D3", delta=(0, 0, -110))
    skin(f, True)
    skin(b, False)
    sheet("F02.Parting line", f, outer(0.64), [outer(1.95)], 0.21, -0.21, "Deep", 0.02)
    return f, b
