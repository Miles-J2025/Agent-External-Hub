# 对应源码、许可与构建

本目录的原创软件以 GNU GPL v3 或更新版本提供，完整条款见 [COPYING](COPYING)。Copyright © 2026 zhaozhongyu094-afk。没有任何明示或暗示担保。第三方部分保留其原作者和许可。场景、声音与输入航线由本项目生成，未纳入其他模拟器的地图、界面、美术资源或用户飞行数据。

## 控制器的对应源码

- [Betaflight 4.5.1](https://github.com/betaflight/betaflight/tree/77d01ba3b76a22909d5f09cb0628820141f95eaa)（Cleanflight / Betaflight 开发者，GPLv3+）。使用固定提交的未改动源文件，编译单元见 [tools/build-controller.py](tools/build-controller.py) 中的 `UNITS`。可从 [同一提交的完整源码归档](https://github.com/betaflight/betaflight/archive/77d01ba3b76a22909d5f09cb0628820141f95eaa.tar.gz) 获取。
- [WebFPVSimulator](https://github.com/Mathew-Harvey/WebFPVSimulator/tree/d395b040b13f81ffeb3cafc79a513fe212096625/src/native/bf)（Mathew-Harvey 及贡献者，GPLv3+）。[bf_stubs.c](controller/bf_stubs.c) 沿用该版本硬件占位接口。[lab.c](controller/lab.c) 参考并改编其 bf_glue.c 部分初始化、陀螺仪与电机接口，改为独立的内存 ABI、250 Hz 接收机、4 kHz 闭环、直接配置与回读、外部旋翼模型和同步三轴诊断。[single_thread.h](controller/single_thread.h) 在仿真编译单元启用转速反馈相关功能并关闭多线程。未使用其场景、游戏逻辑和飞行动力学二进制。
- [WASI SDK 25](https://github.com/WebAssembly/wasi-sdk/releases/tag/wasi-sdk-25) 为编译工具链，使用 [wasi-libc](https://github.com/WebAssembly/wasi-libc) 的数学与 C 运行库。Windows x64 工具归档 `wasi-sdk-25.0-x86_64-windows.tar.gz` 的 SHA-256 为 `ebd4868f95a6e764bf29283e3bdf54df0df3902a29737176da9c17da218b939b`。运行端无需 SDK。
- `app/controller.js` 是 WebAssembly 的 Base64 载体。用于本项目的适配代码与构建脚本全部位于本目录。输出模块不导入宿主函数，不访问设备、文件、网络或系统时钟。

在软件源码根目录，使用 Python 3.10+、Git 和解压的 SDK 执行下列命令（Windows 示例）。仅在重编控制器时需要下载上游源码。

```powershell
git -c core.autocrlf=false clone --depth 1 --branch 4.5.1 https://github.com/betaflight/betaflight.git ../bf451
python tools/build-controller.py ../bf451 ../wasi-sdk-25.0-x86_64-windows
node tests/core.mjs
```

使用 Node.js 24.19.0，测试只依赖标准库。重新生成穿门杆量可运行 `node tools/pilot.mjs`。这是独立离线杆量生成器。运行时不追踪轨迹、不纠正位置，也不读取生成器的姿态目标。

### 随包重建

发行包中的 `source/lab` 对应本目录，`source/bf451` 包含编译器依赖清单列出的 144 个原版源文件及头文件、上游许可和提交标识。只需在 `source/lab` 运行 `python tools/build-controller.py ../bf451 <WASI-SDK目录>` 和 `node tools/build.mjs`。从完整签出提取相同清单时给控制器构建命令增加 `--source-dir <不存在的新目录>`。不要把 SDK 复制进源码。Windows 同版工具链实测模块 SHA-256 为 `8defa53d3d70b62e4c546e3ac9b0ebfd9d528f9444c9914a5b2b43dad1366a88`。

[WASI SDK 25](https://github.com/WebAssembly/wasi-sdk/tree/ccdf52e17eec09577e7e25acef96c4d630bfb8d7) 对应 [wasi-libc 574b88d](https://github.com/WebAssembly/wasi-libc/tree/574b88da481569b65a237cb80daf9a2d5aeaf82d) 和 [LLVM ab4b5a2](https://github.com/llvm/llvm-project/tree/ab4b5a2db582958af1ee308a790cfdb42bd24720)。项目的 [licenses](licenses/) 保留 wasi-libc MIT 许可、musl 与 CloudABI 作者声明以及 compiler-rt 许可。测试用 Python 包与 FFmpeg 不随应用发布，版本见 requirements-test.txt。

## 候选实跑

候选对照使用其本身的模块，和成品编译过程相互独立。固定源码见 [WebFPVSimulator d395b04](https://github.com/Mathew-Harvey/WebFPVSimulator/tree/d395b040b13f81ffeb3cafc79a513fe212096625)。只需该提交的 `dist/sim.wasm` 和 `configs/betaflight-default.diff`。在本目录运行 `node tools/probe-webfpv.mjs ../WebFPVSimulator ../scratch`，脚本在 scratch 下写入实验用 profile.diff。此文件仅用于仿真。
