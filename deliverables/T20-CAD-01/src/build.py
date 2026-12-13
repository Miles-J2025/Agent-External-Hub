"""Create the portable project with Blender in background mode."""

import argparse, sys
from pathlib import Path

sys.dont_write_bytecode = True
src = Path(__file__).resolve().parent
sys.path.insert(0, str(src))
import core

core.clear()
from core import PARTS, bmesh, bpy, group, palette
import housing, studio, gimbals, console, crown, rear, pcb, harness, relief, motion, detailing


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    target = args.out.resolve()
    target.mkdir(parents=True, exist_ok=True)
    palette()
    root = group("T20 • 2023-06", (0, 0, 0), None, "00  T20 | master", "A", "U D")
    f, b = housing.housing(root)
    for sign in (-1, 1):
        gimbals.carriage(f, sign)
    panel = console.fascia(f)
    console.display(f)
    console.encoder(f)
    crown.crown(f, b)
    rear.handle(b)
    rear.fittings(f, b)
    deck, cradle = rear.powerbay(b)
    rear.io(b)
    rear.shoulders(b)
    pcb.controller(f)
    pcb.topboard(f)
    pcb.panelboard(panel)
    pcb.navigation(f)
    pcb.sounder(f)
    pcb.rear_boards(b)
    pcb.fixings(f, b)
    harness.harness(f, b, cradle)
    detailing.board_finish()
    detailing.display_tail(f)
    detailing.looms(f, b)
    detailing.case_details(b)
    relief.pockets()
    housing.finish_normals()
    motion.animate(root)
    studio.setup(root)
    studio.inspection_scenes()
    doc = bpy.data.texts.new("T20 | 先读我")
    doc.use_fake_user = True
    doc.write(
        """Jumper T20    /    2023.06    /    v1.0.0
T20-CAD-01    •    独立重建    •    Blender 5.2 LTS

01    编辑装配。1 为整机，24 为操作示例，48 回中，72 卸盖，94 取托架，119 分壳，164 展开。
02    查看 9 块 PCB。1 为主控芯片侧，2 为显示侧。随时间标记切换相机。
03    在同一张工作台上查看两半壳体，停在第 119 帧。
04    拆解全景。按小键盘 0 进入相机，回到第 1 帧播放。默认停在展开状态。

共享零件在场景 01 修改。选中父级空物体查看自定义属性。
axis 和 preview_range 是示例控制轴及建议行程。separation_mm 为相对父级的展开位移。
按时间线编辑动作或在副本解除相关关键帧。拆解时线束切换显示状态，无柔性仿真。
27 组为可选防尘盖，初始隐藏。坐标 +X 向右，+Y 向天线，+Z 朝操作者，1 单位为 1 mm。

基于 RcBoy 2023 年 6 月的单天线、银提手、绿色 PCB 样机。
A 可见特征，B 推算几何，C 未确认或代用件。未知板面留白，屏幕为原创示例。
无实物测绘，无电气验证。仅用于展示和研究。原作者保留参考资料与商标权利。
https://github.com/Miles-J2025/Agent-External-Hub/issues/5

"""
        + (src.parent / "LICENSE").read_text(encoding="utf8")
    )
    for o in [p for p in PARTS.values() if p.type == "MESH" and not p.get("open_graphic")]:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        problems = sum(1 for e in bm.edges if not e.is_manifold or not e.is_contiguous)
        if problems or bm.calc_volume(signed=True) <= 0:
            print("CHECK", o.name, problems, bm.calc_volume(signed=True))
        bm.free()
    print("Objects", len(PARTS))
    bpy.ops.wm.save_as_mainfile(filepath=str(target / "T20.blend"), compress=True)


run()
