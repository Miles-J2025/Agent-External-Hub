"""Curves for visible looms. Geometry is for visual continuity only."""

from core import V, add_ring, box, group, hypot, line, mesh


def loom(
    parent,
    name,
    path,
    count,
    r=0.35,
    colors=None,
    spacing=0.8,
    sep="X",
    grade="B",
    src="D3 D4",
    detach=False,
):
    colors = colors or ["PVC"]
    g = group(
        "W." + name,
        path[0],
        parent,
        "50  Looms | front" if not detach else "51  Looms | split",
        grade,
        src,
        note="Centreline and count estimated from visible terminals. Not a wiring diagram.",
    )
    g["harness"] = True
    g["on_open"] = "unplug" if detach else "on carrier"
    for i in range(count):
        offset = (i - (count - 1) / 2) * spacing
        spline = []
        for k, p in enumerate(path):
            d = V(path[min(k + 1, len(path) - 1)]) - V(path[max(k - 1, 0)])
            n = V((0, 1, 0)) if sep == "Y" else V((1, 0, 0))
            if abs(n.dot(d.normalized())) > 0.95:
                n = V((0, 0, 1))
            normal = (n - d.normalized() * d.normalized().dot(n)).normalized()
            spline.append(V(p) + normal * offset)
        line(f"W.{name}.{i + 1}", g, spline, r, colors[i % len(colors)], res=6, section=2)
    return g


def ribbon(f):
    # Flat width variation held in X. Closed thin film with white jacket.
    a = group(
        "W.Flex",
        (13.42, -33.8, 7),
        f,
        "50  Looms | front",
        "A",
        "D1 D4",
        note="Visible FPC. Radius and hidden tail are estimates.",
    )
    points = [
        (-31.48, 11.91),
        (-32.26, 11.92),
        (-33.73, 11.77),
        (-34.15, 11.18),
        (-34.41, 10.44),
        (-34.41, 9.03),
        (-34.18, 8.35),
        (-33.82, 7.93),
        (-33.15, 7.67),
        (-29.0, 7.63),
        (-23, 7.47),
        (-17.87, 7.06),
        (-13.09, 6.59),
        (-11.81, 6.73),
        (-11.15, 7.44),
        (-10.9, 8.03),
        (-10.65, 8.82),
        (-10.09, 9.19),
        (-8.75, 9.3),
    ]
    vs = []
    fs = []
    for i, (y, z) in enumerate(points):
        dy, dz = V(points[min(i + 1, len(points) - 1)]) - V(points[max(0, i - 1)])
        r = hypot(dy, dz)
        for x, t in [(7.91, -1), (18.89, -1), (18.89, 1), (7.91, 1)]:
            vs.append((x, y - 0.113 * dz * t / r, z + 0.113 * dy * t / r))
        if i:
            add_ring(fs, 4 * (i - 1), 4 * i, 4)
    fs.extend([(0, 1, 2, 3), tuple(range(len(vs) - 4, len(vs)))])
    mesh("W.FPC | folded", a, vs, fs, "Tape", smooth=True, repair=True, sharp=38)
    box("W.FPC | stiffener", a, (13.4, -9.5, 9.46), (10.94, 1.34, 0.11), "Aqua", 0.04)


