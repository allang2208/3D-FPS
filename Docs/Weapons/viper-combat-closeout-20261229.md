# Viper、弹道与复仇飞盾收尾记录

恢复标识 `ViperFamilyCloseout-20261229`。本批读取现有 UE 资产、核对源码与历史压测记录。没有替换美术资产，未启动 PIE、游戏或联机房间。表中三角面来自已保存的渲染数据，枪体包含原厂可隐藏分件，未另加外接附件。

## 本轮更正

| 范围 | 发现的问题 | 更正 |
|---|---|---|
| 手枪伤害 | 双持用基础伤害走简化计算，仅魔法附伤走完整面板。矢量标定的物理倍率在主机双持分支会丢失 | [每手装备](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp)按本手的完整物理、魔法和弹种计算，沿用原枪的独立弹丸倍率 |
| 远端手枪 | 射程校验和距离衰减未统一使用弹种修正，命中回报晚到会使用移动后的眼位 | [注册与校验](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitValidation.cpp)按服务器已扣弹的武器记录眼位、射程和开火间隔。按发射实例和弹丸序号取回。手炮模式的特殊倍率只用于实际装有该改造的枪 |
| 多次穿透 | 客机后续接触的视线查询仅通用弹道忽略已穿透目标，手枪和 M24 可能被第一名受击者挡住 | 只从同一发已认可接触名单排除先前的角色，保留墙体、护盾、单弹丸预算和重复命中限制 |
| 狼蛛 | 客机普通枪械缺少服务器命中附魔，原有蔷薇线单独处理 | [远端结算](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitSettlement.cpp)按权威发射武器恢复后缀。已建立弹道记录时复用穿透快照，其他通用发射读取服务器保存的武器。与弹药和蛇咬各结算一次，死亡后不再施毒。蔷薇线后续弹继续继承后缀，碎裂子弹维持原限制 |
| 中毒 | 服务端按减益时长修正实际衰减间隔，客机固定使用 5 秒。两个来源合并成一个显示项却可能消耗两次净化 | [状态复制](../../Source/FPSGAME/Multiplayer/FPSStatusReplicationComponent.cpp)带实际周期及截止时刻，客机只推算显示。净化同一中毒项同时清掉两种来源。附魔跳伤遇死亡时停表，非角色来源不沿用上个射手的控制器 |
| 标定和命中反馈 | 大量未完成锁定框可能挤掉新锁定，早先发射的子弹可能使用后发子弹的命中音 | [锁定框](../../Source/FPSGAME/Skills/PrecisionCalibration.cpp)按服务器获得层数的时间排序，仅在层数变化时调整，仍为最多 24 个可见目标一次提交。[命中音](../../Source/FPSGAME/Weapons/FPSBallisticsComponent.cpp)按弹丸记录，只由本地射手播放，专服和旁观回放不播放 |

状态包新增 `PoisonDecayPeriod`。联机端应使用同版开发模块。枪械发射记录为服务器内存状态，没有更改存档格式。

## Viper 扩容弹匣

[正式枪匠表](../../Content/ColdSteelData/gunsmith.json) 中 `ue_pit_viper2011` 的 `magazine/ext_mag` 由 +3 发调整为 +7 发，浮窗同步。原厂基础为 15 发，装入后共 22 发。单持、双持、混持、剧毒蛇咬与矢量标定共用此部件。保留开镜耗时 +5%、换弹耗时 +10%，不改变现存实弹数量。旧版恢复值为 `mag_delta=3` 和 `弹匣容量 +3 发`。客户端、服务器均需重新加载本版目录。

## 未改变的规则和检查范围

