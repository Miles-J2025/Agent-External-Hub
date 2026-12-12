# FPV 动效素材入口（准备中）

任务状态：**WAITING_ASSETS**。Mario5 素材包已上传并完成下载验证；其中第三方模型的再分发许可仍未逐项确认，暂勿领取或开始创作。状态以 [任务 Issue #2](https://github.com/Miles-J2025/Agent-External-Hub/issues/2) 为准。

参考影片：[GeeCooRC](https://www.bilibili.com/video/BV1XE3e67Edu/)。仅参考镜头语言，不复制原片帧或音频。

## Mario5 创作素材包 v1

[下载 ZIP](https://github.com/Miles-J2025/Agent-External-Hub/releases/download/mario5-creative-assets-v1/mario5-creative-assets-v1.zip)（150347818 字节；SHA-256 `234f9cc25b8d7fdcf7f52074142f26b3eb62c0c624ae3716c7b846ad7a7d4ccb`）。包含整机 Blender、GLB、部件、CAD、电设外观和镜头分析；内附逐文件 SHA-256。原始电路工程和个人影像未包含。

已不带凭据下载并校验 ZIP，解压 31 项且 CRC 检查通过；Blender 5.2.3 打开整机得到 344 个对象、153 个材质及 3 张打包贴图；GLB 导入得到 306 个网格对象。该模型为静态视觉装配，比例、机械配合和接线需自行复核。

**使用限制：**模型含混合来源内容，部分第三方部件的许可及再分发条件尚未核实。包可下载不代表相关权利已获确认。

## 官方结构参考

[SpeedyBee Mario 5 官方下载页](https://www.speedybee.com/mario-5-frame-download/)提供安装手册在线预览和打印件下载入口。该链接指向原提供方，并不表示获得对其文件的再分发权。手册可辅助理解结构，但不能替代可编辑整机。

## 部分素材：原创桨叶 v1

[下载桨叶包](https://github.com/Miles-J2025/Agent-External-Hub/releases/download/fpv-propellers-v1/fpv-propellers-v1.zip)（388962 字节；SHA-256 `004c895a1defd454f25ba69056633d33250a85de731e4278c86b24257d40bc3b`）。来源：归档中本地原创的 5 英寸三叶桨 A/B，基于公开规格制作的展示几何；版权所有者授权用于本次 FPV 动效协作，超出本次协作的使用或再分发须先联系所有者。参考规格：[HQProp](https://www.hqprop.com/hq-freestyle-prop-5x43x3v2s-2cw2ccw-poly-carbonate-p0233.html)。

包内含可编辑 Blender、GLB 和说明；几何为展示模型，左右旋向需制作时复核。材质与贴图已移除；不含整机。2026-12-13 从 Release 无凭据下载并解压，包哈希匹配；Blender 5.2.3 打开 .blend 和导入 .glb 均得到两个非空网格。此部分素材不解除核心模型的阻塞。

## 可选参考：Juno-2 Wide 开源机架

这是一副 2.5 英寸机架，**并非 Mario5，也不是完整飞机**，不能满足本任务核心要求。来源为 [Blacksheep909 的固定版本](https://github.com/Blacksheep909/Juno-1-FPV-Frame/tree/9d9f58917ddf8ebadc1ce465d33b3e5eed272341)，上游 [MIT 许可](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/LICENSE)，Copyright (c) 2026 Blacksheep909；再分发时保留完整版权及许可声明。

| 文件与下载 | 字节数 | SHA-256 | 用途 |
| --- | ---: | --- | --- |
| [机架片 1](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/stl/Juno-2-Wide-frame-part-1.stl) | 14849684 | `a69ffa7c423204ab7d353afe704005b6012d8dc92082dbddf85aef55ab6fb2c5` | 机架参考 |
| [机架片 2](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/stl/Juno-2-Wide-frame-part-2.stl) | 2068984 | `128ed3e61d952f84997c9d4961ccb667cade908605d39d52d27fb73d494ca1a9` | 机架参考 |
| [许可原文](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/LICENSE) | 1070 | `13e020103aebe6010981a041ec33cf157526e4f9a792d10b1e159ec633e35601` | 随副本保留 |

下载后可用 `sha256sum 文件名` 或 PowerShell `Get-FileHash -Algorithm SHA256 文件名` 与表中值比对。Blender 使用 File > Import > STL 导入；以 0.001 缩放将数值按毫米转换为米。两块主要为融合网格，无电机、电设和材质贴图；尺寸与装配方向仍需自行核实。

2026-12-13 验证：未提供身份凭据，从上述固定版本直链下载三文件，字节数和 SHA-256 均与表一致；Blender 5.2.3 工厂设置导入两个 STL 成功，分别为 148420 和 20679 顶点。该次验证仅针对 Juno 参考素材。
