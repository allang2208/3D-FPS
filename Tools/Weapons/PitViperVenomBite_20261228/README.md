# Pit Viper 2011 · 剧毒蛇咬 / Venom Bite

[制作索引](../../../Docs/Production/README.md) · [存储边界](../../../WORKFLOW.md#41-存储分配与文件操作边界)

**单持重导入入口**　检视抛接弹已随 [ViperInspectRound_20261229](../ViperInspectRound_20261229/README.md) 接入。请使用[含展示弹的单持 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperInspectRound_20261229/SK_VB05_single.fbx)。下文原批次的单持模型为基础母版，其他派生仍使用原有路径。

## 剧毒蛇咬 · 毒液飞溅与中毒概率（2026-12-29）

[最终构建回执](../../../Saved/BuildEditor/PitViperVenomImpact-20261229.json) · [首轮链接记录](../../../Saved/BuildEditor/build-0639341144942854901-bb4f5979cd7645b698b00ce7fbe5ddbb.log)。首轮实际链接后因工程输入变化进入重排。最终 FPSGAMEEditor 增量构建零动作，完整性记录 Verified，2,269 个对象、2,039 个共享类型，输入与布局不匹配均为 0。改造文案门禁无违规。未运行游戏、联机或帧时测试。


- 沿用 `pit_viper_venom_bite` 的发射快照。每次直接有效命中仍存活的敌人，有 40% 概率附加 1 层中毒。射程、后坐力、稳定性、25% 附加魔法伤害、毒云与无上限叠层均沿用原规则。改造说明和设计图同步更新。
- [飞行弹](../../../Source/FPSGAME/Weapons/FPSBallisticsComponent.cpp)、[即时与穿透](../../../Source/FPSGAME/FPSGAMECharacterFiring.cpp)、[双持近障](../../../Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp) 在伤害前记录命中类型。怪物喷出液丝和液珠，干燥金属、石材、木材与玻璃沿表面扇形飞溅。近处硬面可使用不超过 0.24 秒的湿膜。水面、浸水河床沿用原水效。飞溅不加中毒、不派生伤害、不留下毒池。
- [角色观察端](../../../Source/FPSGAME/Characters/FPSPlayerBodyGunEffects.cpp) 沿用各手的表现网格和已有的遮挡射线。[机枪塔](../../../Source/FPSGAME/WorldGeneration/VillageSmartTurret.cpp) 对已获发送名额的蛇咬代表弹使用独立格式的终点回执替换普通回执，附带表面法线和怪物标记。无碰撞或被拦截时用零法线。远端只在[回放短光柱](../../../Source/FPSGAME/Weapons/FPSWeaponTracers.cpp)到达终点时消费一次。未逐粒同步。专用服保留结算和必要的表面分类，不创建本效果的渲染组件。
- 世界共享液滴批次上限 48，回补 96 个名额/秒，瞬时最多 24 个。按视角修正距离分为 17.5 m 内、17.5–36 m、36 m 外，单次申请上限 11、6、3，实际距离大于 72 m 时跳过，继续受共享流体预算和画质约束。8 cm 内 35 ms 重复点合并，液滴通过解析轨迹和命中平面裁切，不做逐滴场景查询。用现有 `M_AlchemyTransferGrain` 的 PotionColor 调绿色，湿膜复用 M14 空闲槽。以上为预算参数，未测帧耗。

## 剧毒蛇咬 · 绿色弹道（2026-12-29）

[飞行子弹](../../../Source/FPSGAME/Weapons/FPSBallisticsComponent.cpp)和[即时命中](../../../Source/FPSGAME/FPSGAMECharacterFiring.cpp)用发射时的 `bVenomBite` 标记。观察端使用事件所属手的已同步枪身，保持现有网络事件结构。颜色见 [VenomBiteTint](../../../Source/FPSGAME/Weapons/FPSWeaponTracers.cpp)，作用于短光柱、外晕和随弹光。汇聚螺旋及拖尾沿用附魔配色。没有新增材质或粒子资产。原厂 Viper 仍使用默认曳光。[构建回执](../../../Saved/BuildEditor/PitViperGreenTracer-20261229.json)。

## 剧毒蛇咬 · 被动与蛇咬（2026-12-29）


仅 `ue_pit_viper2011` 的 `body=pit_viper_venom_bite` 生效。原厂枪身、设计图 ID、解锁状态和已有配件不变。

- 有效射程 +15%，后坐力 -15%，枪械稳定性 +10%。`magic_from_physical=0.25` 从面板基础物理与附加物理之和计算附加魔伤，保留原有两类损伤。弹种、距离与暴击修正随本次攻击结算，物理和魔法使用各自的穿透、防御和飘字。一次接触只走一次伤害、修炼和击杀流程。
- 直接子弹接触由服务端按实际发射的武器实例判定。存活敌人每次有效命中独立有 40% 概率获得 1 层中毒。穿透可作用于下一名敌人。枪托近战、次生弹和持续伤害不再次触发蛇咬或连锁毒云。
- 致死伤害之前读取毒弹等共用中毒和狼蛛附魔的当前层数，合计后除以二，奇数向上取整。零层仍释放毒云但不施毒。每朵云持续 8 秒，半径 5 米，生成时立即覆盖范围内的敌人，再按 0.125 秒间隔处理新进入者。已成功施毒的敌人离开后重入不追加层数或刷新时间。不同毒云独立结算。中毒无玩法叠加上限，保留原有免疫和衰减规则。两类中毒的层数以 64 位整数合并后再折半，避免高层数相加溢出。
- 云的状态由服务端持有。客户端按服务器结束时刻显示已有的 `/Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas`，复用粒子，未接入怪物毒气的致盲或持续范围伤害。无独立的爆炸伤害。

## R5 当前游戏网格 · SlideRepair R2

[绑定模型](<F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/Rigs/VB05_Repaired_Single.blend>) · [七套姿态](<F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/Rigs/>) · [几何定位](<F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/repair.json>) · [导出范围](<F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/exports.json>) · [UE 资产回执](<F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/published.json>) · [套筒渲染数据](<F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/render_coverage.json>) · [R1 回退副本（归档）](../../../Docs/Publication/ViperShieldTracer_20261229/README.md)

左后方检视角度能透过套筒看到远景。上一版处理了多面共边，主外壳仍有一片连通区域的三角形朝内，单面材质将其剔除。R2 从 `SlideRepair_R1/Finish` 读取游戏几何，按共边方向传播并以有向体积选择朝外的一组，调整套筒 3,267 个三角形的绕序和对应面角法线。沿用原指向的材质和 UV 投影，原有顶点不移动。原厂 [ViperSlideRear](../../ViperSlideRear_20261218/README.md) 的两块照门下衬随套筒运动，补上两翼下方的狭缝，增加 384 个三角面。保留中间凹口、击锤通道和枪口位置。未改共享材质、动画或武器属性。

离线以原厂套筒为参照，从左右侧及斜后方采样。三角形索引共边数为零不能证明表面朝向正确，需区分背面剔除、真实开口、模型接缝和材质分区隐藏。仅对后部实壁区比较单面覆盖，保留设计开口。视角根据玩家截图估算，未采集 PIE 或游戏画面。

### R2 导入记录

后台队列批次 `0639340718355294429-e56825825b9f4ac1a68d7dfb7e60cb7d` 已保存七套网格。每套 LOD0 的 3,267 个目标面朝向均已纠正，原有其余 14,377 个面方向不变，新增 384 个照门下衬面。单持 LOD0 含手臂 156,650 面。左后方目标实壁在四档 LOD 中各采样 51,872 条射线，均未穿至背景。UE 自动生成低级 LOD 时仍有 0.01%～0.02% 多面共边提示。记录为实际导入网格的几何数据，不覆盖动画过程及实机画面。

### R2 制作和恢复

[正式包](../../../Content/Weapons/PitViper2011/VenomBite_R5/) · [最终绑定输入](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/Rigs/) · [保存回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/published.json) · [修复覆盖](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Game_R5/SlideRepair_R2/render_coverage.json)

- 展示母版为 [R5 编辑工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperVenomBite_20261228/Model_R5/Model/PitViper2011_VenomBite_R5.blend)，保留 R5 画面、嵌入式浮雕、[定稿 PDF](F:/FPSGAMEData/ArtReviews/Weapons/PitViperVenomBite_20261228/Model_R5/PitViper2011_VenomBite_R5.pdf)。从 [venom_model_r5.py](venom_model_r5.py) 调用旧版建模函数，按 [r5_scene.py](r5_scene.py) 打包，[render_saved_r5.py](render_saved_r5.py) 出图，[boards_r5.cjs](boards_r5.cjs) 允许缺少历史图板时仅生成定稿页。
- 游戏版读取 Game_R5 下 Hosts、Rigs/parts.json、art.json 与 SlideRepair_R2/repair.npz。保留 [game_rigs.py](game_rigs.py) 的 --rear-visibility 路径和 [retopo_r1.py](retopo_r1.py) 分区减面方法。最终 FBX、法线、贴图、图标、挂接和变形名沿用本批输入。历史对照或重放修复前差异时，先按[发布与恢复](../../../Docs/Publication/ViperShieldTracer_20261229/README.md)取回相应基线。不要直接拿初版 Rigs 替换正式包。
- [ue_install.py](ue_install.py) 通过队列使用。原批参数 VENOM_PROD 指向 Game_R5，VENOM_SLIDE_REPAIR 为 visibility。它依赖当时的前序版本散列，不能把它当作覆盖后续变更的通用命令。[收尾记录](../../../Docs/Weapons/viper-combat-closeout-20261229.md) 按保存后 LOD 分开列出纯枪与手臂面数。
- 基础造型来自 D_U 的 [Low Poly TTI JW4 Pit Viper 2011](https://sketchfab.com/3d-models/low-poly-tti-jw4-pit-viper-2011-2daaf7fe78604ee7941a4ad5fd4d0153)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本版修改长管外观、毒液芯、材质和刻纹。V2 原件与用户参考保留在本地。