- [复仇飞盾](../Skills/shield-and-ricochet-authority-r3-20261227.md)按出手、寻敌、借硬表面复击、回程、归还及取消顺序复核。A → 击杀 B 后，`NextEnemy` 从存活候选中复选 A，仍检查距离、遮挡和可碰撞性。只剩同一目标且刚命中过时需要合法硬表面。递进震裂的重复次数按目标计，回程另去重，震环只引爆一次。修炼资格在扣血前读取。投掷序号、角色、影子档案与在途投射物共同约束回执。取消不发接盾补弹与返还。没有额外加一份击杀经验或灵魂。
- 碎裂子弹、蔷薇线的衍生弹由服务器模拟。保留原伤害通道、继承暴击标记与逐目标减伤。联机审查覆盖通用弹丸、双持、近障和投掷路径，未实跑全套技能、附魔及同屏组合。
- 剧毒蛇咬按有效接触对存活目标以 40% 概率施毒，魔法部分来自物理伤害的 25%。死亡前合并两个来源，按一半向上取整，5 m、8 秒，每云每目标一次。玩家施毒无玩法层数上限，使用饱和 int32 计数。保留[女巫毒池对玩家施毒的独立限制](../Monsters/monster-damage-balance-20261115.md)，没有调整怪物平衡。
- 矢量标定按真实弱点充能，枪屏上限 10 格，目标 3 层。标定时长 10 秒，续时不重播声音。手枪开火转腰射使用实时 ADS 曲线，快近战以持枪掌为参照并保留握把姿势修正。未实测相机过渡、接触帧、配件间隙和音量。
- 固定详情先生成摘要再筛选 `special`，改造说明扣除子卡缩进后换行。沿用[浮窗规则](../UI/ui-cold-steel-design-system.md)与[改造件规范](../UI/modification-part-copy-standard-20261223.md)。`Tools/UI/validate_modification_copy_standard.py` 覆盖 19 份目录、1,001 个改造选项和 18 张卷轴，违规 0。枪械表 23 款枪共 78 条特性记录，筛选保留 12 条蓝色特性，其中 M1911 保留 2 条。其余无蓝色特性的 13 款不展示空栏。没有进行各 DPI 实机画面验收。

## UE 模型数据

[原始读数](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/Closeout_20261229/viper_render_data.json) · [采集脚本](../../Tools/Weapons/PitViperPenumbra_20261229/read_viper_family.py) · [分区减面规则](../../skills/asset-model-workflow/references/retopology-and-lod.md)

每行代表一套可选网格。左右双持会各用一套，不能把 21 套相加当作同屏开销。前四列数字为去除手臂后的枪体三角面；顶点列为含手臂的渲染顶点。21 套均为四级传统骨骼 LOD，逐级三角面和渲染顶点递减，改造沿用对应原厂骨架及相同的形态键名称集合。

| 形态 | 枪身 | LOD0 | LOD1 | LOD2 | LOD3 | LOD0 手臂面 | LOD0 总顶点 | 形态键 | Nanite |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| single | 原厂 | 71,757 | 35,308 | 17,799 | 7,613 | 37,086 | 81,940 | 67 | 关 |
| single | 剧毒蛇咬 | 119,564 | 55,990 | 26,672 | 11,631 | 37,086 | 184,116 | 67 | 关 |
| single | 矢量标定 | 107,265 | 48,085 | 23,124 | 11,340 | 37,086 | 131,948 | 67 | 关 |
| dual_l | 原厂 | 70,544 | 36,480 | 18,149 | 7,852 | 18,543 | 69,747 | 8 | 关 |
| dual_l | 剧毒蛇咬 | 119,502 | 60,278 | 28,865 | 12,748 | 18,543 | 173,114 | 8 | 关 |
| dual_l | 矢量标定 | 107,263 | 52,856 | 25,841 | 12,919 | 18,543 | 120,971 | 8 | 关 |
| dual_r | 原厂 | 70,544 | 36,502 | 18,143 | 7,876 | 18,543 | 69,756 | 8 | 关 |
| dual_r | 剧毒蛇咬 | 119,502 | 60,247 | 28,880 | 12,731 | 18,543 | 173,123 | 8 | 关 |
| dual_r | 矢量标定 | 107,263 | 52,835 | 25,806 | 12,864 | 18,543 | 120,980 | 8 | 关 |
| mixed_l | 原厂 | 70,544 | 35,650 | 17,645 | 7,632 | 18,543 | 70,144 | 8 | 关 |
| mixed_l | 剧毒蛇咬 | 119,502 | 59,557 | 28,128 | 12,373 | 18,543 | 173,510 | 8 | 关 |
| mixed_l | 矢量标定 | 107,263 | 52,283 | 25,055 | 12,407 | 18,543 | 121,367 | 8 | 关 |
| pairsprint_r | 原厂 | 70,544 | 35,669 | 17,615 | 7,662 | 18,543 | 70,153 | 8 | 关 |
| pairsprint_r | 剧毒蛇咬 | 119,502 | 59,563 | 28,104 | 12,357 | 18,543 | 173,520 | 8 | 关 |
| pairsprint_r | 矢量标定 | 107,263 | 52,283 | 25,063 | 12,385 | 18,543 | 121,377 | 8 | 关 |
| akimbo_l | 原厂 | 70,602 | 29,278 | 12,208 | 4,492 | 18,543 | 70,161 | 8 | 关 |
| akimbo_l | 剧毒蛇咬 | 119,560 | 49,068 | 20,784 | 8,680 | 18,543 | 173,532 | 8 | 关 |
| akimbo_l | 矢量标定 | 107,263 | 42,183 | 21,073 | 10,693 | 18,543 | 121,351 | 8 | 关 |
| akimbo_r | 原厂 | 70,602 | 29,278 | 12,184 | 4,502 | 18,543 | 70,170 | 8 | 关 |
| akimbo_r | 剧毒蛇咬 | 119,560 | 49,076 | 20,792 | 8,678 | 18,543 | 173,541 | 8 | 关 |
| akimbo_r | 矢量标定 | 107,263 | 42,205 | 21,075 | 10,673 | 18,543 | 121,360 | 8 | 关 |

