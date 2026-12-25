# 手枪专项修复 × 枪械改造调优 × 双持战术挂件修复 × 弹道短胶囊/硬表面火花 V15.6 × 水面子弹击水 V2 收尾发布记录（2026-12-25）

本批为 2026-12-25 **5 条枪械与流体/战斗 VFX 专项交付、收尾全景审计 5 项 P0 联机/专服/渲染/Cook 加固、同盘可逆归档与 SKILL 知识沉淀** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 基于 `origin/main`（`120bccef1`）使用独立隔离工作区精确发布，不夹带并行会话未提交内容，不提交任何 UE `.uasset`、Blender/FBX 模型、数值缓存 `.npz`、贴图或审片媒体。

## 1. 本批核心交付

1. **手枪三项专项修复（`PistolFixes_20261225`）**：
   - **G18 单/左握持贴手与待机呼吸同步**：基于真实 `G18_G18 × G18_V9` 三角面重解双手紧贴握姿（消除左手掌/拇指 `+1.04..+1.08 cm` 与右无名指/小指 `+0.70..+1.06 cm` 悬空与护弓穿出），全 182 条 1P/左手/双持动作同步呼吸频率与摆动；
   - **Pit Viper 2011 检视抛接实弹（参考 M1911）**：原位升级 `SK_PitViper2011_Manny`（4 LOD `82,511 → 12,811` tris，保留全部 51 MorphTarget 与 14 材质槽，补齐 `N9_DisplayRound` 实弹挂接与 `A_PitViper_inspect{,_empty}` 退弹抛接曲线）；
   - **全 6 枪双持快速近战 1:1 MW19 还原**：全 120 条双持快速近战动画重烘为 MW19 1:1 `79f @ 60Hz`（`1.300 s`，`f=16` 精准命中），同步更新上游 3 份 MW19 重定向脚本与 `DualPistolQuickCombatMotion.h`（含 40 帧 30Hz 原生 `tag_camera` 曲线与 `IdleHandoffFor()`）。
2. **枪械改造三项调整（`WeaponModAdjustments_20261225`）**：
   - **A762 紫水晶聚能卸枪清空（切枪保留）**：`A762AmethystComponent.{h,cpp}` 仅监听 `Place != 1`（离开装备槽）立即清空层数，切换手持武器不清空；同步更新 `gunsmith.json` / `status_effects.json`（过 `validate_modification_copy_standard.py` 0 违规门禁）；
   - **M870 装备图标散落 12G 弹壳排查与全 5 链路过滤**：确认底部异常物体为 `12gauge` 游离壳（非快速装填器），新增 `Super90WeaponAssets::IsLooseShellMaterial()` 统一过滤背包图标（`ColdSteelWeaponIcons.cpp`）、掉落物（`ColdSteelPickupWeapon.cpp`）、改枪台（`M4GunsmithPreview.cpp`）、3P 世界武器（`FPSPlayerBodyEquipment.cpp` / 本地拆分 `FPSPlayerBodyWeaponAssembly.cpp`）与 1P 装填器视觉（`Super90SpeedloaderVisual.cpp`）；
   - **M870 / Super90 快速装填器非线 $C^1$ 节奏调优**：零改动原 60Hz `.uasset`，通过 `Super90LoaderPushTiming.h` 共享非线时钟实现前半段对准弹仓慢稳（最低 `0.54×`）、后半段推弹爆发加速（均 `2.00×`、峰 `2.23×`）、`f≥66` 回归 `1.00×` 精准落管，1P/3P/音效/专服权威（`ColdSteelSuper90Authority.cpp`）全链路同频。
3. **双持左手手枪战术挂件方向错转/错位修复与 3P 同步（`DualLeftTacticalFix_20261225`）**：
   - `TacticalDeviceComponent.cpp` 新增 `DefinitionForTacticalFamily()`，根治左手双持/副手网格未命中 `RedLaserSeats` 时误回退主手武器定义导致的 `90°` 错转与 `12.4–15.3 cm` 脱轨（全 5 手枪 × 3 挂件 `15/15` 角度误差 `90.0° → 0.00°`、偏差 `≤0.01 cm`），同步修复手枪战术挂件背包图标并在 `PistolDualEquipment.cpp` 补齐 3P `RefreshEquipment()` 同步。
