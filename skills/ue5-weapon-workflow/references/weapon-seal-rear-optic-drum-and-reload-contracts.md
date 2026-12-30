# 武器实心封补、沙鹰后置瞄具、G18 磷化精钢弹鼓、M4 零扭曲换弹与专服 3P 契约（2026-12-30）

> 沉淀自 2026-12-29/30 六项连续实战（后握把下机匣 25 资产封底 + AKM 侧壁修补、四店通用特殊改造图与五栏卡片、M4 枪族站立右甩与 126 条零扭曲换弹、沙漠之鹰三构型方案 A 后置瞄具、HK416 全 6 份弹匣封补、G18 50 发大弹鼓方案 B V4 与收尾审计）。

---

## 1. 武器壳体/弹匣实心水密封补与 UE 5.8 左手绕序硬门禁

1. **严禁对开放武器壳体盲跑 `recalc_face_normals` 或单层薄片补洞**：
   - 开放机匣/侧壁（如 AKM 侧壁、HK416 弹匣供弹口）一旦全网格执行 `bmesh.ops.recalc_face_normals`，Blender 会将开放侧壁整片翻面，导入 UE5 单面剔除后直接出现整侧大面积镂空。
   - 正确做法：仅对**新构造的独立闭合封补体**保证正有向体积（`svol > 0`），通过 `BVHTree` 从原网格内壁向内微缩（防外穿），将 UV 复映至原贴图 `AO ≥ 180` 洁净金属区（`+0.0 MB` 显存、零新增材质槽）。
2. **UE 5.8 GeometryScript `.bin` 导入前置外向绕序门禁**：
   - 在 Blender → UE5 LH RenderData 直写管线中，导出与导入前均须断言所有有效三角面满足 `dot(cross(v1 - v0, v2 - v0), sn) < 0` 占比 `≥ 98.0%`；未过门禁直接中断导入，彻底杜绝内翻破洞。
3. **骨骼枪身重导守卫**：
   - 必须锁死原有根骨（`SK_M4_Infima` / `WPN_root` 等）、`bad001 == []`、原骨骼数与 MorphTarget 全保留、绑定真实 `DA_FactoryWeapon_LOD` 4 级 LOD，且对公共 `*_Skeleton.uasset` 做 SHA-256 零变动断言。

---

## 2. 手枪后置套筒瞄具与三构型专属 CNC 底座（沙漠之鹰方案 A）

1. **统一 `WPN_Slide` 基准与 `Seat_Optic` 形态键按需缩让**：
   - 将手枪 `RD-01` / `HX-10` 统一迁至 `WPN_Slide` 同一基准坐标，并在全部单/双持骨骼枪身（原厂 5 套 + 传说构型各 3 套）制作 `Seat_Optic` 形态键；仅装镜时权重 `1.0` 缩让后准星，卸镜归 `0.0` 完整恢复裸枪机瞄与陶瓷枪管外形。
2. **三构型专属 CNC 底座涂装全链路透传**：
   - 底座材质实例 `MI_DE50_RearSaddle_{Factory,Pyre,Ferro}` 继承自 `/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master`（原生 `used_with_static_lighting=True`、`WeaponWetness=True` 且已注册 `WeaponSurfaceStandard::SelfWetSource()`）。
   - `M1911AttachmentVisual::SetM1911Optic` 与 `M4GunsmithVisual` `ON_SCOPE_EXIT` 均在双端调用 `ApplyOpticSaddleFinish`，确保专用服通过 `EquippedMaterial` 同步正确底座涂装给远端 3P；`FFPSBodyWeapon::FerroSeats`（`uint8` 复制）同步 `Seat_Optic`；`PistolDualEquipment::CopyLeftAttachments` 拷贝完整材质槽覆盖并按手区分构型。
   - 预加载门禁：`WeaponOwnershipPreloadSubsystem` 仅在 `!Optic.IsEmpty() && Optic != "false" && Optic != "none"` 时预载对应底座实例。

---

## 3. 写实磷化精钢弹鼓建模与双形态改枪台图标闭环（G18 V4）

1. **中心机构零干涉与写实锰系磷化控色**：
   - 鼓体中心设沉孔螺栓轮毂环（如 `Ø58 mm` 6 螺栓 + 24 齿刻度），所有放射加强筋截停于轮毂外缘，消除上弦旋盘翼片穿插加强筋的视觉穿帮。
   - 避开偏蓝/高对比亮银假塑料感，采用哑光锰系磷化发黑钢（`Roughness 0.42–0.58 / Metallic 0.76`）+ 收敛暗枪灰五金，仅雕刻上方供弹口唯一裸露实弹，收敛为单不透明 4K PBR 槽（`M_G18_Drum50_PBR`，`ps=211`、`used_with_static_lighting=True`、`WeaponWetness=True` + 注册 `WeaponSurfaceStandard::SelfWetSource()`）与 4-LOD Non-Nanite（`0` 碰撞，由 `WeaponMagazineDrop` 独立 `UBoxComponent + CCD` 承接抛匣）。
