# 副手单手斧 · 低位冲刺

[制作入口](../../Docs/Production/README.md) · [上一版混搭冲刺](../MixedSprintFlow_20261218/README.md) · [原有枪斧动作](../MixedPistol_20261218/README.md)

## 来源与适配

主手单持战术斧在[移动状态选择](../../Source/FPSGAME/Weapons/Kukri/KukriPresentation.cpp)中进入普通 Run，由[装备组件](../../Source/FPSGAME/Weapons/Kukri/KukriEquipment.cpp)加载 A_Kukri_Run。上一版副手取自双持蓄满冲刺攻击的 HatchetDualSprintReady。本版改用[主手普通冲刺作者源](../../SourceAssets/Kukri20261020/Clips/Run.json)，双斧攻击就绪动作保持原状。

- [镜像生成脚本](mirror_axe.py)使用项目已有的 Kukri20261020 和 DualKukriIdle20261025 骨架模块，逐帧重建 WPN_root、肩与肘。沿角色中线镜像位置，在斧刃平面翻转局部横轴，刃口保持向前。
- [循环数据](../../Source/FPSGAME/Weapons/Kukri/PistolAxeRun.inl)保留 80 个不同采样和 120 Hz 时间基准，末尾通过首帧闭合。
- [副手臂解算](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriComponent.cpp)采用上版混搭冲刺的共享进度。在进出过程中用斧柄中心定位，下降略早于转向，退出逆向交接。按既有副手挂点反算腕位，手掌与指节维持握柄，沿用现有双骨求解和扭转分配。枪手、其他副手装备、瞄准以及快速劈砍的动作源未改变。

## 交付与恢复

[后台构建](when_free.ps1) · [工作目录](../../Work/OffhandAxeRun_20261218/) · [恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/OffhandAxeRun_20261218/Files.json)

按 Before、Release 的差异一起恢复 OffhandKukriComponent.cpp 和 PistolAxeRun.inl，再构建 FPSGAMEEditor。保留其他并行改动。无需重导入网格或动画，未启动游戏或进行实机验收。
