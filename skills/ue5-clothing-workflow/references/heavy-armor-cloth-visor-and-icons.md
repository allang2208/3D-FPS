# 重甲下摆 Chaos Cloth、封闭头盔 1P 遮罩、标准图标与联机边界

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

> 沉淀自骑士重板甲（`KnightPlateSet20261201`）、苍穹秘典重铠（`ArcaneTemplarSet20261202`）与封闭头盔 1P 遮罩（`HelmetVisor20261203`）开发及联机/性能专项审计。

---

## 1. 重甲长袍下摆零穿模 Chaos Cloth 规范（方案 A）

1. **廓形与碰撞体优先**：
   - 严禁用线性斜率外推把裙摆撑成梨形/宽帐篷；采用**椭圆内切双胶囊**精确贴合大腿前后护甲深度（横向零鼓包）+ **重力累积单调微张包络**，保证自然修身轮廓与静息正净空（`+0.14–0.35 cm`，杜绝首帧弹飞）。
   - 碰撞配方落盘 JSON（`at_robe_collision_{jason,kaitlin}.json`），覆盖跨膝桥接、瘦身后臀、加厚下胫/踝与 `foot`/`ball` 球体，并经 `FPSMageRobeAuthoring.cpp` 数据驱动注入。
2. **开叉双翼强腿部跟随 + 胯甲投影区同权锁定**：
   - 钢制胯甲覆盖区内的布料与代理网格必须匹配钢甲同骨权重（防止布料穿出刚性胯甲）；胯甲下方利用前开/后叉双翼平滑过渡至单腿跟随（摆尾约 `50% thigh + 26% calf + 24% pelvis`），上臀闭合缝（`v ≤ 0.28`）保持 `pelvis` 封口防步态开裂。
3. **C++ `cloth_profile` 真参数 + 原生 Backstop 止回护盾**：
   - 避免仅通过 Python 零散改属性（历史排查发现多数参数静默失效）；由 `FPSMageRobeAuthoring.cpp` 读取 `cloth_profile` 按实测钢甲弧线写 37 方位角分段 `MaxDistance`（胯甲区 `0 cm` 锁死，下摆快脱逃 `p=0.55` 至 `15–16 cm`），启用原生 `BackstopRadius=9 cm`、`BackstopDistance=0.25–0.45 cm`（`bUseLegacyBackstop=false`），写入前**强制核验代理顶点法线全朝外 `inward_normals == 0`**（防止 Backstop 球反向顶飞布料）。
   - 重磅丝绒/绒呢推荐基线：`AnimDriveStiffness=0.15`、`AnimDriveDamping=0.25`、`Bending=0.16`、`CollisionThickness≈0.90–0.95 cm`、`SubdivisionCount=4`、`IterationCount=8`、`bUseCCD=true`。
4. **运行时联机与性能铁律**：
   - 专用服早退（`FPSModularOutfitComponent.cpp: GetNetMode()==NM_DedicatedServer`）；1P 隐藏世界胸铠投影时按身体的隐藏投影 LOD 复制骨骼姿态；房间镜面激活时恢复近处世界袍摆模拟；3P 与联机远端玩家采用 **`18–22 m` 滞回启停**（超距平滑归零并释放 LOD1/LOD2）；开叉显腿甲的重甲袍**不纳入** `WantsRobeStairSupport()` 遮腿逻辑。

---

## 2. 封闭式重甲头盔 1P 遮罩 + 高倍镜 ADS 实时挖空

1. **纯程序化轻量化材质（`HelmetVisor20261203`）**：
   - 用单份程序化 SDF 主材质 `M_HelmetVisor_Master`（总资产仅 `~65 KB`，零大贴图显存）驱动所有封闭头盔实例（`MI_HelmetVisor_{KnightPlate,ArcaneTemplar,SteelArmet}`），通过参数分别刻画眼缝轮廓、鼻梁脊与下护面呼吸孔；`player_body.json` 的 `head_equipment`（`jason`）与 `body_variants.kaitlin.head_equipment`（`kaitlin`）双体型同步配置 `first_person_overlay` 与 `hide_head_mesh: true`。
2. **高倍镜 ADS 保留头盔 + 实时目镜挖空过渡**：
   - 高倍镜开镜不强行淡出整副头盔（默认 `fps.Helmet.ScopeFade = 0`、`fps.Helmet.ScopeCutout = 1`），由 `UFPSHelmetVisorWidget::ComputeLiveScopeRelief` 实时将物理瞄具目镜圆环中心与双轴半径投影至屏幕 UV（含 `CalculateFirstPersonFOVCorrectionFactor` 修正与 `+0.010` 镜框余量），经 S 曲线光学失焦过渡自然衔接护目框与清晰镜内视野。
