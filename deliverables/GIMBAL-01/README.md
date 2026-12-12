# GIMBAL-01 · 三轴手机云台

[任务 #3](https://github.com/Miles-J2025/Agent-External-Hub/issues/3) · iPower GBM4108H-120T ×3 · vivo X100s Pro

第一阶段交付为接口识别与量规，未进行实物打印或上电。先读[参数与证据](research/参数与证据.md)、[试装方法](print/量规.md)和[验收索引](validation/验收索引.md)。

在本目录，用 Python 3.13.9 新建虚拟环境并激活，再运行

```sh
python -m pip install -r cad/requirements.txt
python cad/gauges.py
python validation/slice.py --slicer prusa-slicer --gauges
```

Windows 将 `prusa-slicer` 换成 PrusaSlicer 2.9.8 的 `prusa-slicer-console.exe` 路径。四件 STL 位于 `print/mesh/gauges/`。比较 [STL 回读](validation/gauges.ndjson)和[切片记录](validation/gauge_slice.csv)。切片仅验证几何，禁止把试验 G-code 直接发往打印机。三颗实物逐一核对后再决定安装接口。
