# M24 先进枪机 `ESR-24M` × AKM 魔晶盾护 R7 `AEGIS-74MC` × RSh-12 握把切枪 R2 × HUD 进度条等宽对齐 × 全 11 平台 UGR-2/V6.3 通用后握把标准化收尾发布记录（2026-12-26）

本批为 2026-12-24 至 2026-12-26 **5 项枪械外观/动作/UI 专项交付、全对话收尾 10 项 P0 联机/专服/渲染/预载/雨湿/LOD/Cook 加固、双盘可逆归档至 `trash/` 与 SKILL 知识沉淀** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 基于 `origin/main`（`11e072f8e`）使用独立隔离临时工作区精确发布，不夹带并行会话未提交内容，不提交任何 UE `.uasset`、Blender/FBX 模型、贴图或审片媒体。

## 1. 本批核心交付

1. **M24（`ue_m24`）先进枪机系统 `ESR-24M` 写实军工 4K PBR 重塑**：
   - 双 4K 20-Map Embree 4 烘焙（`Receiver` UV `79.33%` / `Forend` `72.24%`，世界空间直写 4K 激光铭文零贴花片）与原生 `WeaponWetness` SM6 材质包 `/Game/Weapons/M24/AdvancedAction20261224/`（已登记 `Config/DefaultGame.ini` 与 `WeaponSurfaceStandard.h`）；
   - 原位升级 4 套 Non-Nanite 4-LOD 零碰撞静态网格（`SM_M24_m24_advanced_action` `32,910 → 1,976` tris 较旧降面 `-54.9%`，`SM_M24_AdvancedFront_ForIndependentGrip` `33,996 → 1,700` tris，`SM_M24_{ReceiverStock,CarbonSpine}_Advanced` 齐平裁切零重叠，严格保 `SK_M24_MotionV9` 字节级零改动）；同步更新 `gunsmith.json` 外观说明（0 数值变动）与铆钉金属图标。
2. **AKM（`ue_akm`）魔晶盾护系统 R7 `AEGIS-74MC` 重构与红晶联机修复**：
   - 100% 保留弧形前半段与 4 轨基准，按 ESR-24M 军工 CNC 标准重构后机匣、闭合防尘盖鼻端、护弓/拨片/四面 22° 扩口弹匣井，双 4K 20-Map PBR 与原生 `WeaponWetness` 材质包 `/Game/Weapons/AKMBlackFalcon/R7/`，`SM_AKM_BlackFalcon_Exterior` 4-LOD 降面 `-64.2%`（`41,526 → 2,723` tris）；
   - 修复 `AKMGunShieldComponent.cpp` `AKM.BlackFalcon` 标签失配，并在 3P 世界武器装配（`FPSPlayerBodyEquipment.cpp` / 本机拆分 `FPSPlayerBodyWeaponAssembly.cpp`）补齐 `AKM.BlackFalcon` 标签与路径双重匹配，打通 1P / F6 3P / 远端队友全枪 38 晶块蓝↔绯红实时同步。
3. **RSh-12（`ue_rsh12`）前握把装备动作 R2（倒放收枪 + 首帧防瞬移）**：
   - 基于 MW19 Basilisk `holster.npz` 去首段死尾倒放重制 `A_RSH12_foregrip_draw`（`180 Hz · 0.500 s`，覆盖首次装备与常规切枪），以未蒙皮 `ik_hand_l` 坐标无关相对轨迹（`RevolverBasiliskFit.h`）消除全 5 款前握把拧腕，同步更新 `RSH12WeaponAssets.h` / `WeaponActionCameraComponent.cpp`；
   - 在 `FPSGAMECharacter.{h,cpp}`（本机拆分 `FPSGAMECharacter{WeaponState,ActionPose,Initialization}.cpp`）、`M4HandstopVisual.cpp` 与 `PistolDualWieldComponent.cpp` 补齐切枪首帧 `DeltaSeconds` 卡顿守卫（Swap-Frame Hitch Guard）及 `GripProfile` 预绑，根治切枪瞬间弹出，并新增 `WeaponEquipCameraAuditCommandlet` `-RSH12EquipAudit` 回归入口。
4. **底栏 HUD 指示条与体力条等宽对齐修复**：
   - 在 `Source/FPSGAME/UI/ColdSteelStaminaHUD.cpp` 为坐骑体力、玩家体力与枪盾条统一包装列 2 数值 `USizeBox` 并按 `FSlateFontMeasure` 动态同步 `MinDesiredWidth`，保证不同数值长度下进度条像素等长。
5. **全 11 平台长枪 UGR-2 / V6.3 零转接件后握把与护圈/月牙扳机标准化（退役 SRGI-1）**：
   - 新增 `RearGripStandardSRGI1.{h,cpp}` 与 `M24ModStockRightHandNode.h`，联动升级 `PhantomRearGripVisual.cpp` / `SniperSkeletonStock.h` / `M4EnergyAccelerator.cpp` / `AKMBodyExterior.h` / `FPSGunplayAnimInstance.{h,cpp}` / `ColdSteelIconResources.cpp` / `ColdSteelWeaponIcons.cpp` / `Super90RearGripAssets.{h,cpp}` / `ShotgunAttachmentAuditCommandlet.cpp` 及 `gunsmith.json`（M4 Super90 与 M870 统一方案 B 回归原厂一体握把并退役独立 `reargrip` 槽）；
   - 全 11 平台 22 份骨骼枪身（含 3 份 AKM 由 `1 → 4 LOD` 升级，全部 22/22 均为 `4 LOD`）+ 2 份烈火外壳 + 4 份 M24 先进枪机独立底盘原位统一 V6.3 长方形倒角包边护圈与经典月牙扳机；6 件 4-LOD Non-Nanite 通用握把 `SM_UGR2_*`（含纯 CAD 精雕 `SM_UGR2_PhantomSL` V3.1）直插零转接件；M24 独立托启用 1P 2-Bone IK 零拉伸右手修模；`M_UGR2_Guard_Master` 补齐原生 `WeaponWetness`，零引用 AlwaysCook 预览网 2 件已先 SHA-256 备份至 Y 盘后移除。
