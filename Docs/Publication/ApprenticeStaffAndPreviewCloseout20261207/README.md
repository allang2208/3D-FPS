# ApprenticeStaffAndPreviewCloseout20261207 收尾发布说明（2026-12-07）

## 1. 发布范围（仅源码、文本配置、可复现制作/发布脚本、技能与发布文档，零二进制资产）

- **学徒法杖全链路升级（5 槽架构、V4.3b/V5 杖头与微粒 VFX、V8 纯 Meshy 4 杖冠、4 杖冠方案 A、4 尾坠方案 B 定稿）**：
  - **数据与配置**：`Content/ColdSteelData/staff-gunsmith.json`、`Content/ColdSteelData/staffs.json`、`Content/ColdSteelData/status_effects.json`（新增 `crownArcStride` / `crownLeafWard` 并更新 `chainSpell`）、`Config/DefaultGame.ini`（补齐 `/Game/Weapons/ApprenticeStaff20260927` 常驻 Cook）。
  - **核心 C++ 实现**：
    - 法杖装配、特效与尾坠权威模块：`Source/FPSGAME/Weapons/Staff/{StaffAssembly.cpp,StaffCatalog.cpp,StaffGunsmith.cpp,StaffVisualFX.h,StaffVisualFX.cpp,StaffWeaponComponent.h,StaffWeaponComponent.cpp,StaffPendantEffects.h,StaffPendantEffects.cpp,StaffAssemblyAuditCommandlet.cpp,StaffGunsmithAuditCommandlet.cpp}`。
    - 4 杖冠方案 A（解绑杖头专精、尖刺破甲+受控增伤、电流施法+15%+电弧步频 5%/层上限 5 层、花环灵泉返蓝 15%+治疗护盾 +15%+玉叶护心减伤 10%、热浪炽热连咏滚动 5 层+熔炉过载暴击 +10%/耗蓝 +10%）与 4 尾坠方案 B 定稿（冰魄全系削韧 +10%+寒冷 3 s+冰系封顶 2 层虚弱、爆鸣雷铃全系暴击 +10%+3 m/4 m 雷爆、净厄藤坠蓝耗 -10%+自净 10 s/光系 6 s 回 4% HP+回体 15+友方单驱 8 s、烈焰吊坠魔伤 +5%+炽焰地面 10%/0.5 s 持续 5 s/火系 8 s 且炽焰地面独享 +20% 穿透）全 17 魔法路由与联机复制：`Source/FPSGAME/Combat/{CombatFormulaRuntime.cpp,CombatStatusFormula.h,CombatStatusFormula.cpp}`、`Source/FPSGAME/Multiplayer/{FPSStatusReplicationComponent.h,FPSStatusReplicationComponent.cpp,ColdSteelPlayerSpellCast.cpp}`、`Source/FPSGAME/Movement/FPSPlayerDodge.cpp`、`Source/FPSGAME/Monsters/{MonsterCombatComponent.h,MonsterCombatComponent.cpp,MonsterToughnessBar.cpp,UnknownHumanoidPresentation.cpp}`、`Source/FPSGAME/Weapons/MagicCrystalRecovery.cpp`、`Source/FPSGAME/Characters/{FPSPlayerBodyEquipment.cpp,FPSPlayerBodyMotionApply.cpp,FPSStaffPoseDiagnosis.cpp}`、`Source/FPSGAME/NPC/VillageElfMage.cpp`、全系技能模型与组件（`Source/FPSGAME/Skills/{AbsoluteZeroTypes.h,BlizzardTypes.h,IceArmorTypes.h,IceSpikeTypes.h,IceWallTypes.h,ColdSteelSpellCrafting.h,ColdSteelSpellFeedback.h,ColdSteelSpellMana.cpp,ColdSteelRuneMagicModel.cpp,ColdSteelAbsoluteZeroModel.cpp,ColdSteelBlizzardModel.cpp,ColdSteelElectricMagicModel.cpp,ColdSteelFireMagicModel.cpp,ColdSteelFireTornadoModel.cpp,ColdSteelFireballModel.cpp,ColdSteelHolyLightModel.cpp,ColdSteelIceArmorModel.cpp,ColdSteelIceSpikeModel.cpp,ColdSteelIceWallModel.cpp,ColdSteelLightningHasteModel.cpp,ColdSteelLightningModel.cpp,ColdSteelSanctuaryDomainModel.cpp,ColdSteelThunderJudgmentModel.cpp,FPSHolyLightComponent.cpp,FPSIceArmorComponent.cpp,FPSLightningHasteComponent.cpp,FPSSanctuaryDomainComponent.cpp}`）及 UI 详情/图标/状态显示（`Source/FPSGAME/UI/{ColdSteelItemTooltipData.cpp,ColdSteelProfileItems.cpp,ColdSteelStaffModificationUI.h,ColdSteelStaffPickup.cpp,ColdSteelStatusModel.h,StatusEffectIconPainter.cpp}`）。
  - **收尾联机与性能 P0 加固（8 项）**：`AFPSStaffFlameGround` 与 `AFPSStaffThunderBurstFX` 补齐 `NetSpawnServerTime` 晚进同步与专服停 `Tick`、`SpawnSystemAttached` + `EndPlay` 销毁消除 Niagara/`UThermalTargetSubsystem` 泄漏、无衰减 `S_LightningCast1` 接入空间衰减（`ATT_FireMagic` + 缓存兜底）、炽焰地面伤害改局部 `OverlapMultiByObjectType` 消除全图 `TActorIterator`、炽焰地面纳入法杖自身 `magicDamagePercent`/连咏乘区、自 Buff 移除 `IsImmune()` 误拦截并补 `ForceNetUpdate()`、客端纯回血补 `MarkGuestProfileDirty()`、1P/3P 法杖与 V8 皇冠挂件补齐 RT/DF/Decal/50m 剔除隔离与 `FirstPersonPrimitiveType` 同步。
