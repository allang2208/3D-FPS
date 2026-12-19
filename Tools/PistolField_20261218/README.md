# 1911、Pit Viper 和沙漠之鹰 · 第一人称冲刺及混合持握

[制作索引](../../Docs/Production/README.md) · [单持基础版](../SinglePistolFit_20261218/README.md) · [R3](../PistolFamily_20261217/README.md) · [Viper V2](../PitViperV2_20261218/README.md)

## 正式入口

- [动画实例](../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp) 在游戏线程判断左右手归属。有独立副手时，枪跟随持枪掌，不再把另一个手腕固定在握把。原双持双枪的独立动作路径保持原样。
- [混搭持握参数](../../Source/FPSGAME/Weapons/PistolMixedCarry.h)、[主手构图](../../Source/FPSGAME/FPSGAMECharacterViewmodel.cpp)、[副手枪](../../Source/FPSGAME/Weapons/PistolDualWieldComponent.cpp)、[刀斧](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriComponent.cpp)、[盾牌](../../Source/FPSGAME/Weapons/Shield/OffhandShieldPistolBrace.h)。沿用 6/8 和 9/11 同组判断，双手主武器和生产工具的占手规则不变。主手手枪按刀斧、书、盾、火把调整冲刺侧移。刀斧腰射下移、退近战回到新持姿，开镜解除倾斜。副手枪按单手刀斧、杖或火把区分外展位置，换弹与近战交回动作。非手枪副手原本的收起、装填和返回时钟不变。
- [Viper 混搭左手](../../Content/Weapons/PitViper2011/Mixed20261218/) 继承原左侧骨架和动作，替换为 V9 握持蒙皮。两种角色均在 modular_outfits.json 加入对应键。单持额外使用 PVGripSeat 和 PVSprintPad，分别在接触阶段与冲刺阶段局部修正掌根和食指。左主握、双枪版不启用这两个曲线。
- [沙鹰图标](../../Content/ColdSteelData/Icons/ue_desert_eagle.png) 及同名 uasset 用原枪身场景重新布光。游戏动态背包沿用 [手枪摄影棚](../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp) 和单独缓存版本。

## 检查依据

使用 FPSGAMEEditor -game、项目 L_M4RigValidation 地图、默认第一人称视角和独立临时档。capture.ps1 只在指定参数与独立存档前缀同时满足时驱动移动。按角色实际移动状态及动画权重记录 1024×576、30 帧每秒的视口。此次收枪指停止冲刺后回到待机，不含换槽入套。未修改正式存档。FieldB 为旧混搭，FieldC 为新混搭，Final 为 Viper 接触修形后的补录。SingleA 在键盘保护逻辑下未移动，不作证据。

- [原始帧](F:/FPSGAMEData/ArtReviews/PistolField_20261218/) · [单持及混搭影片](../../Work/PistolField_20261218/Delivery/) · [最终采样](../../Work/PistolField_20261218/Final/summary.json) · [混搭采样](../../Work/PistolField_20261218/FieldC/summary.json)
- record.py 以实际输出帧编码。grip_delta_mm 表示枪根在主握手掌坐标系相对起始帧的最大位置变化。副手持其他物品时，不把独立手的活动幅度当成握枪误差。枪身缩放和前后瞄具跨度用于排除模型大小突变。contact.py 借助上版 UE 导出数据对局部接触进行几何估算，手掌允许少量贴合侵入。未以骨点测量代替整个网格的碰撞检查。
- 实机范围为裸手、原厂枪、地面跑动和回握。混搭录像覆盖弯刀、战斧、晶牙匕首、魔法书、圆盾、火把和学徒长杖的 10 个组合。无全套服装、联机或战斗动作逐项回归。

## 制作与恢复

[归档清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolField_20261218/Files.json) · [图标与混搭网格](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolField_20261218/published.json) · [单持修形](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolField_20261218/seated.json)。发布宿主在 F:/FPSGAMEData/ArtProduction/PistolField_20261218 的 Stage 与 Pads。工作目录 Work/PistolField_20261218。依赖 PistolFamily_20261217、PitViperV2_20261218、SinglePistolFit_20261218、Nightjar_Game_20261217 和原沙鹰 Thumb_R12 制作源。

回退按两份包清单将 before 非空的旧资源恢复到相同相对路径，保留后续修改。新增独立网格可在撤回引用后保留。服装目录按 outfit-change.json 的键回退，不要覆盖并行更新。C++ 在本次前后副本之间只合并对应差异，重新构建 FPSGAMEEditor。
