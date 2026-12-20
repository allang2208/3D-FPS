# 矿脉岩块变体：矿种唯一真源、空间加权与重建路径（2026-09-30/10-02/03）

温带丘陵含矿岩块的完整约定。资产 `/Game/WorldGeneration/TemperateHills/OreRocks/`
（M_HillsOreRock 母材质 + MI_HillsOre_{Iron,Copper,Silver,Gold} + SM_LS_Rock_00A_{矿种} 四变体网格）。

## 1. 矿种唯一真源（渲染/掉落共用）

`ATemperateHillsWorld::RockOreDefinition(uint32 Key, const FVector2D& At) const`
——渲染端（变体网格替换）与采集结算端（TemperateHillsProduction 掉落）**必须调同一份判定**，
且传同一候选格心，否则"看见的矿"和"挖出的矿"会漂移。函数可改内部公式，但签名/共用关系别破。

- 空间加权（2026-09-30 用户要求矿围绕岩石地貌+河床）：保底 0.08 + 坡度 (1−N.Z)×0.45 +
  地表碎石斑（复用地表材质的 Dry 公式 Noise 1411/1417/1459，石相地面才像有矿）×0.40 +
  河床带（Wet>.3 或 Distance<HalfWidth +0.55，泛洪区 Bank 衰减 +0.25）。
  `Roll=Key%1000 < Weight×1000`，矿种=`(Key/1000)%100`（25 铁/12 铜/4 银/2 金）。
- 变体网格：`OreRockVariantMesh(Key, At)` 在 GetPlacements **坡面+河岸两分支**都要替换
  `P.Mesh`（路径硬编码两处，注释互指）；TemperateHillsStreaming Stage==2 追加 4 变体预载。
  纯石保留 4 网格轮换；含矿统一 00A 单形态（辨识度优先，用户拍板）。 原因：候选动作的风格选择由用户决定，制作调用应接续已选动作而不是擅自批量替换。

## 2. 可采性 = 实例半径与 500cm 闸门（挖出过的教训）

采矿闸门拒实例半径 >500cm。原坡面 scale [0.7,2.1] 配 SphereRadius 884 时**全世界无可采岩块**，
"请寻找独立岩块"提示空转。定值：坡面 [0.30,2.00]（≈15.6% 可采小岩块+岩壁双峰）、
河岸岩 [0.30,0.75]（≈59% 可采，河床是可采矿的主要来源）；DA RiverRocks 必须填 4 网格，
空数组=河床零岩块。调分布先推这两处的可采比例，别只看材质。 原因：任务进度与场景实例有独立身份，目标显示和权威开门必须对应同一轮任务。

## 3. 材质要点（细节见 debug-validation 的回落诊断参考）

- 岩底+矿脉带+晶点遮罩，遮罩区混 OreColor/OreMetallic/OreRoughness；
  VeinScale/SpeckScale 烧成 Constant（免疫本项目 VectorParameter 运行时读零病史）。
- 网格 UV0 不可信 → 局部空间双平面投影；法线混合权重从局部坐标推（PixelNormalWS 进
  Normal 依赖树=编译拒译回落灰材质）。
- 四个变体网格 Nanite 关闭（3.7k 面 ISM 批渲染无收益）。

## 4. 重建与验证（Content 资产不进 git，脚本即真源）

- 重建：`UnrealEditor-Cmd FPSGAME.uproject -run=pythonscript -script=Tools/Production/build_ore_vein_rocks.py`
  （重跑会整体重建母材质/MI/变体网格并落盘）。 原因：该脚本会重建完整资源族，只有任务包含该重建范围时才应执行。
- 读回验证：`Tools/Production/verify_ore_vein_visual.py`（表达式数/参数/槽位/颜色）。
- 渲染验证：`-run=OreVeinPreview`（配方与深坑见 [材质回落与 commandlet 渲染验证台](../../ue5-debug-validation/references/material-fallback-and-commandlet-render.md)），
  产物 `Saved/OreVeinRocks/{plain,gold,iron,copper,silver}.png`。
- 已知遗留（2026-09-30 排查）：leadOre/sulfurOre（tribute 类）无获取途径，19+ 弹药配方
  引用它们=弹药链断；items.json 存在驼峰/下划线两套矿石命名分裂（ironOre 遗存 vs iron_ore
  实际掉落），合并视图查数值时注意。
- **实机验收欠**：离线四矿渲染 2026-10-03 确认可辨；游戏内色彩/可采手感未验。

## 5. 单矿脉绿色轮廓高亮、未装备十字镐提示与魔晶碎裂防卡顿标准（2026-12-13）