2. **双形态改枪台图标同步**：
   - 翻新或新增枪械配件图标时，必须同步写入工匠台圆章版 `Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/<key>.{png,uasset}` 与独立调试改枪台无框版 `Content/ColdSteelData/AttachmentIcons20260913/<key>.png`（1024×1024 RGBA），并在合成脚本中固化双路输出。

---

## 4. M4 枪族换弹站立右甩物理隔离与零扭曲 GMod 原味贴合

1. **站立右甩防撞空气墙垂落**：
   - M4A1 / HK416 / M16A2 / QBZ-191 战术（`f32→f39`）与空仓（`f24→f31`）统一走 `RifleMagazineHandoff` 右甩交接，彻底消除旧 `UpdateUniversalMagazineDrop` 空仓回退覆写速度并卡 `85 cm` 警戒线的缺陷。
   - `WeaponMagazineDrop::SpawnPhysicalMagazine` 必须设置 `SetGenerateOverlapEvents(false)`、`SetCanEverAffectNavigation(false)`、`IgnoreActorWhenMoving(Owner, true)`、`bUseCCD = true` 与 `WakeRigidBody()`，防止站立不动时物理弹匣与角色自身胶囊产生首帧碰撞而垂直坠落。
2. **左手换弹零扭曲红线（`Δrx=Δry=Δrz=0.000°`）**：
   - 原始 GMod/MW19 换弹手势本身解剖正确、仅存在位置穿模或脱手时，**禁止重捏手势或扭转手腕**；必须锁定原始手腕旋转不变，仅在持匣窗按各弹匣几何做纯位移对齐与单指轻幅微调，并为 40 发扩容弹匣配备独立 `_ext` 换弹轨道（`M4A1MW19Assets::IsExtendedBoxMagazineId` + `SetGunsmithMagazineAttachment` 实时重绑），零修改 `WPN_root / hand_r / f0 / f_end / BoltSlap` 段。

---

## 5. 专用服 `-NullRHI` 3P 原厂弹匣防重影与复用配件渲染锁

1. **专服 3P 原厂弹匣隐槽双兜底**：
   - 专用服 `-NullRHI` 无 `GetResourceForRendering()`，`ShowMaterialSection` 静默跳过、`IsMaterialSectionShown()` 恒为 `true`。
   - `FPSPlayerBodyEquipment::CaptureWeapon` 对原厂 G18（单/双持 `SM_G18_Drum50` / `SM_G18_ext_mag`）及 HK416（三枪身 `SM_HK416_ext_mag` / `SM_HK416_large_drum`）必须同时检测可见子静态网（`bHasG18CustomMagChild` / `bHasHK416CustomMagChild`）与 `bDSPrimary` 逻辑态来隐藏 `M_G18_Magazine` / `M_HK416_Mag_Silencer_Magazine`，全 G18 恒隐 `M_G18_ReserveMagazine` 并过滤 `X13_MagazineB` / `X13Reserve`。
2. **配件组件复用幂等渲染锁**：
   - `HK416Attachments::Configure`、`M1911MagazineVisual::Configure` 等复用既有 `UStaticMeshComponent` 的入口，创建与复用分支均须幂等重锁 `NoCollision / CastShadow=false / bReceivesDecals=false / bVisibleInRayTracing=false / bAffectDistanceFieldLighting=false / bAffectDynamicIndirectLighting=false / CullDistance=4500 cm`。

---

## 6. 商店通用特殊改造设计图与分栏契约（`ColdSteelShopCatalog`）

- 凡跨 `≥ 2` 把武器可用（含通配 `*`）且为 `special` 档（不含传说级）的改造设计图，统一收口在 `ColdSteelShopCatalog.h/.cpp` 静态白名单（按铁匠/木匠/枪店/魔法店归类），`ColdSteelShopModel::ExecuteNetworkTrade` 与 `AVillageArtisanMerchant` 权威校验共享同一套 `FindOfferDefinition` / `IsArtisanSpecialModPlan` 契约，并强锁 `ModificationPlans::IsPlan` 单购；UI 顶部 5 栏标签（装备/设计图/制造材料/消耗品/其他）切换时自动重置页码、选中态与浮窗，空栏显示统一提示。
