# 传说枪身零残留切换、标准图标同步与全自动开火零卡顿规范

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，脚本从工程根或已配置的制作源根解析相对路径。

适用于为既有枪族新增传说级枪身改造（如 A762「电磁加速导轨」「魔力紫水晶」、AKM「魔晶护盾系统」「火长矛枪身系统」）、重构主枪/弹匣/专用配件及排查全自动枪械连射卡顿。

---

## 1. 传说枪身切换零残留隔离（1P / 3P / 改枪预览）
- **切换骨骼前清零武器覆写材质**：`A762EMRail::Apply`、`AKMBlackFalcon::SetFactorySightPose` 等切换 `SkeletalMesh` 前，必须清零非手臂槽的 `OverrideMaterials`（仅按 `MaterialSlotName` 保留 1P 裸手/服装臂槽覆写与各 LOD 隐藏段），杜绝从紫水晶切回电磁导轨或原厂时残留白陶/金件/紫晶材质。
- **重置全部 LOD 隐藏段与瞬态特效过滤**：`M4GunsmithPreview` 换模后须重置所有 LOD 的隐藏段；`AKMBodyExterior::Apply` 清理全部子外壳组件并关闭 `bAffectDynamicIndirectLighting`；所有瞬态枪口/电弧/雾气组件必须加标签 `WeaponTransientFX`，供 `M4DrumVisual` 与 `FPSPlayerBodyEquipment` 收集器过滤，防止电磁导轨电弧环或枪口光片漏入改枪预览与 3P 部件表。
- **切枪身即时清理专属态**：更换枪身时同步清空紫水晶雾气/枪口焰、电磁枪管电弧、并通知 `FPSPlayerBodyEquipment` / `FPSGAMECharacterProfile` 触发 `RefreshEquipment()` 刷新 3P 与袖口遮蔽（新增骨骼需登记 `Content/ColdSteelData/modular_outfits.json` 的手臂隐藏槽 `[7,8]`）。
- **枪身专属去挂片配件隔离**：当特定枪身需要去除原厂配件上的转接片（如火长矛 R23 去除 AKM 原后托 `4.10×0.50×3.80 cm` 方形挂片）时，严禁直接覆盖原厂共用后托资产；改为导出独立变体（`/Game/Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_*Stock`），经 `AKMRedRidge::PlateFreeStockPath` 统一路由覆盖 1P/3P/掉落/改枪台/3D 图标，零影响原厂与其他传说枪身。

## 2. 装备栏标准图标与改枪实时同步
- **统一走标准出图命令**：枪械装备栏 `800×320` 透明图标统一用 `ColdSteelWeaponIconCatalog -Definition=<id> -WithBodyVariants` 生成，严禁用离线临时截图替代。
- **材质骨骼标记与全枪刷新**：带自发光骨骼材质（如 `M_A762EM_Emissive`）必须置 `used_with_skeletal_mesh=True`，否则图标与 3P 会回退灰模；`UGunsmithSystem::Apply` 对所有枪械统一补发 `Icons->Request(*Committed, true)`，`ColdSteelInventoryWidget` 装备栏优先入队，`ColdSteelItemTooltip` / `UM4GunsmithWidget` 监听 `OnReady` 实时刷新。

## 3. 全自动枪械开火零卡顿清单（8 条硬门禁）
排查或新增高射速全自动枪械（含 A762 / AKM / M4A1 / HK416 / QBZ-191 / ASH-12 / LMG / 双持 G18 / Saiga-12K）时逐条核验：
1. **预热池化零连射分配**：`FPSWeaponFXComponent::PrewarmShotFX` 装备期预热弹壳池（`≥14`）、枪口 Niagara 池（`≥4`）、光束/曳光池（`≥6`）与 2 盏持久 `TracerLights[0..1]`（关闭 HWRT/Lumen/DF），连射热路径禁止 `NewObject` / `SpawnSystem` / 动态建 MID。
2. **禁止每帧解析 CVar 字符串**：曳光灯与轨迹 CVar 只在变化时缓存，严禁连射每帧在 Tick 查表解析。
3. **单发 `Snapshot()` 去重**：同一发子弹（尤其是霰弹多弹丸）复用单次属性快照，避免单发重复计算 `Snapshot()`。
4. **热路径零全图扫描**：连射/双持逻辑（如 `PistolDualWieldCombat`）严禁每发执行 `TActorIterator`。
5. **弹壳物理子步上限**：弹壳碰撞子步上限钳制在 `≤4`（原 `64`），防止高射速连射遇卡帧时物理子步雪崩。
6. **1P/3P 音频通道复用**：1P 轮转开火声道扩展至 `6` 路，远端 3P 开火复用预建 `UAudioComponent` 避免每发新建音频组件。
7. **单一持久武器点光 + 标量脏缓存**：枪管电弧/刃光收敛为单一持久点光替代 ~7 Hz 反复生灭；动态武器与枪盾 MID 写入（`A762AmethystComponent`、`AKMGunShieldComponent`）必须做标量脏检查（阈值 `>1e-3`），腰射静止态实现 0 次 RenderThread 推送，空闲态动态降频 Tick（`0.20–0.25 s`）。
8. **弹着点 ISMC 渲染隔离 & 拥有即预载**：`FPSImpactFXSubsystem` 弹着点 ISMC 禁用 HWRT/Lumen；3P 枪盾等半透外显设 `CullDistance = 5000 cm`；传说枪身、枪盾网格及触发音效纳入 `WeaponOwnershipPreloadSubsystem` 装备前异步预载。

## 4. 高模非 Nanite 枪身/专用后托 4 级 LOD 与导入固化
- 可动 1P/3P 武器壳体与专用后托均属 **F 类 Non-Nanite** 资产，绝不开启 Nanite；但凡面数较高（如 `38k–570k` 面的火长矛 R23 机身及 5 款专用后托），必须在导入脚本中通过 `StaticMeshEditorSubsystem.set_lods` 同步生成 4 级 LOD（`ScreenSize [1.0, 0.35, 0.14, 0.05]`），并在 `set_lods` 后重锁 LOD0 `use_full_precision_u_vs=True`、`use_high_precision_tangent_basis=True` 与各 LOD `build_scale3d`（对 50 万+ 面原件可采用 `1.0 / 0.25 / 0.08 / 0.025` 将中远距面数压降 75%–97.5%）。
- 注意：UE 5.8 `get_lod_screen_sizes` 在同进程 `set_lods` 后可能暂回 `[0.0, ...]`，验收时须在独立重启进程重载 `.uasset` 后核实持久化 `lod_screen_sizes == [1.0, 0.35, 0.14, 0.05]`。
