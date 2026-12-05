# 传说枪身导轨门控、贴轨握把拆分与非破坏整臂适配

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，脚本从工程根或已配置的制作源根解析相对路径。

适用于为既有枪族新增传说/战术枪身（如 AKM「现代战术枪身」`black_falcon_chassis`），在**不改动已认可原厂网格、原厂握持动画与旧 `DA_*` 配置**的前提下，完成导轨战术槽前置门控、前握把贴轨、左手整臂适配、高模 4 级 LOD 与联机/3P 同步闭环。

## 1. 枪身前置解锁双战术槽（对齐 M24 先进枪机）
- **四点闭环缺一不可**：
  1. `UGunsmithSystem::Normalize()`：未安装前置枪身时自动剥离 `tactical` / `tactical_secondary`，让旧存档、服务端权威结算（`Installed()`）与改造台预览遵守同一规则。
  2. `UGunsmithSystem::OptionLockReason()`：未安装前置枪身时返回统一锁定文案（UI 按钮禁用与红字提示自动复用）。
  3. `UGunsmithSystem::Select()`：换下前置枪身时自动卸下两战术槽并输出提示；预览态同步走 `Normalize()`。
  4. `AFPSGAMECharacter::SetGunsmithTactical()`：`MountReady` 同步校验前置枪身安装态（如 `AKMBlackFalcon::InstalledOn(AKMViewmodel)`），防止非规范化调用绕过门禁。
- **跨家族平导轨夹座与图标预加载**：原木护木倾斜夹座不适配平直皮卡汀尼导轨时，可复用平面内侧夹座家族（如 M4 `DualFit20261008` `SM_{laser|flashlight|blessed_laser}_{1|2}`），在 `TacticalDeviceComponent` 按挂点位姿旋转（保持 `bUseAuthoredEmitterAxis = false` 沿瞄具轴归零）。[ColdSteelIconResources.cpp](../../../Source/FPSGAME/UI/ColdSteelIconResources.cpp) 的 `SupportsSecondary` 分支必须同时预加载目标家族的网格与覆写材质（`M_<Family>_laser_Body_OpticalV2`、`M_<Family>_flashlight_Body_MetalTail`），避免图标/首装同步加载材质。

## 2. 木护木转接座精准剥离与平顶握把贴轨
- **不要直接按 `bbox_max.z` 下移带木护木转接座的原厂握把**：工厂 AKM `vertical / tactical_vertical / canted / prism` 顶部内置 `3×108 = 324` 三角形的木护木转接导轨与双卡耳（`z 1.86–3.00/3.60 cm`），直接下移会在新下导轨下方悬空露出第二段导轨。
- **量化顶点坐标连通分量剥离**：用 UE `GeometryScript` 读源 `DynamicMesh`，以量化 3D 坐标（`round(coord, 3)`）建立跨 UV 裂边的三角形连通分量，精确删除顶部 3 个 `108`-tri 转接座分量并整体下移至目标导轨齿面（`LowerRailFaceZ = 0.76 cm`），保留其余全部 UV/法线/材质，另存独立包（`/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_*`），同步设 3 级 LOD（`1.0 / 0.5 / 0.25`）并调用 `ASH12AttachmentAssetTools::DisableRuntimeFastBuild`。
- **无转接座平顶握把直接偏移**：如 `angled`（`SM_ResonanceGrip`）顶面本就平齐，复用原网格并在 `AKMRedRidge::FitForegrip` 仅对非 `SM_AKM_BF_*` 网格执行 `LowerRailFaceZ` 贴齐，零改动原厂网格。

## 3. 零改动原动画的左手整臂适配与按需懒加载
- **绝不覆盖已认可原厂动作与 `DA_*`**：新建专属 120 Hz `UWeaponGripProfile`（如 `/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_{vertical,canted,prism,angled}`），经 `WeaponGripProfileFor` 按枪身安装态路由（自动覆盖 1P、冲刺、快速近战与 3P/专用服复制）。
- **整臂求解与距离淡出窗**：基于校准整臂铰链求解器 `ArmHinge55`（`GripLayer56` `layer_arm`）刚性携带 `hand_l` 与整条左臂链（肩位移 `0`、骨长误差 `0`、指骨误差 `0`），并设距离淡出窗 `0.5–8.0 cm`——持握期权重 `1.0`，四类换弹弹匣/弹鼓/枪机段（距离 `>8 cm`）权重精确 `0.0`，`sprint_loop` 100% 原样保留。若拇指贴近皮卡汀尼齿面，沿握柄轴追加适度下滑分量以清零导轨框穿模顶点。
- **按需懒加载（零连累原厂与图标宿主）**：不要在 `InitializeWeaponVisuals` 对所有 AKM 无条件同步预载全部专属 `DA_BF_*`（2.66 MB）；改为在 `SetGunsmithHandstop` 仅当 `AKMBlackFalcon::InstalledOn(AKMViewmodel) && !WeaponGripProfiles.IsEmpty()` 时按当前握把懒加载 1 份，使原厂/其他枪身与 `bPresentationOnly` 图标/掉落物宿主零额外开销。
- **UE 5.8 无头 D3D12 离屏蒙皮验收要点**：通过 `AnimSequenceFactory` + `WeaponAnimationAuthoring.finalize_authored_animation` 烘焙单帧测试序列验证 `DA_BF_*` 叠加结果，每个用例重新生成独立 `SkeletalMeshActor`（避免跨用例复用单节点缓存导致旧姿态残留）。

## 4. 高面数枪身 4 级距离 LOD 隔离发布
- 超过 `50k`–`100k` 面的非 Nanite 模块化枪身（如 R5 现代战术枪身 `109,647` 面）必须在隔离 Host 导入脚本（[ue_stage.py](../../../SourceAssets/AKM/BlackFalconR5/UEImport/ue_stage.py)）中同步调用 `StaticMeshEditorSubsystem.set_lods` 生成 4 级 LOD（`1.0 / 0.45 / 0.18 / 0.08`，`ScreenSize 1.0 / 0.35 / 0.14 / 0.05`），并在 `set_lods` 之后重新锁定 LOD0 的 `use_full_precision_u_vs = True`、`use_high_precision_tangent_basis = True`、`recompute_normals = False`、`recompute_tangents = False`，在 `read` 阶段硬断言 4 级三角数严格递减（`109,647 → 49,342 → 19,737 → 8,771`），做到 1P 零画质损失而 3P/掉落物远景减面 `55%–92%`。

## 5. 关联联机与性能硬约束
- 联机激光 `MotionSchema` 稳定排序与全槽位卸载清 `StaticMesh(nullptr)` 见 [ue5-multiplayer-netcode](../../ue5-multiplayer-netcode/SKILL.md) 第 27 条。
- 3P `WorldSubAttachment` 帧 0 剔除 RT/Lumen/DF 与远端 3P 手电免动态 VSM 阴影见 [性能开发约束](../../ue5-performance-packaging/references/fpsgame-performance-development.md) 第 14 条。