- **改造页中央预览区满幅扩域、右键平移与双画幅工坊台面背景（`ArtisanRefitFullStage20261207`）**：
  - `Source/FPSGAME/UI/{SM4PreviewSurface.h,M4GunsmithWidget.h,M4GunsmithWidget.cpp,M4GunsmithLayout.cpp,M4GunsmithPreview.cpp,M4StandalonePreview.cpp,M4StaffGunsmith.cpp,M4BowGunsmith.cpp,M4MeleePreview.cpp}`：修复 `CloseStandalonePreview() -> ReleasePreview()` 误置空 `PreviewSurface` 锁死 `1200×800` 分辨率导致宽屏放大左右截断的根因，移除内缩 `Padding` 与 `ScaleToFit` 限制实现 100% 满幅 `1600×760` 渲染，缩放上限升至 `3.0×` 并新增全武器通用右键平移（注：依赖未并入 `origin/main` 并发工匠改造台/盾牌重构的本地文件 `M4GunsmithArtisanUI.cpp` / `M4ShieldGunsmith.cpp` / `FPSPlayerBodyWeaponAssembly.cpp` 保留在本机工作区，不夹带推送）。
  - `Tools/UI/publish_wide_workbench_backdrops_20261207.py`：4 张 `2048×1080`（`1.896:1`）宽幅工坊台面背景发布工具。
- **可复现制作/导入脚本与技能沉淀（SKILL）**：
  - 保留现役终版脚本 `Tools/Weapons/ApprenticeStaffUpgrade20261204/`（23 份）与 `SourceAssets/ApprenticeStaff20261204/README.md`；
  - 沉淀 3 处领域技能：`skills/_shared/ue5-ui-umg-slate/references/preview-rendering.md`（满幅预览、右键平移与双画幅 `2048×1080` 台面背景基准）、`skills/_shared/ue5-weapon-workflow/references/staff-modular-production.md`（Meshy 纯原模直通、F 类 Non-Nanite 4-LOD + RT/DF 隔离、解绑杖冠与尾坠联机契约）、`skills/ue5-multiplayer-netcode/SKILL.md`（规则 33：瞬态/持续地面特效晚进时钟、Niagara 释放、局部重叠、3D 衰减与自 Buff 免疫/复制铁律）。

