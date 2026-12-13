# 三轴主控与独立单轴台架

## 采购选择

主方案使用 **BaseCam SimpleBGC 32-bit Extended 编码器授权版**，三个内置三相驱动、三个专用 SPI 口，配 CAN IMU Rev.C 和三块 AS5048A 轴端板。轴序在相机向外的方向为 **Camera → ROLL → PITCH → YAW**。核对 [32 位手册 §5](https://www.basecamelectronics.com/files/v3/SimpleBGC_32bit_manual_eng.pdf#page=18) 和 [编码器手册](https://www.basecamelectronics.com/files/SimpleBGC_32bit_Encoders.pdf)。板卡旧授权和无编码器固件可能不同，购买前要求卖家出示 GUI 中三路编码器选项和该轴序。采用厂家提供的匹配版本 GUI 与固件，表内为手动录入和核对值。主板没有自编译固件。

|方案|反馈和执行|可复用部分|取舍|
|---|---|---|---|
|传统无编码器正弦云台|机载 IMU 姿态误差驱动旋转磁场。小角锁相，失步后电角度可能不再正确|[STorM32](https://github.com/olliw42/storm32bgc) 的原理图、NT 模块划分及公开接口；[BruGi](https://github.com/jpmalkiewicz/brushless-gimbal-brugi-code) 的早期无刷云台控制思路|台架对比成本低。普通板、NT 方案和带编码器版本不能互换，固件与硬件开放范围分别核对。|
|主选三轴一体板|独立绝对轴角和相机 IMU，编码器固件支持矢量驱动。按电阻和电压估算限流|[板卡规格](https://basecamelectronics.com/simplebgc32ext/)、[GUI](https://basecamelectronics.com/downloads/32bit/)、[开源 Serial API](https://github.com/basecamelectronics/sbgc32-serial-api)|直接支持该轴序和 CAN，相机架上只需一块 IMU。原厂驱动闭源，不能把估计电流当作实测相电流。|
|备选三套 ESP32 + Mini v1.1|每轴 AS5048A + DRV8313，3PWM 电压模式 FOC|[SimpleFOC](https://github.com/simplefoc/Arduino-FOC) 及 [Mini 1.1 接线](https://docs.simplefoc.com/mini_v11_connect_hardware)。本目录实编译两种固件|便于隔离单轴问题。完整三轴另需主控、同步、姿态估计、坐标变换和看门狗，不在本机械版上直接替换。|
|需要量测电流时|Mini v2.3 / DRV8316 低侧三电流检测，选支持 ADC 与 PWM 同步的 STM32G4 开发板|[硬件版本表](https://docs.simplefoc.com/simplefocmini)、[电流模式](https://docs.simplefoc.com/foc_current_torque_mode)|要量 ADC 偏置、增益和方向，验证低侧导通采样窗、PI 限幅与过流截止后再调外环。不能复用 v1.1 的电流配置。|

功率级有三条半桥。PWM 只改变各相相对母线的电压与占空比，三线电机星点浮置，不接地。低速时反电势小，静止时几乎为零，单靠过零检测无法可靠给出手机保持姿态所需的转子角。编码器读到机械角 θ，矢量控制需要电角 θe = wrap(s × 11 × θ − θ0)。每轴独立标定方向 s 与电角零点 θ0。内层可给 q 轴电压，测流后才可反馈 d/q 电流。上层用陀螺角速率和加速度约束姿态，按三轴次序求各轴校正量。转子角只描述相邻两框，不能替代相机 IMU。没有外部航向基准时仍可能慢漂，先用短时间跟随，禁止宣称绝对航向锁定。

## 主板接线

参阅[接线图](wiring.svg)、[板正面](https://www.basecamelectronics.com/media/Extended/Ext_1.10.1_legendT1.jpg)和[背面](https://www.basecamelectronics.com/media/Extended/Ext_1.10.1_legendB1.jpg)。图示板底丝印 v3.7.2，结构包版本 1.10.1。逐个对照实物丝印，若版次不同，停下核对本版原图。以下行序是**从背面图上方往下读**，不可直接沿用到反面的线束插头。

|Extended 信号|ams 转接板 P1|施工要求|
|---|---|---|
|GND|8 GND|先核对参考地，线色不作依据|
|+5 V|1 VDD5V|核对该板的 5 V 接法。P1-2 为内部 3.3 V 节点，5 V 模式需 10 µF 去耦，不接外部负载。不要向裸 3.3 V 模块灌 5 V。|
|CS/PWM|4 SDA/CSn|三路独立片选，选择 AS5048A SPI|
|MOSI|6 A1/MOSI|主板源端串 47 Ω 起调|
|MISO|7 A2/MISO|编码器源端串 47 Ω 起调|
|SCK|5 SCL/SCK|主板源端串 47 Ω 起调。P1-3 PWM 留空。|

- 插座从上到下 ENC_ROLL、ENC_PITCH、ENC_YAW，板端图标 TE 1734709-6，对插 1470364-6。ROLL 的 SCK/MISO 与 UART2 复用，不再接串口外设。核对 [AS5048 转接板手册 §3](https://datasheet.datasheetarchive.com/originals/dk/DKDS-7/120560.pdf#page=6) 和[芯片供电、诊断寄存器](https://www.basecamelectronics.com/files/Encoders/AS5048_DS000298_3-00.pdf)。通用 AS5048B 是 I²C 版本，不能替换。
- 正面 BAT 上正下负。正面底边三组从左到右 YAW、PITCH、ROLL。每个插座只接本电机 U/V/W，三相次序和整定后保存的方向必须成套，换线就重新标定。电机原配 JR 线若不匹配，用转接线。禁止将相线接接收机、5 V 或地。
- 背面 CAN 从上到下 +5 V、CAN_H、CAN_L、GND，图示对插 Molex 0510210400。直接到 [CAN IMU Rev.C](https://basecamelectronics.com/can_imu/) 同名引脚，只使用一块 main/camera IMU。检查 ADDR/角色跳线，H/L 双绞。按 [CAN 总线端接图](https://www.basecamelectronics.com/files/SBGC_CAN_Modular_System_Connection_Diagram.pdf) 核实两端的 120 Ω，断电测 H–L 等效约 60 Ω 时不重复加，确认板上端接和料号再决定。IMU 额定 4.5–5.5 V，验证最远端压降。
- 接头前单独释放拉力，相线绞合，SPI 与功率线分束。大于 30 cm 依编码器手册 §3 在 SCK/MOSI 加源端串阻，MISO 同样处理，33–60 Ω 范围内用示波器核对接收端边沿。先用短线跑通，再逐段加长，监测错误计数。任何轴长线有毛刺或掉角，都先断开电机，缩短线束或加匹配的差分扩展器并重测。勿用滤波掩盖丢帧。
- 电池正极出线就近串 DC 保险、可直接切断正极的总开关，再到防反接的可拔插连接器。负极回 BAT−。用配套平衡插头监测各节，另配低压报警。USB、台源、锂电池不得直接并联，按板卡供电选择核实 USB 是否回供。DRV 地与信号地共参考，电机回流不走传感器线。

## 录入与顺序

|项目|首次检查的值或动作|通过条件|
|---|---|---|
|板与 GUI|备份原配置，选相同固件系列，先关电机输出、自动启动、跟随和外部指令|断电再上电，仍无自动动作|
|硬件轴序与极数|Camera–ROLL–PITCH–YAW，Outer tilt 0°，NUM.POLES 三路暂填 22|实测 11 个电周期/机械圈。SimpleFOC 填 11。电机安装相反时在标定中处理符号。|
|编码器|三路 AS5048A、SPI、1:1、绝对 14 位|空载以手逐轴转动。每次只改变对应角度，跨零连续，无 AGC/奇偶/帧错误，无干涉。|
|IMU|CAN、主 IMU，先静止零偏再按 GUI 做六面校准|依实装坐标用 GUI 选 Top/Right。向右倾、抬镜头和从上向下看顺时针转时，逐项观察预览模型与实物同向。勿从机械图直接抄符号。|
|绕组 R|2.66+ 手册的 R 为两端读数的一半。若确实测得 11.2 Ω 则填 5.6 Ω|分别录入各轴，不能直接录产品页 11.2|
|POWER / 限流|未用轴为 0，单轴由 0 向 8/255 小步上调，先关升压补偿及跟随。若版本有电流限制，按该栏单位先设单轴 0.15 A 等效上限，并用外部测流复核|255 是全母线电压标度。8 只是保守起点，不保证起转。电源限流、GUI 估值、相峰值、连续 RMS 四项分开记录。|
|零位|在装上机械限位前单独固定定子，拔下负载，依厂商步骤校准磁极方向和电角偏移。回到装配中位后校机械零位|避免自动搜极撞止挡。只有单轴无力矩突跃、断电复位后位置连续，才装入框架。|
|软件限位|R ±24°、P ±31°、Y ±85°，相对中位。优先用编码器相对机械限位，并另限遥控目标|断电先验证机械 R ±30°、P ±38°、Y ±100°。遥控输入限幅不能替代机械相对角保护。|
|控制|从关输出起，一轴一个小增益。I 先 0，P 只能很低，按厂商指引一点点加阻尼 D，再加 P，最后用尽量小的 I 消静差。禁用大幅自动扫频。|先稳内轴再带外轴。反向、尖叫或温升就降到 0，查方向、机械松动与采样噪声。用小角阶跃测实际带宽，实测共振前不承诺稳定效果。|

主控固件的限幅、供电、试载和故障操作见[台架与停机](台架与停机.md)。[单轴程序](bench/) 与三轴成品主控使用不同接线。三轴板的固件由厂家提供，只读工具 `python electronics/diagnose.py` 离线运行协议测试。用户确认 USB 端口且电机断开后，可加 `--port PORT --samples 5`，按实际波特率设置 `--baud`。程序只发 [Serial API v1](https://www.basecamelectronics.com/files/SimpleBGC_2_6_Serial_Protocol_Specification.pdf) 的 86 和 23 号空载荷查询，读取板号、错误位、IMU 角、母线电压和输出状态。关闭占用串口的 GUI，先核对设备。超时、校验失败或错误计数增长时停止。离线合成帧测试不能证明实板通信。