3. **联机、GC 与帧耗时边界**：
   - `FSlateBrush Visor` 必须加 `UPROPERTY(Transient)` 防止创建的 `UMaterialInstanceDynamic` 被 GC 回收。
   - 专用服早退（`GetNetMode()==NM_DedicatedServer`）；远端代理不建 Widget（`IsLocallyControlled()`）；`UpdateAppearanceVisibility()` 在 `HeadEquipmentKey` 的 `|owner`/`|world` 归属变化时自动重调 `UpdateHeadEquipment()`，兼容联机客户端 `OnRep_Controller` 晚于外观流送到达；`EndPlay` 与卸盔必须 `RemoveFromParent()` 防死后重生叠加泄漏；`NativePaint` 访问 `GetWorld()` 前判空、所有 MID 参数脏检查、非开镜不执行投影计算。

---

## 3. 重甲背包图标、二次强化公式与联机迁移/音频边界

1. **暗金属重甲背包图标与老档双端迁移**：
   - 运行时 `FColdSteelPreviewScene` 缺乏完整 ACES 色调映射与轮廓补光，暗金属重甲直接走实时棚拍易呈黑铁死黑。标准做法：离线以四点双侧轮廓补光按标准机位（战靴 3/4 俯视开口 `(0.58,-1.0,0.36)`、腿甲正视 `(0.08,-1.0,0.05)`、头盔 3/4、护手单只竖直、胸铠垂臂）输出目录 PNG（`fill=91%–92%`、`ctr=(0.50,0.50)`、`L=79–95`），在 `items.json` 显式置 `"ue_equipment_icon_mesh": ""`。
   - **联机老档防雷**：凡清空 `ue_equipment_icon_mesh` 或改写套装呈现字段，必须**同时**登记于本地读档迁移（`ColdSteelProfileLoading.cpp`）与联机客机/镜像同步（`ColdSteelProfileRuntime.cpp` 的 `CreateShadowModel` / `AdoptNetMirror` → `RefreshHeavyArmorPresentation`），否则联机客机与共享箱子中的老装备仍会回退黑铁实时棚拍。
2. **二次强化曲线与固定附加属性**：
   - 防御成长采用 `⌊Base + Per×L + Curve×L(L-1)/2⌋`（上限 `+10`），仅物防/魔防随强化成长，附加属性固定不随强化变动（在 `items.json` 与 `source-combat-items.json` 双写 `"bonusPerEnhance": {}` 显式置空，防止旧档残留成长）。
   - `CombatItemFormula.cpp` 的 `bDefinitionOwnedTuning` 须同步覆盖 `defense`（含 `magicBase/magicPerEnhance/magicEnhanceCurve`）、`bonusStats`、`bonusPerEnhance`、`enhancement`、`armorSet`、`setName`、`setBonusDesc`。
3. **联机套装结算与重甲拟音边界**：
   - 套装抗暴（`critRes`）、负面状态减时（`debuffDuration`）与动作体耗（`actionStaminaCost`）统一经 `ColdSteelAuthority::ForPawn(Pawn)` 读取（兼容单机/主机与监听服/专用服客机 `ShadowModel`），`ScaleDebuffSeconds` / `DebuffDurationMultiplier` 严格只缩 Debuff、不触碰任何增益 Buff。
   - 重甲移动拟音（`FPSFootstepAudioComponent.cpp`）：专用服三重铁墙跳过；**本机 1P 2D 播音不共享全局 `CON_ArmorFoley`（传 `nullptr`）**防附近重甲队友抢占截断，依赖本机 `ActiveArmorVoice` 单声道淡出防自叠；远端 3P 播音在 `SpawnSoundAttached` 前做 `> 2350 cm` 距离早筛。
