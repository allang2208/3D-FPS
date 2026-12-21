# 4K PBR 通用配件升级、三挺机枪写实翻新与专服 3P 契约（2026-12-20/21）

**第一条（FPSGAME）　文件落盘与引用路径。** 先查 [制作目录与功能索引](../../../Docs/Production/README.md) 与 [存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)；新建通用配件隔离存放于 `/Game/Weapons/<Family>_YYYYMMDD/` 并登记 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook`，可编辑 4K 母本留存 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/<Family>_YYYYMMDD/Model_R2/`，旧模原位替换前做 SHA-256 备份至 `Backup_BeforeReplace/` 并在验收通过后按 `WORKFLOW.md §4` 归档。

---

## 1. 通用武器配件 4K PBR 与工业化建模标准
- **型号编号多样化**：严禁批量重复 `CB-01` 类单调前缀，按功能家族使用差异化工业代号（如 `FL-01` 枪灯、`RD-01` 全景红点、`M7-3B`/`KRS-42` 制退器、`NT4-S`/`KESTREL-9K`/`VEX-30M` 消音器、`KAG-45M` 斜握把、`VGR-90S`/`SVF-4K` 垂直握把、`HRX-8M` 共振握把、`PRX-7H` 棱镜阻手器、`VKT-68S` 伸缩后托），激光刻字沿用枪灯/镭射同系无衬线工业字体。
- **跨枪导轨与握持零穿模**：
  - 全部挂枪配件保持 `Non-Nanite` + **3~4 级显式非零屏占比 LOD**、无物理碰撞（`NoCollision`），严禁将高面数附属件（如侧弹匣/脚架/弹鼓）遗漏为 `1 LOD`。
  - 俄系/机枪/霰弹短轨武器使用紧凑无缩放变体（如 `HRX-8M-C` 紧凑前置正圆 QD），禁止非等比压扁破坏圆孔或手势握距；换模前以 `BVHTree` 或截面距离门禁确认无悬空铆钉、无悬空散件、无弹匣/护木穿插。
  - 全景红点等直视瞄具须同时校验镜片玻璃反光/透光、叠加红点中心发光可读性，以及 `SightRear` Socket 与真实弹着点的 0 偏移同轴度。

## 2. 机枪低饱和哑光写实标准与贴图重导铁律
- **去“水亮塑料感”材质基线**（PKM / M249 / QJB-201 统一标准）：
  - 钢件机匣与枪管采用低饱和冷灰/黑磷化哑光基底 + 适度粗糙度跨度（CNC 倒角露金属高光 + 大面微珠喷砂漫反射），压低鲜艳度与过强对比度，使三挺机枪在同套枪匠标准布光（`Key=6 / Fill=3 / Sky=1`）下观感一致（移除过时的暗灯特判如旧版 `bGraphite201`）。
  - 高密度防滑握把微菱格纹理使用 **Float16 `.npy` 4K 高度场 → DX 法线/ORM** 管线烘焙，避免 8-bit 量化台阶与马赛克伪影。
  - 机枪拆件与原厂机制同步：M249 原厂采用可拆式机械照门（`M249_Factory_RearIron`，装定制镜时切换至 `M249_OpticRiser`）、独立拆分的拉机柄绑定换弹联动骨 `PKM_Charge`，原厂默认无脚架（需在枪匠安装 `m249_bipod`）。
- **UE 5.8 贴图迭代重导铁律**：Python 导入脚本严禁写 `if EditorAssetLibrary.does_asset_exist(tex): continue`，否则 R2 贴图迭代会被旧 R1 `.uasset` 静默覆盖跳过；必须强制 `replace_existing=True` 重导并核验资产尺寸与修改时间。
- **母材质静态光照与 1P 渲染隔离**：
  - 新建配件母材质必须在导入脚本显式写入 `mat.set_editor_property("used_with_static_lighting", True)` 并重编译存盘，防止打包构建回退默认材质。
  - 所有 1P `UStaticMeshComponent` 配件创建路径（枪口、瞄具/增高桥/倍率环、前握把、后握把、后托）统一关闭：`SetVisibleInRayTracing(false)`、`SetAffectDistanceFieldLighting(false)`、`SetAffectDynamicIndirectLighting(false)`、`bReceivesDecals=false`。

## 3. 通用改造件权威机制、腰射散布与专服 3P 契约
- **击杀触发型武器实例组件（以 `UVexHeavySuppressorComponent` 为范式）**：
  - 权威充能入口 `ArmOnKillAuthority` 必须 fail-closed（`if (!Model || !Gunsmith) return;`），绝不在档案或枪匠子系统为空时放行充能。
  - `NotifyKillAuthority` 必须先 `if (Model->ActiveProductionTool()) return;` 拦截手持工具时的间接击杀误充能，并在主手空置时回退读取 `Model->Equipped(Model->ActiveOffhandSlot())` 覆盖单持副手手枪。
  - 四条发射通道（`FPSGAMECharacterFiring`、`ColdSteelGenericLaunch`、`ColdSteelM24Launch`、`ColdSteelPlayerHitValidation` / `PistolDualWieldCombat`）与 `ColdSteelPlayerHitSettlement` 同步消费并校验 `bVexHeavyEmpowered`；组件采用 `COND_OwnerOnly` 复制 + 本地 `PredictConsumeLocal` 零延迟刷新 HUD。
- **腰射散布与冲刺衔接**：
  - `gunsmith.json` `hip_spread_mult` 经 `UGunsmithSystem::Calculate` 写入 `HipSpreadMultiplier`，统一驱动 `GetHipSpread()` 与准星半宽投影（普通红激光 `0.72` / `-28%`，赐福激光 `0.35` / `-65%`）。
- **专服 `-NullRHI` 3P 枪声与隐藏槽双闭环**：
  - 凡通过 `LongGunAudio::Resolve` 绑定枪声的新枪/翻新枪（如 `M249`、`PKM`、`LMG201`），必须同步登记于 `FPSPlayerBodyGunEffects.cpp` 的 `FittedGunReports::Find()`，否则专用服下 `C->FireSound`/`SuppressedFireSound` 为空导致远端 3P 枪声静默。
  - 专用服无渲染数据（`GetResourceForRendering() == nullptr`），`ShowMaterialSection` 不会执行且 `IsMaterialSectionShown` 恒返回 `true`；`FPSPlayerBodyEquipment::CaptureWeapon` 必须结合逻辑态（`bDSPrimary` + `HasSkeletonStock()` / `RearGripAttachment` / `MuzzleAttachment` / `HasHolographicOptic()` / 弹匣形态）向 `Result.HiddenMaterials` 写入应隐藏的原厂槽，彻底杜绝专服远端 3P 双枪口/双后托/双握把/旧瞄具重影。