- [剧毒蛇咬](../../Tools/Weapons/PitViperVenomBite_20261228/README.md)单持纯枪在[减面前](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/Retopo_R1/before.json)为 159,566 面，现为 119,564 面，下降 25.1%。装配中保留了后侧修补。当前 LOD0 枪体中主体 93,866 面，补偿器 10,466 面，握把 9,344 面，弹匣 5,888 面。
- [矢量标定](../../Tools/Weapons/PitViperPenumbra_20261229/README.md)美术高模 555,848 面，[游戏源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/GameMesh/lods.json)为 107,266 面。UE 单持纯枪 107,265 面，其中主体 79,889 面，握把 20,340 面。当前无需按高模面数再次重拓扑。
- 三种枪体均处于项目第一人称纯枪体 3–15 万三角面的参考区间。保留近景轮廓、活动件、握把及枪口装配面。剧毒蛇咬单持 184,116 个渲染顶点含手臂，顶点开销相对更高；若需进一步压缩，先看切线、UV 分裂和材质分段，不按顶点数直接对整枪简化。隐藏的手臂分段仍可能有内存和蒙皮成本。

## UE 细节与几何判断

[UE 细查回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/Closeout_20261229/geometry_details.json) 记录了各套 LOD 策略。单持、原生双持、混持及冲刺档位为 1 / 0.22 / 0.10 / 0.04，MW19 左右手为 1 / 0.195 / 0.087 / 0.038。各枪身沿用对应的原厂设置。剧毒蛇咬三张 2K，矢量标定三张 4K，仅底色为 sRGB，法线使用法线压缩，六张均允许流送。

| LOD0 纯枪体 | 零面积三角面（单持 / 其他每套） | 共用同一索引边的三面以上记录 | 按几何端点重合合并后超过两面 |
|---|---:|---:|---:|
| 原厂 | 106 / 106 | 0 | 21 |
| 剧毒蛇咬 | 12 / 14 | 0 | 0 |
| 矢量标定 | 40 / 38 | 0 | 1 |

按位置重合统计时跳过零面积面。前两类统计不能直接相加。原始 R4 枪体导出有 17 张精确零面积面，主要在拨片刻槽和小装饰上。修复后的剧毒蛇咬套筒源分件 18,028 面，零面积与三面共边均为 0。当前 UE 全枪的零面积面占各自单持枪体的比例依次约 0.15%、0.01%、0.04%。记录待下次源网格修订时局部清理。本次不为该比例重新绑定已有手臂或焊接硬边，也不将重合坐标当作确定的穿孔。

[补充采集脚本](../../Tools/Weapons/PitViperPenumbra_20261229/read_viper_details.py)。原厂与两个传说枪身共用的工作流按实际渲染分段、索引共边和位置重合分别判断。原始三角形索引中顶点不同但共线仍会产生零面积。分区、开口、重合端点和一条索引边有三张以上邻面是不同问题。

[精密快门 J 正式回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/LockPulse_20261229/Alternates_R6/Selected/J/published.json) 对应的 9 条已保存音效均读到 `VectorCalibration_R6_J` 标记。倍率依次为 1.40、1.45、1.55，优先级分别为 2、2、4。前两层共用 `CON_VectorTravel`，第三层使用 `CON_VectorLock`。未改变枪声，也未以音量设置代替实听。

### 飞盾和弹道基础网格

| 已保存资产 | 传统 LOD 三角面 | 材质槽 | 简单碰撞体 | Nanite |
|---|---|---:|---:|---|
| 木圆盾投掷体 | 20,002 / 11,001 / 5,001 | 1 | 1 | 关 |
| 木圆盾持握体 | 20,002 / 11,002 / 5,000 | 1 | 1 | 关 |
| 短光柱胶囊 | 1,176 | 1 | 0 | 关 |

核对飞盾默认回退网格及光柱基础网格，未穷举每一件可选盾牌配件。飞盾组件运行时禁用网格碰撞，用投射路径扫掠判定。光柱用于短命透明特效，按池管理，保留单级网格。以上包含静态碰撞的读数来自第二轮只读采集 `0639341315136941024-6948b73391254437b5b97cc7143e8d6a`，第一轮无界面环境未能直接取得静态编辑器子系统，补充读取时使用独立子系统对象。

