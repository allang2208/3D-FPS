# 主手其他武器与副手手枪 · 动作和开火反馈

[制作索引](../../Docs/Production/README.md) · [双枪 V5](../PairSprintV5_20261218/README.md) · [混搭时钟](../MixedSprintFlow_20261218/README.md) · [下沉装填](../DualReloadLower_20261218/README.md)

## 装备与动作

[装备解析](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp)按活动组 6/8、9/11 选择武器。单手弯刀、晶牙匕首、单手斧、法杖或火把作为主手时，副手用自己的枪械骨架。主手空置时沿用左手单持，双枪仍按各自的双持规则处理。

- [持枪与冲刺](../../Source/FPSGAME/Weapons/PistolDualWieldComponent.cpp)复用现有左手动画。1911、Pit Viper 和沙鹰优先加载 V5 左侧的正常与空仓冲刺，保留 R3 抓握和机械动作。G18、DW715 和 RSh-12 使用各自的单臂循环。混搭副手按秒采样，起步、急停、再起跑共用连续进度。未新增动画包。
- [主手避让](../../Source/FPSGAME/Weapons/PistolMeleePair.cpp)与[姿态参数](../../Source/FPSGAME/Weapons/PistolMixedCarry.h)按五种主手分开。匕首的避让比弯刀短，斧头保留更大空间。法杖和火把仅影响副手构图，沿用原有开火权、技能与快速近战选择。
- 弹匣式副手枪在退匣前下沉，普通换弹坐实后回抬，空仓换弹等待复进。主手近战打断时保留已完成的装填事务，交接期间只叠加剩余的避让量。转轮逐发、快装以及单独补做复进保留原动作。

## 参数来源

[独立开火](../../Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp)从各自的装备快照读取横向倍率、连射扩散增长和额外后坐负载系数。保留 [FWeaponHandling](../../Source/FPSGAME/Weapons/WeaponHandling.cpp) 的模式表、稳定分反解、恢复时间及原有枪械配置。1911 原厂的两个 0.5 倍系数现作用于独立开火分支。枪匠与战斗统一 RSh-12 在单手近战搭配下的前握把限制，主手空置且使用双手握枪时按有支撑的状态处理。

[开火冲击](../../Source/FPSGAME/FPSGAMECharacterFiring.cpp)按实际开火手选择镜头弹簧。副手在发射时记录自己的回稳倍率，主手保留原通道。[回稳积分](../../Source/FPSGAME/FPSGAMECharacterWeaponState.cpp)使用相同的刚度、阻尼和衰减公式，[视角](../../Source/FPSGAME/FPSGAMECharacterCamera.cpp)最后合成两侧结果。创伤强度共用原有上限，视场脉冲继续取现有最大值。装备更换时清掉副手的旧脉冲。

## Gunplay 复用边界

| 现有机制 | 在项目中的使用 | 手枪适配边界 |
| --- | --- | --- |
| [视觉弹簧](../../Source/FPSGAME/Weapons/FPSVisualRecoil.h)与[回稳](../../Source/FPSGAME/Weapons/FPSGAMECharacterVisualRecoil.cpp) | 弹簧参数、稳定性回稳、连发增益 | 本次复用弹簧计算并分开副手镜头通道 |
| [轴向补偿](../../Source/FPSGAME/Weapons/RifleAxialRecoil.h) | PKM、M249 按时间扣除原动画后移，LMG201 使用参考曲线 | 可复用逐帧差值算法。步枪的后移量不适合直接套到手枪 |
| [主手视模](../../Source/FPSGAME/FPSGAMECharacterViewmodel.cpp) | M4A1、HK416、QBZ191 的 MW19 分支和 ASH-12 关闭额外片段增益，M24 使用独立标定 | 先判断动作本身已有多少冲击，防止叠加两遍 |
| [稳定握把](../../Source/FPSGAME/Weapons/LMGStabilityGrip.h)与[两脚架](../../Source/FPSGAME/Weapons/WeaponBipodDeploymentComponent.cpp) | 机枪持续射击、架设姿态改变稳定性和后坐倍率 | 配件动态修正已有实现，武器专属奖励保留在原武器上 |

本次没有给全枪种施加统一的动画幅度或播放速度倍率。R3 里已有的枪身上跳仍由原动画驱动。若进一步适配，建议按枪型、左右手、腰射和 ADS 分开提取握持组曲线，将经过标定的目标与片段中已有的整体位移和旋转相减。只附加差值，保持手掌、枪根和握点一体，套筒、击锤、末发挂机及开火时刻继续使用原时钟。

## 落盘与恢复

[正式构建入口](when_free.ps1) · [构建回执](../../Work/ReversePistol_20261218/build_receipt.json) · [源码恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ReversePistol_20261218/Files.json)

工作目录为 D:/FPS3D/FPSGAME/Work/ReversePistol_20261218。依照 Before 与 Release 的差异恢复对应源码，保留其他批次的修改，再构建 FPSGAMEEditor。未进行实机或主客机测试。
