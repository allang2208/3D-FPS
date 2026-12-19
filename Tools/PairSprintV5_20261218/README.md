# 双持战术冲刺 · V5 轨迹与 R3 接触

[制作目录](../../Docs/Production/README.md) · [前版选择依据](../DualPistolView_20261218/README.md) · [原 V5](../../SourceAssets/PistolDualWield20260914/SprintSmoothV5/) · [R3 手型和机构](../PistolFamily_20261217/README.md)

## 动作选择

M1911、Pit Viper 2011、沙漠之鹰两两组队时启用。按 6/8 或 9/11 的活动组分别选择右枪及左枪，含三种同型与六种有方向的混搭。单枪、手枪配其他装备、含其他枪型的组合维持原路径。物品、射击、换弹、配件和联机时钟未改。

- 读取 V5 左右两份 M1911 原始 Blender 工程中 sprint 和 sprint_empty 的原生半帧键。一周期为 1 秒，120 Hz，共 121 个样本，首尾共用闭合姿势。手肘先行、枪身跟随和落脚缓冲均来自原曲线。两手使用同一个步态相位，左手保持自身轨迹中的半周期领先。
- 每把枪各自沿用 R3 的手掌、指节、活动件相对枪根变换及弹药显示。固定 V5 肩部位置，按目标骨长求离原肘部轨迹最近的肘位，再由前臂扭转辅助骨分担滚转。R3 的待机、起停权重、开火、装填、检视和近战节拍保留。沿用本手握点空间的过渡方式，另一手独立。
- [双持动画](../../Content/Weapons/PairSprintV5_20261218/) 共 12 条。Viper 沿用套筒修复版，选用现有 [V9 左侧网格](../../Content/Weapons/PitViper2011/Mixed20261218/) 和[新右侧网格](../../Content/Weapons/PitViper2011/PairSprintV5_20261218/)。原有 Viper 网格均保留。右手换装配置在 modular_outfits.json 中按两种角色追加，不覆盖其他项。
- [资源选择](../../Source/FPSGAME/Weapons/PistolPairSprint.h) · [装备](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp) · [步态](../../Source/FPSGAME/Weapons/PistolDualWieldComponent.cpp) · [混合](../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp) · [预加载](../../Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp)。

## 制作和回退

工作目录 Work/PairSprintV5_20261218。先用 Blender 5.1 后台运行 capture_v5.py 读取旧源，Python 3.11 运行 fit.py 与 R3 接合，再用 Blender 运行 export.py 和 right_arm.py。后者依赖 ViperSlideRear_20261218 的修复版场景。stage.ps1 在 F:/FPSGAMEData/ArtProduction/PairSprintV5_20261218/Stage 生成包，publish.ps1 安装新路径，when_free.ps1 按工程空闲状态编译 FPSGAMEEditor。

[文件清单与源码前后副本](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PairSprintV5_20261218/Files.json) · [发布包记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PairSprintV5_20261218/published.json) · [换装键](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PairSprintV5_20261218/outfits.json)。回退时按 Before 和 Release 的源码差异撤销对应修改，再构建 FPSGAMEEditor。仅撤销新增的衣装键，保留其他并行修改。R3 原资源保持可用。上一版实机对比录像是选版依据，本批未进行实机或联机验收。
