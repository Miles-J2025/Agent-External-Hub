# GIMBAL-01 · 三轴手机云台

**工程试制版 G01-R1**　[任务 #3](https://github.com/Miles-J2025/Agent-External-Hub/issues/3) · [固定 Release](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/tag/GIMBAL-01-r1) · [交付清单](manifest.json) · [验收索引](validation/验收索引.md)

三颗 iPower GBM4108H-120T，vivo X100s Pro 横拍。采用双侧支承俯仰架、内横滚和手柄航向轴。带壳手机计入后，设计质量约 **1.54 kg**。中间横梁会遮挡屏幕，不能原位旋转到竖拍，三轴均有限位。

**先打四件量规。** 同名电机资料存在 25 mm 和 29.2 mm 两种图，当前几何以 Ø46 × 25、两端四个正交 M3、孔圈 Ø22、通孔 Ø5 为候选。没有收到待装实物，实际打印、通电、热稳定、轴承承载及拍摄效果都未验证。

## 下载

|文件|字节|用途|
|---|---:|---|
|[精简打印包](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/GIMBAL-01-r1/GIMBAL-01-print.zip)|1,067,478|解压后读《请先读我》，包括 4 个试片和 19 种待复测件|
|[整机 STEP](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/GIMBAL-01-r1/GIMBAL-01.step)|10,956,387|CAD 打开，含 339 个刚性实体及 13 段线束通道|
|[离线三维查看器](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/GIMBAL-01-r1/GIMBAL-01-viewer.html)|3,520,536|保存后用新版 Edge 或 Chrome 打开。可看爆炸图、限位和逐件形状，无需联网|

[固定版本源码](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/tree/GIMBAL-01-r1/deliverables/GIMBAL-01) 含可编辑参数、控制例程和构建脚本。STEP 与网格在 Release 中，避免将二进制工程重复放进 Git。下载文件的 SHA256 如下。

```text
4bc20e3df1f29a4d142b11bb1c3b459e3d8550a016cac719140ab57b73c9d5f8  GIMBAL-01-print.zip
dd7d3a2f3387d6ae637e4af3077567df5c1817118d90e8dc5495d4b04104ff51  GIMBAL-01.step
6579476e02bd7132e5b082115dc6dc074ddd4f78bf70ed0269b522d946c59166  GIMBAL-01-viewer.html
```

## 从试片到台架

1. 读[型号差异和尺寸证据](research/参数与证据.md)，按[量规清单](print/量规.md)逐一检查电机、手机壳和编码器。试片共约 18.34 g。
2. 对照[设计取舍](research/设计取舍.md)、[采购表](electronics/BOM.csv)、[紧固件与数量](electronics/hardware.csv)。主选 SimpleBGC Extended 编码器版、CAN IMU Rev.C、每轴一块 AS5048A。已有三颗电机时其余预算约 3,955 元，价格与库存待询。
3. 修改[参数](cad/parameters.json)，按[建模说明](cad/README.md)重建复验。按[打印表](print/README.md)准备 32 件结构件，PETG 含支撑约 761 g，另备试片和损耗。
4. 看[分解、接线束、装配与调平](assembly/装配与调平.md)。先用等重假机，分别从屏幕侧、右侧和上方对照[轴向及范围图](assembly/运动范围.svg)。
5. 按[主板接线与配置](electronics/README.md)、[接线图](electronics/wiring.svg)和[台架停机步骤](electronics/台架与停机.md)从单轴限流开始。备选 ESP32 示例仅供拆下的单电机试验。

![镜头侧装配，线束另见背面图](assembly/总装.png)

## 验证与复现

[验证记录、软件截图及边界](validation/README.md) · [重心、力矩、刚度与续航](validation/工程校核.md) · [项目使用许可](LICENSE.md)

中位实体检查无重叠。全行程刚体扫描按 1° 网格覆盖 944,097 组姿态，线束按 2° 另检。未检出意外干涉。23 个 STL 均回读及切片成功。两种 ESP32 示例实编译通过。扫描为离散的名义模型，线束回弹、插头、变形及实物公差须重新检查。最敏感的是航向轴偏心和电机轴承的倾覆载荷。初次取景建议从横滚 ±10°、俯仰 ±15° 开始。

在本目录使用 64 位 Python 3.13.9 的独立虚拟环境。先用标准库验证下载件。默认不覆盖仓内验收记录。

```sh
python verify.py --downloads DOWNLOAD_DIRECTORY
python -m pip install -r cad/requirements.txt
python -m pip install -r electronics/build-requirements.txt
python reproduce.py --slicer prusa-slicer --variants --firmware
python pack.py
```

将 DOWNLOAD_DIRECTORY 替换为三个下载文件所在目录。只有源码时可单独执行 `python verify.py`。Windows 将 `prusa-slicer` 替换为 PrusaSlicer 2.9.8 的 `prusa-slicer-console.exe` 完整路径。首次安装依赖和 PlatformIO 工具链需要联网。只做机械验证可省略第二条 pip 安装及 `--firmware`。仅需试片时运行 `python cad/gauges.py`。整机、离线查看器、打印包和测试输出位于 build，网格位于 print/mesh。不要执行这套试切配置的 G-code。重新生成的文件时间戳可变，固定发布件才使用上面的哈希。