## 2. 清理归档、模型 Nanite/LOD 与内容依赖（不入公开 Git）

- **已归档冗余/一次性/检测截图/废案/自动备份文件**：**407 个文件（`414.78 MB`）** 已同盘迁移至 `trash/ApprenticeStaffAndPreviewCloseout20261207/`，逐文件 SHA-256 校验零误差（`sha256_mismatches=0`）；完整恢复清单位于隔离目录外 `F:/FPSGAMEData/ArtProduction/ApprenticeStaff/Closeout20261207/cleanup-manifest.json`，摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `D:/FPS3D/FPSGAME/trash/ApprenticeStaffAndPreviewCloseout20261207/`：68 文件（`12.41 MB`），含 `Work/StaffUpgrade20261204` 临时目录、18 份已退役 V3/V6/V7 与一次性 QA 脚本、22 份中间编译日志。
  - `F:/FPSGAMEData/trash/ApprenticeStaffAndPreviewCloseout20261207/`：339 文件（`402.36 MB`），含 `ArtReviews/{ApprenticeStaff/{HeadRedesign20261206,Upgrade20261204},ColdSteelUI/ArtisanRefit20261207}` 全部 178 份审查截图与原图（`167.08 MB`）、6 份 `.blend1` 自动备份（`129.17 MB`）、57 份退役 V3/V6/V7 草稿（`85.77 MB`）及 98 份一次性生产日志与探针脚本（`20.35 MB`）。
  - **完整保留**：`F:/FPSGAMEData/Content/Weapons/ApprenticeStaff20260927/` 全量正式 `.uasset`、`Content/ColdSteelUI/ArtisanRefit/*-bench.png`（4 张 `2048×1080`）、`Content/ColdSteelData/{Icons,AttachmentIcons20260913}/` 全部现用图标、最终 `.blend` 母版（`Staff_Upgrade_20261204` / `Staff_HeadsV4_Meshy` / `Staff_StormCore_V5` / `Staff_Crowns_V8_Meshy`）、Meshy 原始 `.glb`、所有 `Before*` 回退备份与所有 `.json` 发布回执。
- **UE 5.8 `-NullRHI` 实测 Nanite / LOD 状态（F 类动态高模配件）**：4 顶 V8 Meshy 杖冠均保持 **Non-Nanite + 4 级 LOD**（`43.4k–56.0k → 23.8k–30.8k → 12.1k–15.7k → 5.2k–6.7k` tris、`NoCollision` 挂件、共享 2×2 `4096×4096` 图集 `never_stream=false`），并已在 1P/3P 装配组件补齐 HWRT/DF/Decal/50m 剔除隔离。
- **本地二进制资产依赖（不入公开仓库）**：
  - `/Game/Weapons/ApprenticeStaff20260927/`（全 5 槽正式网格、材质、贴图、GPU 微粒与图标）
  - `Content/ColdSteelUI/ArtisanRefit/{mage,gunsmith,blacksmith,bowyer}-bench.png`（UFS 打包，4 张 `2048×1080`）
  - `Content/ColdSteelData/AttachmentIcons20260913/` 与 `Content/ColdSteelData/Icons/ue_apprentice_staff.png`

## 3. 构建与校验状态

- **编链核验（本机完整宿主）**：`FPSGAMEEditor Win64 Development` 编链零错零新增告警（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-07 15:44:00`，`70,730,240 B`，16 份收尾源码 `STALE=0/16`，日志 `Saved/BuildEditor/closeout-audit-fixes-20261207-v2.log`）。
- **运行验收**：`runtime_tested=false`（未启动交互式 UE / 未执行 PIE；交由用户实机验证）。
