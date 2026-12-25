# 原位枪械 4K PBR 精修：360° 一体化法线锁、共轴机瞄与 Manny V9 抓握/专服契约（SVD 实战沉淀）

> 适用范围：对已有正式枪械（共享 `SK_M4_HK416_Skeleton`、保留既有动作/配件/瞄具资产）执行全流程 Blender 5.1 CAD 重建 + 4K PBR 烘焙 + UE 5.8 原位替换升级时遵循；以 2026-12-25 SVD 德拉贡诺夫（`ue_svd`）V1→V4 升级为基准。

## 1. 开放管状无缝分件严禁 `recalc_face_normals()`

- 当一体化结构跨越两个 C++ 独立材质槽（例如固定保留段 `SVD_RetainedGrip_Body` 与可隐藏替换段 `SVD_FactoryStock` 围绕 360° 环面无缝拼接）时，切开的开放管段**严禁调用 `bmesh.ops.recalc_face_normals()`**：Blender 会把开放 C 形曲面绕序整体翻反（带符号体积 `svol < 0`），导入 UE 5.8 后触发单面背面剔除形成灰色破洞，同时抹掉跨接缝的共享自定义拆分法线。
- **硬门禁**：
  1. 导出前对所有封闭/实体部件逐件断言带符号体积 `svol > 0`；
  2. 通过 `me.calc_loop_triangles()` 与 `normals_split_custom_set()` 显式导出并保留逐环自定义法线（`keep_custom_normals=1`）；
  3. 对跨槽无缝接环硬断言顶点重合 `≤ 0.001 mm` 且两侧共享拆分法线夹角 `< 0.05°`（SVD 实测 `72/72` 顶 `0.000 mm / 0.0198°`）。

## 2. 1:1 比例锁、水平顶线齐平、共轴机瞄与 Legacy 抓握包络

- **先量实机再建 CAD**：升级既有枪械前，必须先从活体 `SK_*` 与 `idle` 动作读出各分区毫米包围盒并锁定 `≤ ±1.0 mm` 基准，防止更换外观后 6 款改装后托、20 项附件与 60 条动作错位。
- **顶部水平线与共轴机械瞄具**：
  - 导气箍、上下护木与防尘盖顶面需拉平至同一水平线（SVD：`65.4 / 65.4 / 65.2 mm`，同时保持对原厂 PSO-1 镜座正余量），杜绝前后护木落差阶梯；
  - 机械瞄具后缺口底/准星柱尖/准星护圈圆心必须锁定同一光学轴高度（SVD：`Z_sight = 75.80 mm`），并在 Blender/UE 中用真实 1P ADS 相机实拍三点一线验收。
- **Manny V9 1P 双手抓握包络（以 Legacy 几何而非主观手感为准）**：
  - 既有动作的指节与掌心姿态是按旧版握把与扳机烘焙的；翻新时须在活体 `A_*_idle` 姿态下于 UE 5.8 D3D12 实拍左右手微距，将握把主干半宽（SVD `hw ≤ 11.8 mm`，仅在虎口上方外扩衔接机匣）及扳机片轮廓（`Y = 10.5..18.2 mm / hw = 1.80 mm`）严控在 Legacy 净空包络内，防止掌根/食指穿模。

## 3. UE 5.8 无头 D3D12 实拍与重导五项铁律

