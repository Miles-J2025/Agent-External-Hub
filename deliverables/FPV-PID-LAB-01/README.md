# 航迹 FPV · 飞行与 PID 调试实验室

**[下载 Windows 离线包](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/FPV-PID-LAB-01-v1.0.0/FPV-PID-LAB-01-v1.0.0.zip)**　·　[32 秒穿门实录](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/FPV-PID-LAB-01-v1.0.0/FPV-PID-LAB-01-flight.mp4)　·　[俯仰回弹 A/B 实录](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/FPV-PID-LAB-01-v1.0.0/FPV-PID-LAB-01-AB.mp4)　·　[版本清单](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/FPV-PID-LAB-01-v1.0.0/manifest.json)

## 连接 T20，开始飞行

1. Windows 用 Edge 或 Chrome 打开本目录的 `index.html` 或双击 `start.cmd`。发布包用户解压后直接打开 **航迹FPV飞行与PID调试实验室.html**。所有运行依赖都在本地，无需开发工具。
2. Jumper T20 使用独立模拟模型，关闭内外 RF。开机后用 USB 数据线连接电脑，选 Joystick。点击右上角 **连接遥控器**，动一下杆再刷新，优先选系统手柄。需要直读 EdgeTX Classic 报文时选 **HID 直连**。
3. 逐轴识别并核对方向，右滚、前推低头、右转、加油均为正。三轴回中、油门到底，点 **记录中位**。推遍四轴全行程后复位，点 **结束全行程**。选独立 ARM 开关或空格，低油门且 ARM 关闭时保存并使用。详见 [T20 接入与实物验收表](docs/T20接入与验收.md)。
4. 低油门下 ARM 关→开，或按空格。缓推至约 30%，离地后回收，参考悬停档约 26.65%。Acro 回中保持倾角，需反打回平。上锁后点 **重飞我的记录**，只改一个字段，再点 **同杆量重飞 B**。

**没有遥控器** 时直接点 **试飞航线**，观看从地面起飞并穿过 12 道门的 32 秒固定输入。自己飞时按空格解锁，按 T 做一次练习起飞。T 只送 1.24 秒油门，按 W / S 随时接管。按 H 只把油门置于悬停档，不会自动定高。

| 动作 | 键盘 |
|---|---|
| 解锁 / 上锁，回放时播放 / 暂停 | 空格 |
| 增减油门、收油、悬停档 | W / S、退格、H |
| 左右偏航、上下俯仰、左右横滚 | A / D、↑ / ↓、← / → |
| 微调、满杆（可做翻滚） | 按住 X、按住 Shift |
| 复位、全屏、调参台、诊断 | R、F、G、V |

## 第一次看懂回弹

点 **体验回弹对比**。俯仰杆从 0.50 s 推到 0.90 s，拖动光标至回中附近。A 的俯仰 D = 46，B 的 D = 0。本机型中反向峰值为 14.53 与 83.12°/s。切换“控制项”，分别选明细 A 和 B，检查 D 项和实际反馈。点 **还原 A**，改一个新参数后重飞 B。**带 B 试飞** 会把已计算的 B 作为自由飞行配置。

- 自由飞行的编辑值需点 **应用参数** 才进入控制器。PID、FF、Rates、D min、TPA 可热调。滤波截止频率与拓扑要先上锁。**保存** 记住编辑值供下次启动，**恢复默认** 载入默认草稿，**撤销** 退回上一次编辑。
- 每次解锁从地面开始，自动保留前 120 秒输入。上锁、失联或碰撞后可重飞。中途改参会记下事件，保留原现场回放；单变量 A/B 需要整段固定参数。下一段会替换上一段。点“对比实验 → 数据”保存 JSON 和模拟 CSV。
- 在对比实验选阶跃、持续扰动、扫频、拉升、翻滚、悬停或航线。选轴后用 **重录 A** 将当前编辑值变为新预设基准。选择“我的飞行”保留实录参数。种子、输入、外力矩与机型始终由 A 提供给 B。左右屏可同步拖动，若一侧撞击会标注停止时间和原因。
- 点“数据”载入 [回弹样例](evidence/rebound.json) 或 [振荡样例](evidence/oscillation.json)。详见 [实验说明、窗口和数字](docs/实验与实测.md)。后者固定 D = 0，P 从 47 调到 190，机体尾段出现约 23.44 Hz 的谱峰。低帧率画面可能混叠。

