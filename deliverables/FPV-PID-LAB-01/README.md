# FPV 飞行与 PID 调试实验室

当前阶段已提供 Windows 本地可运行的闭环与实验脚本。无需设备，安装 Node.js 24 后，在本目录执行 `node tests/core.mjs`。运行内容包括 Betaflight 参数回读、悬停、各轴阶跃、扰动、翻滚、模拟 EdgeTX 报文和 32 秒穿门杆量重飞。

[测试记录](evidence/core.txt) · [选型实跑](evidence/candidate.json) · [验收设计](docs/验收设计.md) · [源码、构建与许可](SOURCES.md)

本阶段不含交互工作台。Jumper T20 实物未测。仿真结果用于理解趋势，不提供真机安全调参结论。