6. **收尾 10 项 P0 联机/专服/渲染/预载/雨湿/LOD 加固**：
   - 详见 [Docs/Production/README.md](../../Production/README.md) 对应条目与 [Integration/order.json](Integration/order.json)（含 3P AEGIS 标签、非专服 3P 原厂握把隐槽捕获、复用组件渲染旗标幂等重锁、ESR-24M/AEGIS R7/UGR-2 雨湿注册、AKM 3 骨骼体 4-LOD 补齐、全 11 平台 UGR-2/M24 预载与图标路由防抢占）。

## 2. 验证状态

- **文案门禁**：`python Tools/UI/validate_modification_copy_standard.py` 实测 `933 options + 18 scrolls` **`violations=0`**。
- **UE 5.8 `-NullRHI` 全量资产与冷启回读**：14 件静态网格（全部 F 类 `Nanite=False`、`4 LOD`、`0` 碰撞、`0` 空材）、22 件升级骨骼枪身（`22/22 4 LOD`、Morphs/臂槽完整）、8 套母材（全含 `WeaponWetness` + `used_with_static_lighting=True`）、100 张贴图（`NeverStream=False`）与 RSh-12 动画/音效独立冷启验证 **`COLD_VERIFY_ALL_PASS`**。
- **C++ 编链状态**：本批收尾加固的 7 份 C++ 改动源码在本机全部单文件编译产出最新 `.obj`（`OUR_OBJ_FRESH=6/6`，0 错）；最终 DLL 链接暂被并行会话无关文件 `Dungeons/AuthoredDungeonGenerator.cpp(1124)`（`C4458`）阻断（未越界修改）。
- **未验证范围**：**`runtime_tested=false`**（未启动交互式 UE Editor、PIE、真实多人联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [全 11 平台 UGR-2/V6.3 零转接件后握把、写实 CNC 枪身（ESR-24M / AEGIS-74MC）与 RSh-12 前握把切枪工程契约](../../../skills/ue5-weapon-workflow/references/ugr2-reargrip-esr24m-aegis-and-rsh12-contracts.md)（替代已退役的 `reargrip-srgi1-standard-architecture.md`）
- 更新 [skills/ue5-weapon-workflow/SKILL.md](../../../skills/ue5-weapon-workflow/SKILL.md)
- 更新 [skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)

## 4. 双盘可逆清退归档（`M24AegisUGR2Closeout_20261226`）

- 仅保留最终认可版生产母本（F 盘 `Model_R1/`、`R2/`、`Textures_V63/`、`Textures_PhantomV3_CAD/`）、改前不可变 SHA-256 回滚备份（`Backup_BeforeUpgrade/`、`Backup_R1/`、`Backup_Rifles_20261225/`、`Backup_Phase2_20261225/`、`Retired_SRGI1_Content_20261225/`）、`Work/` 下 V6.3 终版重导 FBX/网格输入与精简后的 44 份最终生产脚本。
- 其余 **1,136 份** 历史阶段制品（Concept R1..R4、SRGI-1/SRGI-2/Plan1/Pilot/CleanV3/CleanV4 废案、旧阶段贴图与试点备份）、一次性诊断/QA 脚本、日志、`__pycache__` 及全部审片截图与 GIF 已逐文件验证移动前后 SHA-256 一致后同盘移入 `trash/`（**同盘归档不计释放磁盘空间，`space_released_bytes=0`**，`skipped_count=0`；另前置收尾已真实删除废弃试制缓冲及 2 件零引用 AlwaysCook 预览网释放 `1,296.23 MiB`，2 预览网备份于 `Y:/备份/FPSGAME_AssetClean_20261226/RearGripUGR2_Preview/`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/M24AegisUGR2Closeout_20261226/`：`414` 文件（`84.41 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/M24AegisUGR2Closeout_20261226/`：`722` 文件（`1,353.37 MiB`）
  - 仓库摘要：[retired-summary.json](retired-summary.json)；逐文件 SHA-256 恢复清单（`trash/` 外）：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RearGripUnifiedStandard_20261225/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式 `.uasset` 资产（`/Game/Weapons/M24/AdvancedAction20261224/`、`/Game/Weapons/AKMBlackFalcon/R7/`、`/Game/Weapons/RearGripUGR2/`、原位升级的 14 件静态网格与 22 件骨骼枪身、`A_RSH12_foregrip_draw` 及铆钉金属图标）与 F 盘可编辑 `.blend` / FBX / 4K-2K 贴图及回滚备份均留存本机 D/F 盘（NAS 待备份），不提交公开 Git 仓库。
- 本机宿主尚未推送至 `origin/main` 的拆分文件（`WeaponOwnershipPreloadSubsystem.cpp`、`ArtisanRefitAnchors.cpp`、`FPSPlayerBodyWeaponAssembly.cpp`、`FPSGAMECharacter{ActionPose,Initialization,WeaponState}.cpp`）边界与对等合入映射完整登记于 [Integration/order.json](Integration/order.json)。