1. **禁止在 D3D12 实拍脚本里冻结 Ref Pose**：对挂了 `A_*_idle` 实时动作的枪械，若误调 `set_animation_mode(ANIMATION_SINGLE_NODE)` + `refresh_bone_transforms()` 而不推进实际 `idle` 帧，会导致 `WPN_SOCKET_Magazine` 退回绑定偏移（表现为弹匣错位）；QA 脚本须硬断言弹匣骨实测坐实坐标。
2. **清理历史幽灵槽时保全共享骨架与预览引用**：若原子重导遗留旧版多余槽位，须先收集 `find_package_referencers_for_asset()` 中所有将旧 `SK_*` 设为 `preview_mesh` 的动画与共享骨架并临时解绑，再删除重导并写回预览引用；全程锁定 `update_skeleton_reference_pose=False`。
3. **官方骨骼武器 LOD 策略路径与 LOD0 精度**：
   - 真实策略资产路径为 **`/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD`**（切勿误写 `/Game/Weapons/DA_FactoryWeapon_LOD` 静默落空）；
   - 导入骨骼枪体必须显式配置 LOD0 `recompute_normals=False`、`recompute_tangents=True`、`use_mikk_t_space=True`、`use_high_precision_tangent_basis=True`、`use_full_precision_u_vs=True` 与 `nanite_settings.enabled=False`，并在独立冷启进程回读确认 `lod_settings` 与每级顶点数非零；
   - SM6 自湿材质（内置 `WeaponWetness` 标量）必须在 `-AllowCommandletRendering -d3d12` 下编译验证 `ps > 0`（`-NullRHI` 下恒报 `ps=0`）。
4. **同步刷新打包图标 `.uasset` 与冷启预热**：更新 `Content/ColdSteelData/Icons/<id>.png` 时，必须同步备份并重导同目录 `/Game/ColdSteelData/Icons/<id>`（`ue_svd.uasset`，`TC_EDITOR_ICON / TEXTUREGROUP_UI / sRGB=True / TMGS_NO_MIPMAPS / never_stream=True`）；冷启审计脚本须在 `finish_loading_before_screenshot()` **之前**加载并 `set_force_mip_levels_to_be_resident(True, True, 0)`，否则异步纹理编译会回读 `(32, 32)` 占位尺寸。
5. **落匣与扩匣共享材质 + 0 碰撞**：`SM_DropMag_*` 槽名须与主骨骼体原厂弹匣槽完全一致（使 `WeaponMagazineDrop::SpawnPhysicalMagazine` 的 `bCopyBySlotName` 实时继承雨湿/涂装且 `+0 MB` VRAM）；物理碰撞由 `WeaponMagazineDrop` 独立 `UBoxComponent + Chaos CCD` 承载，渲染网格维持 `0` 简单/`0` 凸包碰撞 + Non-Nanite 4-LOD（`[1.0, 0.30, 0.12, 0.04]`）。

## 4. 联机、专用服（`-NullRHI`）与性能闭环

- **专服 `-NullRHI` 原厂瞄具隐槽防双镜重影**：凡像 SVD 一样在装现代瞄具时通过 `FactorySections(..., "Scope", false)` 隐藏原厂一体镜的枪械，必须在 `FPSPlayerBodyEquipment::CaptureWeapon()` 同步补齐 `Slot.Contains("Scope") && (bDSCustomOptic || !IsMaterialSectionShown(I, 0))`，覆盖全部可替换原厂槽（枪口/后托/弹匣/瞄具），杜绝专服与 3P 首帧双镜穿模。
- **1P 辅件创建即关 RT/DF/GI**：`SVDAttachments::Configure` 与 `M4DrumVisual` 创建 1P `UStaticMeshComponent` 时须立即设置 `SetVisibleInRayTracing(false)`、`SetAffectDistanceFieldLighting(false)`、`SetAffectDynamicIndirectLighting(false)`，避免 `ApplyFirstPersonVisibility` 0.2 s 扫频前的首帧光追/距离场注册。
- **预载对称与专服短路**：`WeaponOwnershipPreloadSubsystem` 须为改装 SVD 预载已装 `optic_bridge` 与 `ext_mag`（消除首切同步加载 4K 材质卡顿）；同时对纯客户端物理落匣 `WeaponMagazineDrop::AppendPreloadPaths()` 守卫 `if (!IsRunningDedicatedServer())`；新建隔离材质目录同步登记 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook` 与 `WeaponSurfaceStandard::SelfWetSource()`。
