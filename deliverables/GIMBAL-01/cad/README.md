# 模型与坐标

原生模型为 Python + CadQuery 的构造历史。参数源是 [parameters.json](parameters.json)。`build.py` 生成带名字和分色的整机 STEP、铺放后的各件 STL 和逐体几何账本。全程单位 mm、g、度。STEP 是一个中位静态装配，运动学由轴线与旋转顺序定义。

|文件|负责内容|
|---|---|
|kernel.py|坐标变换、布尔建模、标准螺钉、嵌件、零件清单|
|gauges.py|独立量规、两端孔圈和 STL 回读|
|joints.py|三套 M1 轴端接口、止挡、磁钢和编码器栈|
|cradle.py|背板、四只夹爪、软垫、侧挡、IMU 和手机禁入区|
|yoke.py|俯仰横梁、左右立臂、轴承和航向调平台|
|handle.py、clips.py|带腕带孔的手柄、电池仓、线夹|
|routes.py、loom.py|等长活动线弧与固定线段的中位扫掠通道|
|model.py、build.py、check.py|装配、回读、实体相交布尔与分阶段工具检查|

命名按轴或所在组件区分。H 是手柄，Y 是随航向转的支架，P 是俯仰架，R 是最内层手机，D 是通用轴端件，C 是线夹。每个电机的 `*_fixed` 固定在上一级，例如 R_fixed 属于 P，R_drive 属于 R。手柄静止时，点变换依次应用 R、P、Y 绕各自中位轴的刚体变换。相机看向 +Y，姿态正向见[设计取舍](../research/设计取舍.md)。

### 改参工作流

复制参数文件为 `build/measured.json`，只改副本。三颗电机分别量，当前一套参数供同批次接口共用。若不同批次，按轴分开重建接口和验算，勿用平均数。改参后用独立输出目录保存试验，不能沿用旧日志。

```sh
python cad/gauges.py --config build/measured.json --out build/trial/mesh/gauges
python cad/build.py --config build/measured.json --out build/trial --mesh build/trial/mesh
python validation/fit.py --dir build/trial
python validation/walls.py --dir build/trial --mesh build/trial/mesh
python validation/slice.py --dir build/trial/mesh --out build/trial --slicer prusa-slicer
python validation/loads.py --dir build/trial --step 2
python validation/sweep.py --dir build/trial --step 1
python validation/wires.py --dir build/trial --step 2
python validation/margins.py --dir build/trial
```

- `motor` 的 PCD、孔相位、长度、直径、轴孔、重量和极对来自来料。默认 5 厚法兰、M3×8、旋入 3。短行程螺钉需另选长度或加垫，必须同步改建模尺寸和啮合测试。禁止用关闭断言的方法跳过不适配。修改极对数还要同步改 GUI 和台架程序。
- `phone` 可改手机、壳、镜头、按键、重量和重心。两侧壳边厚度取相同外扩值，明显不对称要改实体中心。模型采用保守实体，镜头、按键、USB 空口单独表示，质量合并在 R_device。镜头质心已包括在输入的合重心内。
- `mechanism` 下 roll_x / roll_z、pitch_y / pitch_z、yaw_x / yaw_y 表示装配设定。滑槽驱动的是相邻板件姿态。改变这些值需重新核实手柄、螺丝和线束，有些走线以默认长度为基准。只有清单中的参数快照实际经过本轮验证。
- `encoder` 的气隙以封装外表面为基准，改气隙同时改变磁钢位置、杆长和杯长。`pack` 改变泡棉与止肩，外轮廓有硬上限。更换保护壳或电池后不能只改重量。
- `print.insert_bore` 针对本项目 M3 短件。M2、M2.5 和 M4 的底孔在 kernel.py 的 insert() 表里。FDM 补偿先打 G03。不要整体缩放 STL，否则连轴距、运动中心和工具间隙都会改变。
- 电机内轴、板上元器件、螺纹、光学系统、磁钢的场强和电池线头均为接口级简化。模型中热熔件外径按装入后的占孔建模。内外螺纹以配对光圆柱与许可孔表达，避免螺纹牙造成虚假干涉。线束是径向预留通道，汇合点和插座前分线不作线芯实体。