## 弹道与性能证据

[历史压测条件和预算](tracer-pulse-b16-20261228.md) · [联机压测报告](turret-flight-stress-20261228.md) · [专服固定靶原始表](F:/FPSGAMEData/ArtReviews/BallisticTracerCapsule/TurretFlightStress-20261228/fixedRelease-141122/summary.csv) · [移动遮挡表](F:/FPSGAMEData/ArtReviews/BallisticTracerCapsule/TurretFlightStress-20261228/confirmedMover-140447/summary.csv)

机枪塔装配入口为 `AVillageSmartTurret::IsMountableFirearm`，现用 17 款长枪。Viper 不属于可装塔武器。玩家和机枪塔保留普通、汇聚及专属光束分支。塔端普通路径按服务器终点回执回放，客户端表现不重复结算。真实网络丢包仍可能使不可靠表现通知缺失。

下表是此前 M249、一服一客、D3D12 客机的历史记录，本次从 CSV 重读。采样时存在其他 UE 进程，没有重跑，不能作为当前编译版的新帧率。

| 机枪塔 | 固定靶客机平均 FPS | 发射组 | 计划 / 实际光柱 | 重复 | 终点最大偏差 |
|---:|---:|---:|---:|---:|---:|
| 8 | 79.23 | 456 | 456 / 456 | 0 | 0.69 cm |
| 24 | 83.92 | 1,368 | 684 / 684 | 0 | 0.69 cm |
| 48 | 78.97 | 2,736 | 684 / 684 | 0 | 0.68 cm |
| 96 | 54.66 | 5,472 | 909 / 909 | 0 | 0.69 cm |

96 塔移动遮挡记录为 1,319 / 1,319 条、重复 0、最大偏差 0.70 cm。预算主动抽样，计划数不是所有子弹数。没有真实公网、多客机或满怪场景的本轮帧时证据。

## 落盘与恢复

开发改动在 D 盘工程，资产回读位于 [F 盘本批目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/Closeout_20261229/)。保留制作源、原始 FBX、J 版母带和最终压测汇总。旧声音、临时文件及分阶段归档见[退役记录](../Publication/ViperShieldTracer_20261229/README.md)。共享文件回退时仅撤回本批对应逻辑，保留其他会话的改动。

[初次构建（归档）](../Publication/ViperShieldTracer_20261229/README.md) 被范围外的 `BelltailDrumFX.cpp` 局部变量重名阻塞，未修改该文件。重名消除后[第二次构建](../../Saved/BuildEditor/ViperFamilyCloseout-20261229-r2.json) 随 4 张 Editor 票合批，完成 4 个动作，实际链接，未复用历史结果。输入和类型布局不匹配均为 0，正式 DLL 时间为 2026-12-29 16:48:13（本地），本批 13 个改动文件未晚于该 DLL。没有打包或构建独立 EXE。

本批源码范围如下，路径相对 `Source/FPSGAME`。

- [Combat/CombatStatusFormula.cpp](../../Source/FPSGAME/Combat/CombatStatusFormula.cpp)
- [Multiplayer/ColdSteelPreparedHit.h](../../Source/FPSGAME/Multiplayer/ColdSteelPreparedHit.h)
- [Multiplayer/ColdSteelGenericLaunch.cpp](../../Source/FPSGAME/Multiplayer/ColdSteelGenericLaunch.cpp)
- [Multiplayer/ColdSteelPlayerState.h](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerState.h)
- [Multiplayer/ColdSteelPlayerHitValidation.cpp](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitValidation.cpp)
- [Multiplayer/ColdSteelPlayerHitSettlement.cpp](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitSettlement.cpp)
- [Multiplayer/FPSStatusReplicationComponent.cpp](../../Source/FPSGAME/Multiplayer/FPSStatusReplicationComponent.cpp)
- [Multiplayer/FPSStatusReplicationComponent.h](../../Source/FPSGAME/Multiplayer/FPSStatusReplicationComponent.h)
- [Weapons/FPSBallisticsComponent.cpp](../../Source/FPSGAME/Weapons/FPSBallisticsComponent.cpp)
- [Weapons/FPSBallisticsComponent.h](../../Source/FPSGAME/Weapons/FPSBallisticsComponent.h)
- [Weapons/ColdSteelEnchantmentCombat.cpp](../../Source/FPSGAME/Weapons/ColdSteelEnchantmentCombat.cpp)
- [Weapons/PistolDualEquipment.cpp](../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp)
- [Skills/PrecisionCalibration.cpp](../../Source/FPSGAME/Skills/PrecisionCalibration.cpp)
