# T20-CAD-01 · 2023 年 6 月 Jumper T20

这是整机结构检查点。当前可从零生成分件的双壳、摇杆总成、面板、屏幕、短棒天线、提手、散热片、电池仓与托架。正在重建 PCB 组、内部线束、背面模块口及拆解状态。此版本还没有完成干涉验证。详见[样机依据与尺度](参考与尺度.md)。

在本目录用 Blender 5.2.4 LTS 执行以下命令。只用内置 Python 和程序化材质。输出放到自行选择的空目录。

```sh
blender -b -t 3 --factory-startup --disable-autoexec --python-exit-code 7 -P src/build.py -- --out out
blender -b -t 3 --factory-startup --disable-autoexec --python-exit-code 7 out/T20.blend -P src/render.py -- --out out --views 1,3,5 --width 1050 --samples 7
```

本检查点使用 1 Blender 单位代表 1 mm，+Z 面向操作者，+Y 朝向天线。显示内容为自绘示例。物件组上保留证据等级和来源编号。尺寸属于照片反推，不能用于生产。原创建模代码、由此生成的几何和自制渲染按 [MIT](LICENSE) 提供。产品名称、商标和第三方参考资料的权利归原权利人所有。