4. **弹道短胶囊 V15.6 + 硬表面 4 阶火花 & 5 层水体全链路隔离（`BallisticTracerCapsule_20261225`）**：
   - 新建 Non-Nanite `SM_BallisticTracerCapsule`（`1,176` tris，0 碰撞）、双层 WPO 穹顶保形材质 `M_BallisticTracerCapsuleV15` + 无边界加色辉光 `HaloV15`（步枪 `3.6:1` / 手枪 `3.0:1`，零轨迹线条，命中缩尾吸收，随弹点光锁在几何中心）；
   - 新建保色相 `M_ImpactSparkV2`（移除外鞘蓝通道衰减保护 A762 紫水晶/盾牌原色），升级 Metal 4 阶速度层次与 Stone 炽橙燧石火花（`MaxActiveParticles 384→480` 零改池偏移），`OnImpact` 覆盖 3P/智能炮台，`IsWaterImpact` + Hitscan `TryBulletCrossing` 实现 5 层水体严格 0 火花/0 干尘/0 弹孔。
5. **水面子弹击水特效升级（`WaterImpactV2`）**：
   - 升级 5 层 `NS_RiverBulletSplash`（`WaterGeyser` / `WaterCrown` / `WaterDrops` / `WaterSprayMist` / `WaterFoamRing`）与 4 套 `TLM_SURFACE` 材质（`1,154–1,274 PS`，较旧版降 `32%–38%`，`+0.0 MB` 新增显存，0 动态光/0 阴影/0 折射/0 流体解算）；
   - `User.Ballistic` 开关严格隔离脚步（枪击 `30` 精灵 vs 脚步 `11–12` 精灵，`NiagaraSimCache` 冷加载验证通过），16 槽轮转池 + `16 cm / 45 ms` 霰弹合并 + 4 声道空间击水音效池 + `EmitBulletSplashFallback` 全水体兜底 + `fps.Water.BulletSplash` CVar，并新增 `URainAssetEditor::EnsureCommandletFXSystem(UWorld*)` 支持无头 commandlet 实拍。
6. **收尾全景审计 5 项 P0 联机/专服/渲染/Cook 加固**：
   - `A762AmethystComponent.{h,cpp}`：客户端卸枪立即触发可靠 RPC `ServerClearStacksOnUnequip()` 关闭 2s 同步竞态；
   - `FPSWeaponTracers.cpp`：`PlayWorldTracer` 新增 `bReplayWaterChecked` 为客机复播/炮台弹道补齐水花穿越；
   - `FPSWeaponEmission.cpp` & `FPSImpactFXSubsystem.cpp`：所有 3P/炮台/无相机回退改遍历 `IsLocalController()`，禁止非本机联机视角误用；
   - `RiverPilotFXSubsystem.{h,cpp}`：全部入口与 `Initialize` 补齐 `IsRunningDedicatedServer()` 守卫；16 槽水花池与蒸汽池创建即关 `VisibleInRayTracing / AffectDistanceFieldLighting / AffectDynamicIndirectLighting / bReceivesDecals`；4 条击水音频改 CDO `TSoftObjectPtr<USoundBase> SplashSoundTemplates[4]` 保障打包 Cook。

## 2. 验证状态

- **资产与规则校验**：
  - `validate_modification_copy_standard.py`：`933` 改造项 + `18` 卷轴 **`violations=0`**；
  - UE 5.8 无头 D3D12 视觉实拍 + `NiagaraSimCache` 冷加载验证全 5 条链路通过（`WaterImpactV2` 枪击 `2+2+22+3+1=30` vs 脚步 `0+1+9..10+0+1=11..12`）。
