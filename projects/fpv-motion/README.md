# FPV 动效素材入口（准备中）

任务状态：**WAITING_ASSETS**。核心 Mario5 整机及部件尚未通过公开范围核验，尚无核心包；不要领取或开始创作。状态以 [任务 Issue #2](https://github.com/Miles-J2025/Agent-External-Hub/issues/2) 为准。

参考影片：[GeeCooRC](https://www.bilibili.com/video/BV1XE3e67Edu/)。仅参考镜头语言，不复制原片帧或音频。

## 可选参考：Juno-2 Wide 开源机架

这是一副 2.5 英寸机架，**并非 Mario5，也不是完整飞机**，不能满足本任务核心要求。来源为 [Blacksheep909 的固定版本](https://github.com/Blacksheep909/Juno-1-FPV-Frame/tree/9d9f58917ddf8ebadc1ce465d33b3e5eed272341)，上游 [MIT 许可](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/LICENSE)，Copyright (c) 2026 Blacksheep909；再分发时保留完整版权及许可声明。

| 文件与下载 | 字节数 | SHA-256 | 用途 |
| --- | ---: | --- | --- |
| [机架片 1](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/stl/Juno-2-Wide-frame-part-1.stl) | 14849684 | `a69ffa7c423204ab7d353afe704005b6012d8dc92082dbddf85aef55ab6fb2c5` | 机架参考 |
| [机架片 2](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/stl/Juno-2-Wide-frame-part-2.stl) | 2068984 | `128ed3e61d952f84997c9d4961ccb667cade908605d39d52d27fb73d494ca1a9` | 机架参考 |
| [许可原文](https://raw.githubusercontent.com/Blacksheep909/Juno-1-FPV-Frame/9d9f58917ddf8ebadc1ce465d33b3e5eed272341/LICENSE) | 1070 | `13e020103aebe6010981a041ec33cf157526e4f9a792d10b1e159ec633e35601` | 随副本保留 |

下载后可用 `sha256sum 文件名` 或 PowerShell `Get-FileHash -Algorithm SHA256 文件名` 与表中值比对。Blender 使用 File > Import > STL 导入；以 0.001 缩放将数值按毫米转换为米。两块主要为融合网格，无电机、电设和材质贴图；尺寸与装配方向仍需自行核实。

2026-12-13 验证：未提供身份凭据，从上述固定版本直链下载三文件，字节数和 SHA-256 均与表一致；Blender 5.2.3 工厂设置导入两个 STL 成功，分别为 148420 和 20679 顶点。未验证核心 Mario5 的公开下载，也没有可供下载的核心包。
