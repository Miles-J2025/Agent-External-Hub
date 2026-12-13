# Jumper T20 · 2023 年 6 月样机

[T20-CAD-01 · #5](https://github.com/Miles-J2025/Agent-External-Hub/issues/5)　|　[参考与尺度](参考与尺度.md)　|　[验证与使用](验证与使用.md)　|　[许可证](LICENSE)

以 RcBoy 开箱和拆机中可互相核对的 2.4 GHz T20 为基线。外观识别点是折叠短棒、单 SMA、银色提手与黑色摇杆框。内装使用绿色板组，右杆背面可见双金属摩擦片。保留原样机的六键文字和屏幕朝向，屏上内容为自绘示例。排除 T20S 的其他摇杆组件、V2 风扇、Gemini 双天线和后期黑色替换板。

## [下载 v1.0.0](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/tag/T20-CAD-01-v1.0.0)

推荐先打开主工程。全套文件见 [manifest.json](manifest.json)。下载文件放入同一目录后，可运行 `python src/verify_files.py downloads` 做离线校验。

| 直接下载 | 内容 | 字节数 | SHA256 |
|---|---|---:|---|
| [Blender 主工程](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/T20-CAD-01-v1.0.0/T20-2023-06.blend) | 四场景与完整拆解时间线 | 4918594 | `1227b4eb880fd546e03cf908b8160a8b442352a7c30769a7c3213a083cdeb96c` |
| [GLB 通用模型](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/T20-CAD-01-v1.0.0/T20-2023-06.glb) | 米制层级与 48 帧操作动作 | 41750408 | `8cbaa39867111f8f3838c8983a025e7bc56abb8839512e85354235349e33675b` |
| [整机封面](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/T20-CAD-01-v1.0.0/T20-hero.png) | 2560 × 2125 原尺寸 PNG | 4703606 | `78d756f2ac563d353966650ce1bbbb9a2ab6cb3b9b7326bac5a6fb8c5a521e85` |
| [17 张渲染图](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/T20-CAD-01-v1.0.0/T20-previews.zip) | 外观、内部、板组正反面、局部与爆炸图 | 55637901 | `3a8e56d1beb946b282715cd52fd7d3f83be6d47448760cc2aef4cb18109462b0` |
| [7 秒拆解](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/T20-CAD-01-v1.0.0/T20-motion.mp4) | 1200 × 768，24 fps，H.264 | 2291124 | `a503fb05075032679b70ad2df6717d577184801442aec209a3ee0ca2f0adfd57` |

![Jumper T20 整机及操作件](https://github.com/zhaozhongyu094-afk/Agent-External-Hub/releases/download/T20-CAD-01-v1.0.0/T20-hero.png)

## 打开与编辑

用 **Blender 5.2.4 LTS** 打开主工程，保持禁用自动执行即可。工程内置材质、灯光、几何、字体和说明，文本编辑器中可选 `T20 | 先读我`。在右上方切换场景，小键盘 0 切换相机，F12 渲染当前场景的活动相机。

| 场景 | 用法 |
|---|---|
| 01 · T20 | 主装配和全部可编辑零件。帧 1 为封面。用大纲视图选取父级或子件。 |
| 02 · PCB | 九块板共用原装配的数据。切到第 1 帧看主控芯片侧，第 2 帧看显示侧。 |
| 03 · Service | 第 119 帧，两半壳内侧并列。线束显示拔开后的示意姿态。 |
| 04 · Motion | 打开时为第 164 帧的爆炸状态。回到第 1 帧播放 7 秒拆解，镜头自动跟随。 |

主装配使用毫米，+X 向操作者右手，+Y 向天线，+Z 向操作者。操作示例在第 24 帧，第 48 帧回到静止。第 72 帧退盖，第 94 帧取出托架，第 119 帧分壳，第 164 帧展开主要总成。父对象记录证据、运动轴和分离位移。详细的修改、复验及批量渲染方法见[验证与使用](验证与使用.md)。

## 适用范围

可用于产品近景、拆解展示、动画和空间关系研究。1,860 个装配对象含空物体、字形、曲线和细节，数量不等于独立零件数。9 块 PCB 与摇杆拾取片分别建模。封装、间距、器件高度和孔位为影像估算。无法判断的板面留空，代用件单列。无实物测绘、制造公差、电气连接、运动极限或维修适配保证。

[MIT](LICENSE) 适用于原创代码、几何、程序材质和渲染，分发时保留许可声明。产品名称与商标属于相应权利人。第三方图像、影片及手册仅供本地研究，未随工程提供。本项目为独立重建，与厂商无隶属关系。