4. **AlwaysCook 与包体意识**：
   - 重甲资产、头盔遮罩材质（`/Game/Characters/ModularOutfit20260924/HelmetVisor20261203`）与重甲拟音目录必须全部登记于 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook`。多武器独立骨架 1P 护手共 26 套，单套 LOD0 保持高细节可保证 1P 帧率与近景质感，但需留意打包总磁盘体积，后续封版前可按需对 3P 高模与远距 LOD 统一减面瘦身。

## 刚性甲片、蒙皮与制作源

- 胸背板、臂甲、护膝和护颈按实际甲片选取整片共用的骨骼权重。屈曲处把搭接的上下甲片分别绑定到对应肢段，硬包边和铆钉跟随所属甲片，锁甲领与软内衬保留自身变形。排查拉伸时，在同一体型的静止、跑步、蹲行和挥砍姿势中追踪同一条钢片边，同时观察与相邻头盔、袖口或下腿的间距。
- 苍穹胸铠的世界前臂、衬里和饰边定型输入在 `SourceAssets/ArcaneTemplarSet20261202/Cuirass/Components/`。按身体与 world/owner 配对保存，回放前核对顶点布局、面和材质槽；拓扑变化时把定型编辑转到新布局。布料优化从当前胸铠读取，改动限制在布料权重。普通重建沿用已批准的碰撞配方，新体型或明确重拟合时才生成碰撞输入。

## 隐藏投影与房间镜面

- 世界身体提供铠甲的姿态。本人第一人称下，`OwnerNoSee` 的世界胸铠仍可通过 `CastHiddenShadow` 投影；这时继续 CopyPose，暂停隐藏副本的 Chaos 求解。镜中显示世界头盔、胸铠与袍摆，排除 `OnlyOwnerSee`、相机手臂和本人低头身体。封闭头盔遮住的头发、胡须同步退出投影。照镜时启用近处世界袍摆，队友在主视野外也可能出现在镜中。
- 房间镜用眼点相对玻璃平面的对称点作为捕获位置，以玻璃四边建立离轴投影，近平面落在玻璃面。现用镜材质已翻转 U，捕获侧应与该约定配对。用户要求核对方向和尺度时，可固定视点，让有左右特征的甲片或标记横移已知距离，与理想平面镜的像素位移比较。
- 随机房间按已显示镜片的世界变换选择镜子，同一生成器的近处镜片共用捕获组件和 RT。注视镜面时，即使相机固定也按活动频率刷新角色姿态。换镜或离开后恢复原玻璃，撤销该驱动的镜像状态；闲置和驱动销毁时解除纹理引用并释放渲染资源。

联机穿戴和独立端点的核对方法见[外观档案同步](../../_shared/ue5-save-load-replication/references/appearance-profile-sync.md#穿戴装备异步换装与联机核对)。镜面与布料的采样方法见[性能基线](../../_shared/ue5-performance-packaging/references/runtime-baseline-equivalence.md#镜面捕获与骨骼布料)。

## 重铠/Boss 精简 578p Chaos Cloth 裙摆与断肢遮罩防误切（2026-12-09）

- **精简 V8Final 求解器取代重型代理（约 6× 提速且摆荡更灵动）**：重铠开叉裙摆（如玩家 `ArcaneTemplarSet20261202` V26 与 1.40× Boss `SK_BlueCrystalKnight` V7）优先采用 `17×17×2 = 578` 粒子双面代理、`SubdivisionCount=2 / IterationCount=6 / SelfCollision=False`、`flipNrm=0` 朝外法线、胯甲下方 C2 净空微扩、`0.88` 强单侧腿跟随（保持上臀后缝 `pelvis` 闭合）及双股椭圆内切大腿+跨膝碰撞胶囊，可彻底根治高幅度冲刺/弓步/蹲走大腿穿模同时保持钢甲顶点零变动。
- **带体表晶刺/硬饰 Boss 的选择性碰撞与全生命周期预算**：Boss 裙摆碰撞配方仅收录躯干/双腿/未断右臂，刻意不为体表晶刺建碰撞体（允许裙摆自然穿入装饰晶刺、严禁穿大腿）；运行时必须同时检查 `NM_DedicatedServer || IsRunningDedicatedServer() || IsDedicatedServerInstance()`（含 PIE 多进程专服）彻底跳过布料，本地按 `IsLocalController()` 相机实施 `1800 / 2200 cm` 滞回裁剪；进入死亡布娃娃或消散时立即 `ClothBlendWeight=0`、`SuspendClothingSimulation()` 并释放 `SetForcedLOD(0)` 与恢复 `URO=true`，禁止让尸体常驻 LOD0。
- **全身合模可断肢体遮罩必须加高度下限（Z-Guard）**：在基于玩家铠甲改造带可断手臂的 Boss 网格时，按 X 坐标与臂轴投影筛选待剥离/侵蚀手臂顶点必须附带高度约束（如 `Z > 94 cm`），否则会误切同侧低垂裙摆下沿导致局部缺面（`author_knight_master.py` 曾因此误切 2,541 面）。参考实现：`Tools/ArcaneTemplarSet/at_robe_cloth_optimize.py`、`Tools/Monsters/BlueCrystalKnight/author_knight_master.py`。
