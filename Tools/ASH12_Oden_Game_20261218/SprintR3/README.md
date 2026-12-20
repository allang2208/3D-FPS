# ASH-12 · 战术冲刺抬枪 · Sprint R3

[制作索引](../../../Docs/Production/README.md) · [基础动作](../README.md) · [左手接触 R2](../SupportR2/README.md) · [本批记录](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/Sprint_R3/summary.json)

2026-12-19。原厂、蚀日和蔷薇线使用同一套战术冲刺入口。正式动画仍在 `/Game/Weapons/ASH12/Oden_R1`。现有握持与松手参考、射击、换弹、冲刺移速和其他枪械的冲刺时钟不变。

## 跳变原因与改动

原路径虽然读取了 super_sprint_in，但实际升枪时从普通冲刺循环直接混到任意步相的高举循环。两种持枪的右锁骨局部旋转差可接近 180°。当最短弧换向，整条右臂的末端和随右手安装的枪就会偏离预期轨迹。单看武器相对右手的距离无法发现这种跳变。旧版左手也按此时左腕与枪身的相对距离推算松开程度，放大了偏移。

- [状态与时钟](../../../Source/FPSGAME/Weapons/M4TacticalSprintComponent.cpp) 只对 ASH-12 调整升枪。延续原先普通冲刺满 0.75 秒触发的条件，升枪时长 0.60 秒。前 0.28 秒从低持枪进入专用抬枪，之后由原动画继续驱动，0.425 秒起混入与脚步相位同步的战术循环。两路采样器交换时保持同一抬枪时间。过渡期间松键时从当前混合姿势退回，立即恢复冲刺则接着原来的姿势抬枪。
- [骨骼混合](../../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp) 和 [右手定位](../../../Source/FPSGAME/Weapons/ASH12SprintLift.h) 仅在 Oden 抬枪片段参与时启用。直接插值手掌与上、下臂的组件空间变换，从手掌反推肘、肩和锁骨位置。枪身保留两端相对右手的实际握点，枪口、瞄具和弹匣继续跟随武器根骨。
- [左手](../../../Source/FPSGAME/Weapons/ASH12SupportArm.cpp) 按专用抬枪段时钟松指。无握把时先离开护木，有握把时保留额外的手指绕开空间。撤手后从镜头左下方回到原 M4A1/HK416 的摆臂。取消动作时按剩余冲刺权重回握。

## 复现与恢复

[只读采样](read_ue.py) 提取正式动画的压缩后骨骼轨迹。[轨迹对比](measure.py) 按 120 Hz 在三档步幅和 24 个进入步相下，分别重建原过渡和新过渡，并单独采集升枪中断。最大单步位移以厘米计，跨度只在同一过渡内计算。它描述采样中的最大运动量，包含正常抬枪。右手握点误差指武器根相对右手与待机基准的差值。

[几何重建](geometry.py) 和 [接触检查](contact.py) 复用 SupportR2 的裸手、手套和实际下挂三角面。覆盖三款枪身、无握把和五种下挂，步相和步幅各取两种，松手段额外加密至 360 Hz。检查只针对本次抬枪路径和护木接触区域，未启动 PIE 或进行游戏与联机验收。离线结果不覆盖实际帧率掉帧、实时技能、所有服装和相机叠加。

工作目录为 `Work/ASH12_Oden_Game_20261218/SprintR3`。F 盘 [Sprint_R3](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/Sprint_R3/) 记录制作脚本、压缩采样、轨迹与三角面结果、构建日志及 integration.patch。回退时逐项撤回本批 4 个共享源码文件中的修改，另行移出新建的 ASH12SprintLift.h，然后重建 FPSGAMEEditor。保留其他任务的修改、Game R1、Support R2 和 Shots R1。NAS 待备份。
