# Pit Viper 2011 · 第二款传说改造外观 · DEB-01

[制作索引](../../../Docs/Production/README.md) · [存储边界](../../../WORKFLOW.md#41-存储分配与文件操作边界)

**单持重导入入口**　检视抛接弹已随 [ViperInspectRound_20261229](../ViperInspectRound_20261229/README.md) 接入。请使用[含展示弹的单持 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperInspectRound_20261229/SK_DEB01_single.fbx)。下文原批次的单持模型为基础母版，其他派生仍使用原有路径。

## 快近战与标定反馈 · PitViperQuickGripLockPulse-20261229

### R6 正式音效 · J 精密快门

选定双叶精密快门 J。每层 3 个变体，第三层主撞击位于 127 ms。原厂换弹和开火声保持不变。声音和图稿的旧版本已隔离，详见[发布与恢复](../../../Docs/Publication/ViperShieldTracer_20261229/README.md)。

- [母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/LockPulse_20261229/Alternates_R6/Selected/J/Masters/)和[来源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/LockPulse_20261229/Alternates_R6/Selected/J/provenance.json)。[原始切片配方](compose_shutter.py)仅在需重新制作 J 时运行。来源见同批 sources_r6.json，Ben Jaszczak 的 Free Firearms SFX Library 与项目金属实录按原始 CC0 许可使用。成品对照中另含 Viper 开火，不能作为声音分轨导入。
- 制作根为 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/LockPulse_20261229，试听根为 F:/FPSGAMEData/ArtReviews/Weapons/PitViperPenumbra_20261229/LockPulse_20261229。向配方和 [master_shutter_j.py](master_shutter_j.py) 依次传入两个根目录。射手本机异步加载，升层提示和第三层独立并发。正式倍率 1.40 / 1.45 / 1.55，声音优先级 2 / 2 / 4。[UE 回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/LockPulse_20261229/Alternates_R6/Selected/J/published.json)。[发布脚本](publish_shutter_j.py) 通过工程 UE Python 队列使用，VECTOR_LOCK_SELECTED 指向制作根下 Alternates_R6/Selected/J。仅覆盖本功能的 9 个声音包。
### 共用握持、标定与声音资源

- [第一人称动画](../../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp)和[握持节点](../../../Source/FPSGAME/Weapons/ViperQuickGripNode.h)按手区分 `ue_pit_viper2011`，原厂、剧毒蛇咬和矢量标定共用。用当前待机动画、握把姿势及修正曲线计算持枪手到枪根的相对变换。在动作分支及退出分支混合前应用，保留套筒、击锤、隐藏缩放和非持枪手的独立动作。未重导网格或动画。
- [目标标定](../../../Source/FPSGAME/Skills/PrecisionCalibration.cpp)以实际升层时刻驱动切角框、脉冲和三格标记。第三层约 127 ms 完成收束，305 ms 后仅保留既有橙色轮廓。每次绘制最多 24 个目标，共用一次顶点提交。续时不重播。 [射手反馈](../../../Source/FPSGAME/Weapons/VectorCalibration.cpp)将本次推进的层数只复制给拥有者。只在本地玩家绑定矢量标定枪身时请求已入库的音频组，专服跳过。

## 矢量标定 · Vector Calibration · Game_R4（2026-12-29）

[原始 R4 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/) · [正式 UE 资源](../../../Content/Weapons/PitViper2011/VectorCalibration_R4/) · [枪匠条目](../../../Content/ColdSteelData/gunsmith.json) · [设计图](../../../Content/ColdSteelData/items.json) · [状态表](../../../Content/ColdSteelData/status_effects.json) · [手模映射](../../../Content/ColdSteelData/modular_outfits.json)

### 机制和同步

- 枪身 `pit_viper_vector_calibration` 仅适配 `ue_pit_viper2011`。基础改造随发射装备结算，有效射程 +15%、腰射散布 -25%、后坐力 -10%、子弹物理伤害 +20%、暴击伤害 +25%。物理增幅只乘物理通道，暴击伤害加入攻击者原有加成池。原厂与剧毒蛇咬仍有各自独立外观与机制。
- [枪身与原有手模](../PitViperVenomBite_20261228/README.md) 共用 Viper 骨架。原生单持、双持、混持、冲刺与 MW19 枪身由 [PitViperVenomBite.cpp](../../../Source/FPSGAME/Weapons/PitViperVenomBite.cpp) 按选件分派。R4 使用独立枪口、机瞄与防滑纹显隐逻辑。枪身 ID、物品实例和枪口改造分别决定外观、充能和出射位置。
- [屏幕状态](../../../Source/FPSGAME/Weapons/VectorCalibration.cpp) 由服务端按当前持有者和武器实例分别记录。真实有效弱点命中增加 1 格，最多 10 格，满格仍闪光。充能不消耗，不随目标层数归零。状态随持有者 Actor 生命周期保存，未写入长期存档。材质用第 25、26 个索引传入格数与本地时间，利用 R4 玻璃的 UV 区域绘制橙色进度和短促微光。
- [目标状态](../../../Source/FPSGAME/Skills/PrecisionCalibration.cpp) 挂在已有的照明标记组件上。首两次弱点命中显示橙色四角框，初始层数按同一怪物共享，净化或死亡清除。第三次命中收框，进入 10 s 精密标定。标定期间有效伤害续时，普通命中不会被误作弱点充能。倒计时结束后需重新标定。通过原有深度代理和照明轮廓着色器区分红色与橙色，不发放照明箭经验或易伤。专用服务器不绘制。
- [武器](../../../Source/FPSGAME/Skills/ColdSteelSkillModel.cpp)、[机枪塔](../../../Source/FPSGAME/Weapons/FPSBallisticsComponent.cpp)、[法术与通用伤害](../../../Source/FPSGAME/Combat/CombatFormulaRuntime.cpp) 以造成伤害的一方计算暴击。使用原有的弱点判定、伤害构成、暴击倍率和结算顺序。继承已有暴击结果的弹射与延迟伤害不重复放大。缺少独立暴击数值的通用友军伤害采用基础 1.5 倍。

### 制作源与恢复

- [双版图标](vector_icon.py) 读 [R4 透明整枪](F:/FPSGAMEData/ArtReviews/Weapons/PitViperPenumbra_20261229/Model_R4/Render_01/Passes/LOD0_Hero.png)，依照手枪改造图标流程合成。制作路径为 [Game_R4](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/)。工程 Content 通过 D 盘联接落在 F:/FPSGAMEData/Content。
- 由项目队列调度 [枪身发布](ue_vector.py) 与 [共享轮廓的双色版本](ue_calibration_outline.py)，环境变量 `VECTOR_PROD` 指向本轮 Game_R4。源骨架和动画保持原样。骨骼网格使用各自原厂 LOD 设置，离线 Blender 四档网格另行保存。UI 装配目录由 [登记脚本](register_vector.py) 在两个发布回执齐备后定向写入。[登记前记录（归档）](../../../Docs/Publication/ViperShieldTracer_20261229/README.md) 以条目为恢复边界，不整表覆盖并行修改。

[UE 资源回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/published.json) · [轮廓回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Game_R4/outline.json) · [后台导入日志（归档）](../../../Docs/Publication/ViperShieldTracer_20261229/README.md) · [轮廓制作日志（归档）](../../../Docs/Publication/ViperShieldTracer_20261229/README.md)。正式保存 7 套骨骼网格、3 张 4K 贴图、屏幕主材质及实例、双色轮廓材质、2 张枪匠图标。每套 4 档 LOD，单持 67 个变形目标，其余六套各 8 个。UE 自动简化时报告约 0.07% 的边由两面以上共用，本轮没有改动已确认的 R4 源拓扑。文案门禁检查 19 个目录、1,001 个选项和 18 个附魔卷轴，零违规。没有启动游戏或进行联机与画面验收。


## DEB-01 后拨片边角精修 · Model_R4（2026-12-29）

[后拨片实模特写](F:/FPSGAMEData/ArtReviews/Weapons/PitViperPenumbra_20261229/Model_R4/Render_01/LOD0_TabDetail.png) · [四处细节](F:/FPSGAMEData/ArtReviews/Weapons/PitViperPenumbra_20261229/Model_R4/Render_01/Details.png) · [左后视角](F:/FPSGAMEData/ArtReviews/Weapons/PitViperPenumbra_20261229/Model_R4/Render_01/LOD0_TabRear.png) · [整枪](F:/FPSGAMEData/ArtReviews/Weapons/PitViperPenumbra_20261229/Model_R4/Render_01/LOD0_Hero.png)

[可编辑高模](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/Master/PitViper2011_DEB01_R4.blend) · [四档游戏模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/GameMesh/PitViper2011_DEB01_Game.blend) · [带材质 GLB](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/GameMesh/PitViper2011_DEB01_R4.glb) · [七套绑定源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/Rigs/) · [4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/Textures/) · [交付记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/Model_R4_delivery.json)

R4 继承 R3 对原图的轮廓定位，重新铺设后拨片的截面。两端圆弧收口，顶面压出八道浅槽，下沿采用双阶斜面。三角底板外圈接连续圆角，内侧下沉一圈，白色承托保留一条窄亮边。承托侧面的三处转角按同一曲率场更新位置与着色法线。顶面、侧壁与底板使用原图集中的三个分区，保留四个枪体材质槽、原动画分组和前方横拨片。

### 制作与恢复

- [R4 边缘造型](rear_tab_r4.py) 复用 [R3 侧影定位](rear_tab_r3.py)，从相同轮廓分别生成高模与各档网格。承托表面归 WPN_root，后拨片与底板归 WPN_Safety。左右外形沿用 R3 设定。保留原厂和建模输入，历史图板已隔离。
- 高模 555,848 个三角面。[分档统计](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/GameMesh/lods.json) 仅含枪体、默认端饰、弹匣和默认防滑面。LOD0 至 LOD3 依次为 107,266、77,560、52,566、39,736 个三角面，相比 R3 分别增加 11,386、2,926、738、546 面。独立 GLB 和七套 FBX 使用 LOD0。材质见 [4K 图集记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R4/Textures/atlas.json)。
- 恢复时使用以 `Model_R4` 开头的独立输出目录，保持与 Model_R3 同级。Blender 后台依次运行 [model.py](model.py)、[game_mesh.py](game_mesh.py)、[game_scene.py](game_scene.py)、[rigs.py](rigs.py)、[portable.py](portable.py)、[finish.py](finish.py)，双连字符后传入模型输出目录。原始侧视参考见 [R3 参考目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperPenumbra_20261229/Model_R3/Reference/)。


R4 直接依赖同级 Concept_R1/PV2011_DEB01_Concept_R1.blend、剧毒蛇咬 R5 母版、Hosts 以及 V2 的布局和配件映射。R3 只保留用户参考图。需要图板时从 [studio_r1.py](studio_r1.py) 输出同名 Passes，再执行 [studio_sheets.cjs](studio_sheets.cjs)，无旧版输入时跳过版本比较。保留了 [R4 终稿](F:/FPSGAMEData/ArtReviews/Weapons/PitViperPenumbra_20261229/Model_R4/Render_01/LOD0_Hero.png)和图标所需的透明原图。

基础模型 D_U · [Low Poly TTI JW4 Pit Viper 2011](https://sketchfab.com/3d-models/low-poly-tti-jw4-pit-viper-2011-2daaf7fe78604ee7941a4ad5fd4d0153)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本版改造外观、屏幕、表面与贴图。[实际网格统计与联机修复](../../../Docs/Weapons/viper-combat-closeout-20261229.md)。
