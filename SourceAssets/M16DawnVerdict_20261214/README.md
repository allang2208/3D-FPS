# M16A2 传说枪身改造 ·「晨曦裁决 · 圣契枪身系统」（`M16DawnVerdict_20261214`）

当前状态：**全链路交付完成**（V2 概念定稿 + Blender 5.1 Pass-5 高精 CAD 建模 + 4K PBR + 4 级 Non-Nanite LOD + Live `BareSkinV9` 换臂 + 三套图标 + 被动数值 + 服务器权威联机「圣律共鸣」机制 + 散热孔耀眼金光/冷却暗淡状态 + AAA 7 层 3.5 m「圣辉净化波」3D 特效与 48kHz/24-bit 音频）。

## 1. 被动数值与「圣律共鸣」实装规格

- **被动数值（`gunsmith.json`）**：有效射程 `+25%`（`120→150 m`，`range_mult: 1.25`）、后坐力 `-20%`（`recoil_mult: 0.80`）、稳定性 `+20%`（`stability_mult: 1.20`）、物理伤害 `+15%`（`physical_damage_mult: 1.15`）；**支持长按鼠标左键持续全自动三连发**；完整保留 M16A2 全部 **8 槽配件兼容**（含单下方导轨战术位，移除副战术位与全部护木环绕圆圈衔接件）。
- **「圣律共鸣」叠层与单层滚动衰减（`UM16DawnVerdictComponent`）**：
  - 完整三连发命中（同组 3 发 `FireSequence` 去重全部命中敌方或训练靶）叠 `+1` 层「圣律」（上限 `5` 层）。
  - 每层独立持续 `5.0 s`，到期**仅扣减 1 层**并立即重新开启下一层 `5.0 s` 倒计时（刷新叠层重置当前 5s 计时）。
  - 每层增益：暴击伤害 `+5%`（满层 `+25%`，接入 `CriticalStrikeEffect` 与角色面板明细）、三连发射击组间间隔 `-10%`（满层 `-50%`，`0.18s → 0.09s`）。
- **3.5 m 「圣辉净化波」引爆（零耗蓝、`10.0 s` 内置冷却）**：
  - 满 `5` 层且非冷却时，下一轮完整三连发命中在目标处引爆 `3.5 m`（`350 cm`）圣辉净化波。
  - **魔法伤害**：智力为主（`×3.2`）、精神为辅（`×1.6`）+ 魔攻（`×0.9`）+ 基础 `55`，经 `UHolyLightDamage` + `CombatFormulaRuntime::ActiveMagicHit` 结算暴击/魔伤/穿透（覆盖全体敌方怪物、训练靶与可碎玻璃）。
  - **友方治疗**：以净化波伤害值的 **`25%`** 治疗 `3.5 m` 范围内全部存活友方单位（含在范围内的射手本人、联机队友与友方随从）。
  - **散热孔状态反馈**：满 5 层且可触发时护木圣窗与弹匣井三鳃散发耀眼金光（`M_M16Dawn_Emissive` / `M_M16Dawn_Crystal` + 曲面贴合体积光晕 `SM_M16Dawn_VentRadiance` + 就绪清铃），进入 `10s` 冷却后立即暗淡为休眠古铜并隐藏光晕；1P ADS 自动压暗保护机瞄视野。