- **单矿脉 / 单 HISM 实例精准绿边**：矿洞 `AMineCavernOreCluster` 一个 Actor 含多簇魔晶，野外 `ForestHarvestOre` 为共享 `HISM`——严禁按整 Actor 开 CustomDepth。通过 `UResidentHighlightSubsystem::SetFocus(Player, Target, OnlyComponent)`（单 SMC）与 `SetFocusStaticMeshProxy(Player, Mesh, WorldTransform)`（客户端瞬态透明代理 `bRenderInMainPass=false, bRenderCustomDepth=true`，关碰撞/阴影/DF/RT，失焦自动隐藏、`Deinitialize()` 销毁）配合 `ColdSteelWorldInteraction::TraceFocusedOreVein`（复用 `FProductionResource::ResolveHit` 且 `Layer==1 && RequiredTool=="pickaxe"`），精准给任意单脉加 `M_ResidentFocusOutline` 绿色轮廓；未装备十字镐（`!UProductionToolComponent::IsPickaxeEquipped()`）时在 `ColdSteelHUDInteractHint` 弹出只读冷钢提示卡「`需要装备十字镐才能采集`」。
- **高面数可破坏矿脉 / 魔晶碎裂防卡顿六项铁律**：
  1. 严禁在挥击/碎裂单帧批量注册多组 Chaos CCD 刚体盒 + 高面 ClearCoat `UStaticMeshComponent` + 动态点光源 + 冗余 Cascade；改用 **1 个 `ForcedLodModel=2` 轻量化 `UInstancedStaticMeshComponent`**（碎裂 6 块 / 敲击 3 块、单次落地射线解析弹跳、`NoCollision`、全关阴影/DF/动态间接光/RT）。
  2. 命中/碎裂回调内**严格只用 `.ResolveObject()`，禁止同步 `.TryLoad()`**；所有碎块网格/材质/Niagara/音效在区域加载阶段由 `AddZoneAsset` + `UProductionHarvestSubsystem::Prepare(false)` 提前异步预载。
  3. 可破坏矿脉 SMC 须设 `bAffectDistanceFieldLighting=false`、`SetVisibleInRayTracing(false)`、`SetCanEverAffectNavigation(false)`，避免销毁隐藏瞬间触发 Lumen GDF/TLAS 重建卡帧；`ApplyDepletedVisibility()` 仅修改状态真正变更的单节点，严禁脏化同房兄弟节点。
  4. 临时副本矿脉（`bTemporary`）非致命挥击跳过全档案 `SyncRuntime()+Snapshot()` 深拷贝；致命碎裂的 `RefreshDrops()` 通过 `0.15 s` 定时器错峰出帧，并发碎裂特效上限控在 2。
- **矿洞可采集蘑菇随机池与联机晚进防复活（参考 `AMineCavernBoleteCluster`）**：
  - 同生态位多菌种（牛肝菌 `1×2` + 双孢菇 `1×1`）共用 `RollRandomSpecies()` 加权随机池与 `-5.2 cm` 埋地裙边 5 点足迹贴地，单簇固定产出 `1` 且静音上方横幅（左栏获取流照常提示）；丢弃到地面须把 `ItemId` 加入 `ColdSteelPickupConsumable::BuildConsumable` 的 `world_mesh` 白名单防掉白块。
  - 客户端流式地形就绪后的 `RebuildFloorSnapIfNeeded()` 建完簇后**必须紧接 `ApplyHarvestedState()`**（晚进已采簇直接跳过视觉组件创建），防止已采簇在地形回调后凭空复活；采集音效须指向工程实存且 `DefaultGame.ini` 常驻 Cook 资产并静态缓存。

## 6. 2026-12-20 升级版 5 矿脉 2K PBR Nanite 规格与白崖矿洞金属脉池

- **5 矿脉 × 4 形态 Nanite 资产规范（`SM_LS_Rock_0{0..3}A_{Iron,Copper,Silver,Platinum,Gold}`）**：
  - Direct3D-S2 1536 原模（A 脊状主脉 / B 卧层条带 / C 耸立裂脉 / D 断层角砾），统一 **1.25×** 缩放匹配花岗岩石块、`-45 cm` 外扩地下岩根防浮空、`3–4` 凸包 UCX、开启 **Nanite** + 4 级回退 LOD（`[1.0, 0.42, 0.20, 0.07]`），单槽 2K PBR 贴图（`BC sRGB` / `N TC_NORMALMAP` / `ORM TC_MASKS`，`NeverStream=False`）。
  - **UE 5.8 主材质双标志硬门禁**：所有挂在 Nanite + HISM 岩体上的共享母材质（`M_HillsIronVeinMV`、`M_HillsPreciousOreMV`）必须**同时**设置 `used_with_nanite=True` 与 `used_with_instanced_static_meshes=True`，缺 `used_with_nanite` 会在运行时/打包静默回退默认灰模。
  - **禁止在矿洞覆盖单槽材质**：新版矿脉已把暗岩基座与金属矿带统一烘焙在单槽 `MI_OreHost_{Mineral}_*` 中，矿洞生成时不可再把 slot 0 覆写为旧双槽时代的 `MI_OreHost_Cavern`（会洗掉矿带颜色）。
- **白崖矿洞金属矿脉刷新与联机接地**：
  - `AMineCavernOreCluster` 保留蓝晶房（`M18/M20/M22/M24/M26/T1/T5`）原有 `magic_crystal_ore` 魔晶脉，在 `R10`（4 处：铁 55% / 铜 43% / 银 2%）、`R11`（5 处：铁 45% / 铜 50% / 银 5%）与 `R12`（6 处：铁 38% / 铜 54% / 银 8%）共 15 处干地壁龛仅刷新 **铁矿 / 铜矿 / 极低概率银矿**，**严格 0% 铂金、0% 金矿**。
  - 矿种与形态由已复制的 `RoomCode + ClusterSeed` 确定性抽取，9 点干地物理射线接地（`≤8°` 阻尼贴坡）并在客机分区就绪后走 `RebuildFloorSnapIfNeeded()` 补齐对齐；加载界面分区预载全部 12 款金属脉网格及掉落物材质，节点关 DF/RT/Decals/Nav 防碎裂卡帧。
