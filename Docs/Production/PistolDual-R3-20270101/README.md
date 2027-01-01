# 双持手枪专项 R3 · 2027-01-01

[36 组逐项记录](Cases.md) · [共用台账](../outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx) · [台账回读](ledger.json) · [复核入口](../../../Tools/AssetHygiene/PistolDual-R3-20270101/README.md) · [R2 问题记录](../PistolChecks-R2-20270101/Diagnostics.md)

**36 组均通过。** 原始编号已回填，PI-POSE-R3、PI-RETURN-R3、PI-CLOCK-R3 与 PI-DUAL 已勾选。其余 324 条记录未变。手枪六项累计 325 条通过、24 条确认排除，仍有 11 条待处理。

## 变更

- [共用姿态](../../../Source/FPSGAME/Characters/FPSBodyDualPistolSource.inl)在第三人称双持原动作与过渡混合后，按各臂自己的屈肘方向限制过伸。肩臂与手掌反向补偿保持瞄准，不改变骨长。单手、混持、第一人称、原始动作与指节不重做。左右手使用各自的武器和动作，没有复制对侧姿势。
- [左轮回握](../../../Source/FPSGAME/Characters/FPSPlayerBodyRevolverReload.cpp)在该手结束换弹时停止沿用固定的换弹握点，枪身和装件随当前手掌一起回到原持握。整臂过渡仍由原动作负责。20 个含左轮的组合和其余 16 组对照均通过。
- [本地手部时钟](../../../Source/FPSGAME/Characters/FPSPlayerBodyActions.cpp)按手别、实例、装填方式与动作进度沿用同一轮的起点。[网络表现](../../../Source/FPSGAME/Characters/FPSPlayerBodyNetwork.cpp)在换弹类型改变或进度回退时避免跨段估算速度。弹药结算、装填时长、伤害与游戏配置保持不变。
- [联机检查](../../../Source/FPSGAME/Weapons/PistolPresentationWireAudit.cpp)首轮及重连都等待本阶段的两个实例、动作序列和远端绑定就绪，再独立启动两端的观察窗。超时记失败。上轮的总失败标志未细分原因，无法据此将四次失败都归因于玩法时钟。

## 复核结果

|项目|R2 原厂最大值|R3 原厂最大值|原条件|
|---|---:|---:|---:|
|肩腕距离占臂长|97.811%|96.198%|低于 97%|
|打断后回握位置偏差|1.2522 cm|0.00045 cm 以内|小于 0.5 cm|
|打断后回握角度偏差|6.7198°|0.0201° 以内|小于 2°|
|全部动作握点位置偏差|1.2522 cm|0.3101 cm 以内|小于 0.5 cm|
|全部动作握点角度偏差|6.7198°|1.515° 以内|小于 2°|

[身体采样](BodyR3-result.json)共 11,919 项断言全部通过。每组 26 类动作，包含双侧开火、单手开火、交错换弹、移动、冲刺、上下视角、打断及回握。采样骨长误差小于 0.000001 cm。手臂、原厂枪身和装件躯干穿入检测值均为零。不同动作的最大握点误差出现在 RSH-12 配 Dan Wesson 715 右手换弹、左手开火时。详见[指标](metrics.json)与[逐帧样本](BodyR3.json)。

[本机联机](WireR3-result.json)在主客机设置 60 ms 延迟和 5% 丢包。36 组均有[主机](WireR3/host.json)和[观察端](WireR3/client.json)通过记录。另有 [4 个重连样本](WireR3/rejoin.json)，分别是沙鹰搭配 Pit Viper、Dan Wesson 715、RSH-12 和沙鹰。固定 0.90 秒源帧，源时间容差仍为 0.06 秒，独立时钟年龄最小 3.62 秒，要求大于 2.5 秒。固定姿态用于检查时钟是否误重置，不代表公网完整时序、画面和手感验收。

本轮未重跑前次已过的双槽权威射击与弹药核对，沿用 [R2 同编号证据](../PistolChecks-R2-20270101/PI-DUAL.json)。现行[复用关系](../PistolChecks-R2-20270101/Reuse.md)保持不变。G18 大弹鼓、Pit Viper 赐福激光、三种战斧纹章与六条主书副枪限制单列，不受本次原厂勾选影响。

## 发布与恢复

[构建记录](build-v1.json)显示 V4.2 私有构建区编译并实际链接 FPSGAMEEditor，发布后两组复核都加载该批次。正式入口共 6 个文件，改前 103 份资料共 31,033,159 字节已逐份复制至 [F 盘待转存 NAS](F:/FPSGAMEData/RetiredSources/待转存NAS/武器/手枪/PI-DUAL-R3/20270101-1305/) 并按路径、大小与 SHA-256 回读。

恢复时先核对[改前清单](baseline.json)和[改后哈希](source-v1.json)，根据[共用姿态](PI-POSE-R3-switch.json)、[回握](PI-RETURN-R3-switch.json)或[联机](PI-CLOCK-R3-switch.json)的相对路径按需合并，保留后续工作。原位替换后无独立旧工程需删除。禁止以旧台账整本覆盖主表。