- **2026-12-14 实机体验五项精修**：
  1. **提把漏空根治**：`step1_author_m16_dawn_blender.py` 禁用分壳 `recalc_face_normals` 并引入原厂 `SK_M16_Manny` `BVHTree` 法线强锁校验（`5,635/5,635` 机匣面 0 翻转，修复 1P 提把内拱与前柱背面剔除），全量 4K 重烘并重导 `SK_M16_DawnVerdict_Manny`。
  2. **M16 单下方导轨战术位 & 去环**：`gunsmith.json` 与 `TacticalDeviceVariants.h` 移除 M16A2 `tactical_secondary`（保留单 `tactical` 槽，旧存档经 `GunsmithSystem::Normalize()` 无损迁移）；`TacticalDeviceComponent.cpp` 新增 `M16BottomRailMount` 改挂无环 `M4` 平面皮轨战术件至下导轨 `Y=44.5 cm`（全前握把零干涉、光束轴 `dot=1.000000`）；`step10/10b` 剥离全 5 款 `SM_M16_{vertical,tactical_vertical,canted,prism,angled}` 护木环绕圆圈（保留底部皮轨座 `maxZ ≤ 6.11 cm`），原厂/圣契通用零环贴合。
  3. **圣辉净化波平面悬浮（对齐共生心脏）**：`SM_M16Dawn_WaveSigil` 改为纯平面 `Z=0`，`SampleGroundPoint` 升级为 `ECC_WorldStatic` 仅采可行走地面（`ImpactNormal.Z ≥ 0.45`，兜底目标脚底）；全特效严格水平（`FRotator::ZeroRotator`，`Pitch=0, Roll=0`）悬浮于 `FloorZ + 14.0 cm`（冲击环 `+16.0 cm`，`SortPriority 2/3`）。
  4. **圣契长按全自动三连发**：`FPSGAMECharacter{Input,Firing}.cpp` 接入长按左键自动衔接三连发（含冲刺/换弹后防单帧连喷保护，松手打完当前三连发后停火，原厂 M16A2 保持点按三连发）。

## 2. D / F 双盘存储索引（遵循 `WORKFLOW.md §4.1`）

