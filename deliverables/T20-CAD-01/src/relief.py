"""Reusable pocket cuts for the final mouldings. No hidden Boolean operands."""

from core import BASE, PARTS, Quaternion, REST, ROLES, ROOTS, V, axisq, box, bpy, cyl


def pockets():
    # Solid cutter primitives in rest coordinates. Build the stack once,
    # evaluate once, then retain the result with local origin and material.
    cuts = []

    def tool(key, p, size, ang=0, axis="Z"):
        obj = box(
            "__jig" + str(len(cuts)),
            ROOTS["T20 • 2023-06"],
            p,
            size,
            "Edge",
            0,
            axisq(axis) @ Quaternion((0, 0, 1), ang),
        )
        cuts.append((key, obj))

    def drill(key, p, r, h, axis="Z"):
        obj = cyl("__jig" + str(len(cuts)), ROOTS["T20 • 2023-06"], p, r, h, "Edge", 0, 40, axis)
        cuts.append((key, obj))

    F = "F01.Front tub"
    B = "B01.Rear tub"
    D = "T02.Deck"
    # Shoulder carrier aperture and a pocket for the small stacked top PCB.
    tool(B, (0, 55.39, -25.0), (53.82, 5.66, 5.67))
    for key in (F, B, "F02.Parting line"):
        tool(key, (0, 61.0, 4.6), (61.67, 16.05, 28.38))
        for s in (-1, 1):
            v = V((s * 0.31, 0.95, 0.06)).normalized()
            # opening at parting line
            drill(key, (s * 83.1, 59.46, 0.0), 3.28, 15.0, v)
            tool(key, V((s * 83.1, 59.46, 0)) - v * 6.9, (8.14, 12.57, 11.53), axis=v)
    tool(D, (0, 56.95, 4.09), (58.21, 11.19, 24.81))
    for x, w in [(-21.45, 6.2), (18.75, 9.46)]:
        if x < 0:
            drill(D, (x, 63.6, 0), 2.58, 5, "Y")
        else:
            tool(D, (x, 63.6, 1.08), (w, 4.41, 3.66))
    for s in (-1, 1):
        # Vent edge around the tilting switch through the sloped front wall.
        drill(F, (s * 69.4, 53.7, 18.2), 3.23, 13, (s * 0.105, 0.195, 0.976))
        tool(B, (s * 77.91, 58.24, -3.88), (2.98, 2.16, 8.6))
        # Slotted rear wheel, its support and the three grip tongues.
        tool(B, (s * 66.6, 60.0, -22.0), (22.44, 15.0, 5.27))
        for j in range(3):
            tool(B, (s * 60.44, -21.0 + j * 20.3, -36.5), (3.9, 5.76, 6.32))
        tool(B, (s * 43.5, 50.3, -27.5), (6.27, 7.53, 24.16))
    # Right wheel runs through the cowl's wall and detachable fascia sill.
    tool("P00.Sill", (62.12, -42.34, 19.16), (11.78, 16.01, 5.82))
    for t in (-33.6, -42.35, -51.1):
        tool("P00.Sill", (-63.38, t, 19.0), (10.64, 6.18, 6.5))
    for i in (-1, 1):
        tool("P30.Console rise", (i * 8.83, -42.45, 22.5), (7.93, 16.86, 5.77))
        tool(("P.S3" if i < 0 else "P.S4") + ".slot", (i * 8.83, -42.45, 24.15), (7.55, 15.3, 1.87))
    for s in (-1, 1):
        p = "GL" if s < 0 else "GR"
        x = s * 52
        for side in (-1, 1):
            a = p + (".C" if side > 0 else ".D")
            drill(a + ".yoke", (x + side * 16.7, 14.0, 1.6), 1.84, 7.87, "X")
            drill(a + ".yoke end", (x, 14 + side * 12.3, 1.6), 3.41, 6.0, "Y")
            drill(
                p + (".A" if side == 1 else ".B") + " | standard",
                (x + side * 24, 14.0, 1.6),
                4.79,
                8.0,
                "X",
            )
        short = "B6L" if s < 0 else "B6R"
        wheel = "8.Left" if s < 0 else "9.Right"
        drill(wheel + ".009 wheel body", (s * 66.6, 54.8, -15.4), 1.95, 9.02)
        tool(short + ".seat", (s * 66.6, 62.49, -22.0), (18.27, 4.8, 5.18))
        for key in (B, short + ".button recess"):
            tool(key, (s * 68.15, 62.0, -13.65), (21.86, 7.81, 3.81))
        tool(B, (s * 43.5, 50.3, -26.5), (6.41, 9.92, 20.4))
        drill(B, (s * 43.5, 55.01, -20.21), 2.17, 14.02, "Y")
        drill(f"B12.Foot {s:+}", (s * 43.5, 50.3, -20.21), 1.04, 13.92, "Y")
        drill("B34.Sill", (s * 37.5, -58.02, -8.7), 2.17, 16.0)
        tool(B, (s * 24, -8.46, -27.82), (10.9, 2.63, 5.35))
        tool("B33.Header", (s * 24, -8.46, -26.23), (10.9, 2.63, 1.19))
        drill(B, (s * 6.8, 55, -16.02), 2.09, 11.4)
        drill(B, (s * 33.8, 53.6, -16.02), 2.09, 11.4)
        drill(D, (s * 6.8, 55, -8), 2.93, 8.51)
        drill(F, (s * 47, 59.23, 0.44), 4.91, 2.04, "Y")
        drill(B, (s * 47, 59.23, 0.44), 4.91, 2.04, "Y")
    for key in (F, "P00.Sill", "4.Encoder.007 encoder body"):
        drill(key, (61.75, -42.35, 16.95), 1.52, 24.5, "Y")
    old = {}
    for name, tool_obj in cuts:
        o = PARTS[name]
        old[name] = o.data
        m = o.modifiers.new("Mechanical recess", "BOOLEAN")
        m.operation = "DIFFERENCE"
        m.object = tool_obj
        m.solver = "MANIFOLD"
        if hasattr(m, "material_mode"):
            m.material_mode = "INDEX"
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    new = {}
    for name in old:
        o = PARTS[name]
        me = bpy.data.meshes.new_from_object(o.evaluated_get(graph), depsgraph=graph)
        if not me.polygons:
            raise ValueError("Empty surface " + name)
        new[name] = me
    for name, me in new.items():
        ob = PARTS[name]
        ob.modifiers.clear()
        ob.data = me
        bpy.data.meshes.remove(old[name])
        me.name = name
        ob["pocket_recipe"] = "relief.py"
    for name, c in cuts:
        me = c.data
        for dic in (BASE, REST, ROLES, PARTS):
            dic.pop(c.name, None)
        bpy.data.objects.remove(c, do_unlink=True)
        bpy.data.meshes.remove(me)