## 可复验范围

控制核心使用 Betaflight 4.5.1 的真实接收处理、滤波、三轴 PID、FF 与 QUADX 混控，编译为无外部导入的 WASM。4 kHz 闭环驱动自研的四电机、压降和六自由度模型，刚性机载相机和曲线使用同一位姿及时间戳。开放源代码，模型是假设值。**T20 实物和真实端到端延迟尚未测量**。不连接或写真实飞控，不刷遥控器，不提供串口控制。不得根据本仿真断定实际飞机的安全参数。

[动力学与控制器](docs/动力学与控制器.md) · [选型实跑](docs/选型与实跑.md) · [机型参数](model/kestrel5.json) · [验收设计](docs/验收设计.md) · [代码与许可](SOURCES.md)

### 离线启动和可选的本机服务

现代 Edge 和 Chrome 在本地文件实测可加载。WebHID 能否选择设备还取决于浏览器权限与 USB 接口。若浏览器限制本地文件设备访问，可用 Node.js 24.19.0 运行 `node tools/build.mjs`，再运行 `node tools/serve.mjs`，打开 [仅限本机的入口](http://127.0.0.1:8712/)。按 Ctrl+C 停止。页面如不能启用 WebGL2 会切换到简化 Canvas 视图，仍使用同一针孔投影与碰撞模型。

### 重建、数据和测试

在本目录运行 `build.cmd` 或以下命令，Node 部分无 npm 依赖。WASM 已嵌入，控制器从 C 重建步骤见 [SOURCES.md](SOURCES.md)。

```powershell
node tools/build.mjs
node tests/core.mjs
node tests/paths.mjs
node tests/physics.mjs
node tests/experiments.mjs build/experiments
```

浏览器自动测试需已安装相应浏览器、Python 3.13 和 [锁定的测试依赖](requirements-test.txt)。在独立环境安装依赖，指定输出文件夹。录屏按应用回放轴逐帧采样并保存静音视频，耗时与机器性能有关。录屏速度不能用作实时性能证据。

```powershell
python -m venv build/venv
$python = 'build/venv/Scripts/python.exe'
& $python -m pip install -r requirements-test.txt
$app = 'build/航迹FPV飞行与PID调试实验室.html'
& $python tests/browser.py $app build/chrome chrome
& $python tests/browser.py $app build/edge msedge
& $python tests/keyboard.py $app build/keyboard.json
& $python tools/capture.py $app build/video
```

[核心测试](evidence/core.txt) · [31 项通路](evidence/paths.csv) · [物理与采样](evidence/physics.txt) · [89 条实验轨迹](evidence/experiments.csv) · [Chrome](evidence/chrome.json) · [Edge](evidence/edge.json)

### 核对发行文件

从 PR 的本目录取得 manifest.json，在源码目录执行 `python tools/verify.py 下载目录`。只验证软件包可加 `--zip-only`。发行 ZIP 内用 files.json 逐项校验，外层清单单独随 Release 提供，避免自引用。解压后若从 source/lab 运行验证脚本，另传 `--manifest 已下载的清单路径`。

[公开下载复验](evidence/public-recheck.json) 使用匿名下载后解压的原版 HTML。Edge 与 Chrome 各通过 15 项检查，重建的 HTML 与发行文件逐字节一致。ZIP 中附带的旧版测试脚本在点击曲线后立即读取滑块，可能赶在下一帧之前读到旧值。复验时请从本 PR 运行 `tests/browser.py`，把上面命令的 `$app` 指向解压后的 HTML。新版脚本等到时间标签和滑块同步再判断位置。软件、控制器与参数均未改变。

如需精确重建 v1.0.0 压缩包，请使用 [发行提交](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/tree/22322ee62c1aaa561d5d6d42507681ffd684fcc2/deliverables/FPV-PID-LAB-01) 或 ZIP 的 `source/lab`。清单中的源码哈希对应发行提交，PR 另含发布后的测试修订、说明和复验记录。

重新打包时，先按 [SOURCES.md](SOURCES.md) 生成精简的 bf451 编译输入，运行 `node tools/build.mjs` 后用 `python tools/package.py ../bf451 build/release`。该命令的第一个参数必须是随包的精简目录或由构建脚本生成的同类目录，不能传完整 Git 仓。环境与归档工具版本不同可能改变压缩字节，应用 SHA-256 和各项内容校验可分别核对。