| 类别 | 实际位置 | 说明 |
| --- | --- | --- |
| D 盘制作脚本 | `D:/FPS3D/FPSGAME/Tools/M16DawnVerdict_20261214/` | `step0*`~`step7`（模型/贴图/图标）、`step8a/8b/9`（7 层 VFX + 音频 + D3D12 验收）、`step10_strip_m16_foregrip_rings.py` + `step10b_import_m16_noring_foregrips_ue.py`（5 款 M16 前握把去环重导）、`step11_qa_m16_fixes_d3d12.py`（5 项精修 D3D12 实拍验收） |
| D 盘 C++ 代码 | `D:/FPS3D/FPSGAME/Source/FPSGAME/` | `Weapons/M16DawnVerdict.{h,cpp}`、`Weapons/M16DawnVerdictComponent.{h,cpp}`、`Weapons/TacticalDeviceVariants.h`、`Weapons/TacticalDeviceComponent.cpp`、`Weapons/GunsmithSystem.cpp`、`UI/ColdSteelIconResources.cpp`；接入 `FPSGAMECharacter.{cpp,Input.cpp,Firing.cpp,Profile.cpp}`、`Characters/FPSPlayerBody{Equipment,GunEffects}.cpp`、`Monsters/FPSCombatHealthComponent.cpp`、`Skills/ColdSteelSkill{Types.h,Combat.cpp,Model.cpp}`、`Multiplayer/ColdSteelPlayerHitSettlement.cpp`、`UI/{StatusEffectsComponent,StatusEffectIconPainter,ColdSteelStatusTooltipData}.cpp`、`Weapons/WeaponOwnershipPreloadSubsystem.cpp` |
| D 盘配置与图标 | `D:/FPS3D/FPSGAME/` | `Content/ColdSteelData/{gunsmith.json,items.json,status_effects.json,modular_outfits.json}`、`Config/DefaultGame.ini`；三套武器与改造件图标 |
| 正式 UE 5.8 包（F 盘 `Content`） | `/Game/Weapons/M16A2/DawnVerdict_20261214/` · `/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/` | `SK_M16_DawnVerdict_Manny`、`DA_M16_DawnVerdict_LODSettings`、`Materials/*`（5 套）、`Textures/*`（9 张）、`VFX/{Meshes/*(7),Textures/*(2),Materials/*(7)}`、`Audio/*`（5 条 WAV + `ATT_M16Dawn_Wave_3D`）；5 款去环 `SM_M16_{vertical,tactical_vertical,canted,prism,angled}` |
| F 盘源件与回执 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16DawnVerdict_20261214/` · `F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/` | V2 概念图、`VFX/{Meshes,Textures}`、`Audio/Masters/*.wav`、`Source/*.blend`、`Exports/M16NoRingForegrips/*`、`m16_fixes_qa_receipt.json`、`wave_vfx_import_receipt.json`、`wave_qa_d3d12_receipt.json` |
| F 盘审片对比板与动态 GIF | `F:/FPSGAMEData/ArtReviews/M16DawnVerdict_20261214/` | `Sheet6/7`（枪身实拍）、`Sheet8_PurificationWave_AAA_D3D12_QA.png`、`M16Dawn_PurificationWave_D3D12_Preview.gif`、`Sheet9_WeaponVentStates_D3D12_QA.png`、`Sheet10_M16Fixes_CarryHandle_BottomRail_PlanarWave_D3D12_QA.png`（提把 1P/下导轨/去环前握把/平面悬浮净化波验收） |

## 3. 联机、性能与构建核验

- **联机与专用服安全**：全部状态（`Stacks`、`DecayEndServerTime`、`WaveCooldownEndServerTime`）由权威服务器维护并 `DOREPLIFETIME` 复制；远端长按全自动三连发与点按同样经 `ServerNotifyBurstStart` + `ColdSteelPlayerHitSettlement` 透传 `FireSequence` 去重；M16 下方战术位网格/变换通过既有 `FPSPlayerBodyEquipment` 同步 3P；净化波平面坐标由权威 `SampleGroundPoint` 探测并经 `NetMulticast` 广播；专用服 0 Tick、0 材质 MID、0 VFX、0 音频加载。
- **渲染与性能门禁**：7 件 VFX 网格与 5 款去环前握把全部 Non-Nanite、`NoCollision`、`CastShadows=False`；闪光点光无阴影（`k=6.8`、`Unitless`、`InverseExposureBlend=0.72`）；全部贴图 `NeverStream=False`；同一组件上限 3 个并发波实例并在结束与 `EndPlay` 确定性销毁；全链路资产纳入 `WeaponOwnershipPreloadSubsystem` 零首帧卡顿。
- **2026-12-15 收尾联机/性能/资产加固与 1P 镜头入镜修复**：
  1. **1P 待机五指拉爆入镜根治**：修复 `SK_M16_DawnVerdict_Manny` 58 根臂/指骨骼 A-Pose `RefSkeleton` 错位（偏差 `17–91 cm`），改为复制活体 `SK_M16_Manny` 保留位一致 `RefSkeleton`（冷启回读 `bone_diffs=0/108`、4 LODs），留存不可变备份 `Before_RefPoseFix/` 并生成 D3D12 对比板 `Sheet12`，同步固化至 `step5_import_m16_dawn_ue.py`。
  2. **5 款去环前握把 3 级 Non-Nanite LOD**：为 `SM_M16_{angled,tactical_vertical,vertical,canted,prism}` 生成 3 级安全 LOD（`100%/48%/20%`，显式 `ScreenSize=[1.0, 0.28, 0.10]`），同步固化至 `step10b_import_m16_noring_foregrips_ue.py`。
  3. **联机与性能加固**：接入 `ReduceAllAbilityCooldowns`、修复 `IsEquipped()` 切枪窗口、`OnRep_State()` 晚进防幽灵音效、`UpdateVentRadiance()` 标量脏缓存与本机 3P 可见性镜像、消除每秒组件树扫描并接入稳态降频、补齐 `WeaponTransientFX` 标签。
- **构建与实测状态**：`FPSGAMEEditor Win64 Development` 编链通过（`BUILD_EXIT=0`，`DLL_TIME=2026-12-15 10:43:50`，`OUR_STALE_COUNT=0`）；UE 5.8 D3D12 实拍 `Sheet8`–`Sheet12` 全部逐图目检通过；`runtime_tested=false`（未启动交互式 UE/PIE）。
