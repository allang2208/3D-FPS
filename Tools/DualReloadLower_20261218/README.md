# 双持换弹下沉与回握

[制作目录](../../Docs/Production/README.md) · [前版取景](../DualPistolView_20261218/README.md) · [V5 双持冲刺](../PairSprintV5_20261218/README.md)

## 动作

适用于双持中的弹匣式手枪，包括 1911、Pit Viper、沙漠之鹰的三种同型及六种有方向的混搭。两只手分别采样。单持、手枪配其他装备、转轮装填和中途只补做套筒复进沿用原动作。

- [Pose 与 PairMagazineTravel](../../Source/FPSGAME/Weapons/PistolDualWieldComponent.cpp) 按各手实际播放时间换算源时间，再逆映射开头的甩匣变速。在 0.265 秒线性源时间到达最低点，早于退匣。枪、手臂和挂点配件沿弧线一起下移，最低点相机局部下移 46 cm、后收 4 cm、向同侧外移 2.5 cm，向下转 48°。不改变世界相机、瞄准目标或另一只手的位置。
- 可见的下降和回抬段采用各自的握枪姿势，只在下沉权重超过 86% 后混入原装填动作。以[单臂装填接触点](../../Source/FPSGAME/Weapons/WeaponReloadStages.h)和已装入标记决定回抬。普通换弹从源时间 1.095 秒回抬，空仓从 1.645 秒回抬，回程 0.39 秒。实际秒数随武器和装填倍率变化。保留原弹药结算、左右错峰、机械音、镜头反馈与射击解锁。
- [每手进度](../../Source/FPSGAME/Weapons/PistolDualWieldComponent.h)在取消后无后续动作时用最多 0.18 秒退回。其他动作接管或[重装装备](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp)时清除，防止偏移继承到下一把枪。

## 构建与恢复

[隔离模块回执](../../Work/DualReloadLower_20261218/Native/link.json)记录 57 个编译单元及独立链接产物。运行中的 UE 不加载该副本。[正式构建入口](when_free.ps1)等工程空闲后调用 [FPSGAMEEditor 构建](build.ps1)。未启动游戏或进行实机验收。

[版本清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualReloadLower_20261218/Files.json)由 [archive.py](archive.py) 落盘。恢复时只按 Before 与 Release 的差异合入对应版本并重新构建 FPSGAMEEditor，保留其他并行改动。