- **C++ 编链状态**：
  - 5 条交付主体已完整编链通过（`build-20261225-150659.log` / `build-20261225-155258.log`，`BUILD_EXIT=0`）；
  - 收尾 5 项 P0 加固的全部 7 份改动 C++ 文件在 `Saved/BuildEditor/build-closeout-20261225-162629.log` 中单文件编译全部 **`0 error`**（该次最终 DLL 链接仅被其他并行会话未完工的 `UI/ColdSteelWorkbench*.cpp` 阻塞，本批未触碰并行文件）。
- **未验证范围**：`runtime_tested=false`（未启动交互式 UE Editor、PIE、真实多人联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [短胶囊弹道 V15.6 × 保色相 4 阶火花 × 手枪握持/检视/双持挂件工程契约](../../../skills/ue5-weapon-workflow/references/ballistic-capsule-sparks-and-pistol-fixes.md)
- 新增 [水面子弹击水 V2（WaterImpactV2）× 5 层水体隔离 × 无头 Niagara D3D12 验证规范](../../../skills/ue5-fluid-vfx-workflow/references/water-bullet-impact-v2-and-headless-niagara.md)
- 更新 `skills/ue5-weapon-workflow/SKILL.md`
- 更新 `skills/ue5-fluid-vfx-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`

## 4. 同盘可逆清退归档（`PistolBallisticsWaterCloseout_20261225`）

- 仅保留最终认可版生产母本、改前 SHA-256 回滚备份、导入回执（`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/{PistolFixes_20261225,BallisticTracerCapsule_20261225}/`）与生产重构脚本（`Tools/PistolFixes_20261225/`、`Tools/AssetPipeline/build_{tracer_capsule_v15_mesh,tracer_capsule_v15,impact_spark_v2}.py`、`Tools/Fluids/author_water_bullet_splash_v2.py`）。
- 其余 24 份一次性 QA 脚本、早期废案阶段 GIF（V15.0–V15.4）与已完成审片的检测截图/GIF 已逐文件校验移动前后 SHA-256 一致后同盘移入 `trash/`（**同盘移入不释放磁盘空间，`space_released_bytes=0`**，`skipped_count=0`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/PistolBallisticsWaterCloseout_20261225/`：`5` 文件（`0.04 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/PistolBallisticsWaterCloseout_20261225/`：`19` 文件（`149.74 MiB`）
  - 仓库摘要：[retired-summary.json](retired-summary.json)；全量 SHA-256 恢复清单（`trash/` 外）：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BallisticTracerCapsule_20261225/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式 `.uasset` 资产（G18 182 动画、Pit Viper 4-LOD 骨骼与 2 检视动画、120 条双持快速近战动画、`/Game/Weapons/GunplayFX/{SM_BallisticTracerCapsule,M_BallisticTracerCapsuleV15,M_BallisticTracerCapsuleHaloV15}`、`/Game/Weapons/GunplayFX/Impacts/M_ImpactSparkV2`、`/Game/Fluids/RiverPilot20260923/{M_RiverCrownV2,M_RiverDropV2,M_RiverSprayMistV2,M_RiverFoamRingV2,NS_RiverBulletSplash}`）、本地数值缓存 `Tools/PistolFixes_20261225/g18_grip_opt.npz`（`29 KB`）及 F 盘源工程母本/备份均留存本机 D/F 盘（NAS 待备份），不提交公开 Git 仓库。
- `Source/FPSGAME/Skills/QuickCombatPresentation.cpp` 与 `Source/FPSGAME/Weapons/LongGunReloadAudio.cpp` 属于本机宿主尚未推送到 `origin/main` 的代码拆分文件，本批不越界推送整文件，仅将对应改动精确登记于 [Integration/order.json](Integration/order.json)；另将本机拆分文件 `FPSPlayerBodyWeaponAssembly.cpp` 与 `FPSGAMECharacterFiring.cpp` 中的 2 处精确定点修复同步合入 `origin/main` 对应的未拆分文件 `FPSPlayerBodyEquipment.cpp` 与 `FPSGAMECharacter.cpp`。