def harness(f, b, carrier):
    ribbon(f)
    for s in (-1, 1):
        k = "R" if s > 0 else "L"
        cols = ["PVC", "Red", "POM"]
        loom(
            f,
            k + " gimbal",
            [
                (s * 22.88, 8.61, -3.1),
                (s * 22.0, 6.73, -8.04),
                (s * 22.0, 0, -11.08),
                (s * 19.6, -5.54, -10.61),
                (s * 16.72, -6.91, -5.33),
                (s * 16.42, 2.67, 0.31),
                (s * 18.01, 5.35, 2.51),
            ],
            4,
            0.45,
            ["Red", "Sun", "POM", "PVC"],
            1.0,
        )
        loom(
            f,
            k + " front switch",
            [
                (s * 67.75, 50.33, 3.26),
                (s * 60, 47.85, 4.76),
                (s * 48, 44, 2.41),
                (s * 37.52, 42.84, 2.25),
                (s * 32.14, 43.27, 2.49),
                (s * 26.59, 43.03, 2.94),
            ],
            3,
            0.33,
            cols,
            0.79,
            "Y",
        )
        loom(
            f,
            k + " top switch",
            [
                (s * 78.2, 45.6, -0.85),
                (s * 73.5, 46.21, -1.03),
                (s * 62.0, 48.26, 1.51),
                (s * 43.0, 46.71, 1.05),
                (s * 35.63, 45.0, 0.19),
                (s * 29.33, 46.12, 1.82),
                (s * 20.3, 46.8, 2.83),
            ],
            2,
            0.354,
            ["Red", "PVC"],
            0.85,
            "Y",
        )
        loom(
            f,
            k + " shoulder",
            [
                (s * 55.16, 48.23, -7.11),
                (s * 52.61, 45.92, -4.86),
                (s * 40.2, 44.23, -2.14),
                (s * 33.28, 42.25, -2.34),
                (s * 31.89, 38.48, -1.44),
                (s * 27.96, 37.74, 1.15),
                (s * 20.3, 46.8, 2.79),
            ],
            4,
            0.295,
            ["PVC"],
            0.69,
            "Y",
            detach=True,
        )
    loom(
        f,
        "RTC",
        [
            (56.87, -19.21, 5.21),
            (53.03, -17.29, 0.84),
            (44.01, -13.17, -1.61),
            (30.76, -10.67, -2.53),
            (20.22, -10.02, 0.56),
            (14.6, -7.42, 2.95),
        ],
        4,
        0.336,
        spacing=0.79,
        sep="Y",
    )
    loom(
        f,
        "Menu",
        [
            (-66.8, -46.05, 4.4),
            (-59.34, -43.83, 1.61),
            (-51.7, -36.01, 0.16),
            (-44.9, -25.98, 2.21),
            (-33.0, -17.83, 2.13),
            (-23.6, -10.28, 1.46),
            (-14.6, -7.45, 2.84),
        ],
        4,
        0.341,
        spacing=0.74,
        sep="Y",
    )
    loom(
        f,
        "Sounder",
        [
            (-58.0, -27.54, -8.6),
            (-55.0, -28.47, -2.74),
            (-48.56, -22.9, -1.8),
            (-36.8, -15.18, 0.23),
            (-25.38, -12.26, 1.08),
            (-20.03, -11.78, 1.04),
            (-16.38, -3.34, 0.88),
            (-14.3, 6.26, 0.25),
            (-14.26, 13.05, 1.43),
            (-17.86, 15.0, 2.77),
        ],
        2,
        0.386,
        ["Red", "PVC"],
        0.83,
    )
    loom(
        f,
        "Aerial",
        [
            (0, 57.3, 7.42),
            (0, 55.24, 1.28),
            (2.0, 53.06, -8.18),
            (-5.0, 44.14, -10.56),
            (-15.11, 42.85, -11.97),
            (-16.94, 41.47, -19.86),
        ],
        1,
        0.48,
        detach=True,
    )
    loom(
        f,
        "RF",
        [
            (9.26, 21.03, -17.94),
            (9.22, 21.86, -11.62),
            (6.3, 24.22, -8.88),
            (-1.0, 28.49, -8.85),
            (-4.92, 32.65, -8.32),
            (-4.9, 37.12, -5.21),
        ],
        5,
        0.353,
        spacing=0.79,
        detach=True,
    )
    loom(
        f,
        "Expansion",
        [
            (-7.28, 3.59, -14.74),
            (-8.66, 6.12, -10.0),
            (-4.63, 14.8, -7.81),
            (2.09, 23.8, -6.84),
            (6.36, 30.84, -7.27),
            (7.1, 37.15, -5.19),
        ],
        5,
        0.333,
        spacing=0.74,
        detach=True,
    )
    loom(
        f,
        "Auxiliary",
        [
            (19.03, 4.88, -14.71),
            (21.52, 10.72, -9.42),
            (16.7, 25.19, -6.57),
            (9.28, 34.7, -8.07),
            (-5.92, 43.87, -8.82),
            (-8.93, 49.82, -5.19),
        ],
        2,
        0.33,
        spacing=0.81,
        detach=True,
    )
    loom(
        f,
        "Battery",
        [
            (-37.3, -27.12, -11.3),
            (-42.27, -26.92, -6.47),
            (-43.27, -33.82, -2.58),
            (-43.46, -37.29, 1.0),
            (-49.49, -37.24, 2.69),
        ],
        2,
        0.51,
        ["Red", "PVC"],
        1.19,
        "Y",
        detach=True,
    )
