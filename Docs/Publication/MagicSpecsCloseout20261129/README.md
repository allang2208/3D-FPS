# 火冰 8 技 7 节点专精、火龙卷、写实火焰/台风眼法阵升级与联机/性能加固交付（`MagicSpecsCloseout-20261129`）

本批公开 2026-11-28 至 2026-11-29 完成的火系新魔法《火龙卷》、火系特效升级（熔核火球 / 天灾陨星 R8–R9 / 龙息 3D FBM 体积焰与洁净 1P 余烬 R7–R8）、火冰两系全部 8 项技能 7 节点专精（56 枚冷钢专精图标）、暴风雪圆形判定 + TyphoonV6 台风眼云幕 + ArcaneV3 风眼矢量法阵、全量联机与性能加固、已沉淀 SKILL 及清理归档摘要。

---

## 1. 公开交付范围

1. **火系新魔法《火龙卷》（`FireTornado20261128`）**
   - 新增模块：`Source/FPSGAME/Skills/{FireTornadoTypes.h, FireTornadoAssets.h, FireTornadoDamage.h, FireTornadoPath.h/.cpp, FPSFireTornado.h/.cpp, FPSFireTornadoComponent.h/.cpp, ColdSteelFireTornadoModel.cpp}`、`Docs/Skills/fire-tornado-20261128.md`。
   - 接入技能树与档案版本 `SkillProgressVersion 34→35`（`Content/ColdSteelData/{skills.json, skill-tree.json}`、`ColdSteelSkillProgression.cpp`、`ColdSteelSkillRules.cpp`、`ColdSteelSpellMana.cpp`、`ColdSteelPlayerSpellCast.cpp`、`ColdSteelPlayerState.h/.cpp`、`ColdSteelProfileRecovery.h`、`PlayerSkillAssets.cpp`、`Config/DefaultGame.ini`），提供冷钢图标 [fire_tornado_cold_steel.png](../../../Content/ColdSteelData/Skills/fire_tornado_cold_steel.png)。
   - 作者脚本：`Tools/Skills/{author_fire_tornado_assets.py, run_author_fire_tornado_assets.ps1}`、`SourceAssets/FireTornado20261128/{Meshes/make_tornado_funnel_mesh.py, Icons/make_fire_tornado_icon.py, AudioR1/{mix_fire_tornado_layers.py, import_spec.json, master_spec.json, mix_manifest.json, master_manifest.json}}`。
2. **火系写实视觉升级（`FireballMoltenVFX` / `MeteorCataclysmR8–R9` / `DragonBreath VolumeV8R7–R8`）**
   - `Tools/Skills/{author_fireball_molten_vfx.py, run_author_fireball_molten_vfx.ps1, author_meteor_cataclysm_r8.py, run_author_meteor_cataclysm_r8.ps1, author_dragon_breath_r7.py, author_dragon_breath_r8.py}`、`Source/FPSGAME/{RainAssetEditor.h/.cpp, Skills/{MeteorAssets.h, MeteorGroundFire.cpp, MeteorImpactPresentation.cpp, MeteorVisualCaptureCommandlet.cpp, FPSDragonBreath.cpp}}`。
   - 真随机 3D FBM HLSL 着色器：`SourceAssets/DragonBreath20261013/{VolumeV8R7_20261128, VolumeV8R8_20261128}/DragonFlame{Color,Density,Extinction,Warp}R{7,8}.hlsl`；R8.4 洁净 1P 喷焰与热油同源陨星火海（`Config/DefaultGame.ini` 注册 `/Game/Skills/FireMagic20260921/MeteorCataclysmR8`）。
3. **火冰全部 8 技 7 节点专精与 56 枚冷钢图标（`FireSpecs20261128` / `IceSpecs20261128` / `AbsoluteZeroSpec20261129`）**
   - **火系 4 技**：火球（熔核余震 / 裂焰 / 野火回涌）、火龙卷（飓焰核芯 / 牵引 / 末爆）、陨星（星陨连天 / 火焰易伤 `fireVulnerability` / 熔火回流）、龙息（炽核贯息 / 龙鳞减伤与轻僵直抗性 / 灼甲熔穿）。
   - **寒冰 4 技**：冰锥（极冰贯星 4 阶段合枪特效与蓄力直冻）、冰墙（崩冰爆裂核心 / 冰堡庇护 `iceWallCover` / 棘霜寒雾）、暴风雪（圆形整片判定 + TyphoonV6 台风眼云幕 + 2K 4 通道矢量法阵 `T_BlizzardEyeArcaneV3 / M_BlizzardEyeSigil` + 风眼冰陨核心）、绝对零度（冰崩双震 `dualCollapseCore` 二段内拉坍缩与第二道 3D 冲击波环 / 霜甲庇护 `frostBastion` / 坚冰铠甲延寿 `ExtendDuration` / 破壁二爆）。
   - 数据与源码：`Content/ColdSteelData/{skill-tree.json, skills.json, status_effects.json}` + 56 枚原始冷钢图标 `Content/ColdSteelData/Skills/Specs/*.png`（已于 `.gitignore` 精确放行）；`Source/FPSGAME/Skills/{ColdSteelSkillTree.h/.cpp, ColdSteelFireballModel.cpp, ColdSteelFireMagicModel.cpp, ColdSteelFireTornadoModel.cpp, ColdSteelIceSpikeModel.cpp, ColdSteelIceWallModel.cpp, ColdSteelBlizzardModel.cpp, ColdSteelAbsoluteZeroModel.cpp, FPSFireball*.*, FPSFireMagicComponent.*, FPSMeteorStrike.*, FPSDragonBreath.cpp, FPSIceSpike*.*, FPSIceWall.*, FPSIceArmorComponent.*, FPSBlizzardZone.*, FPSAbsoluteZero*.*, FPSFrostSurfaceMesh.*, Blizzard*.*, AbsoluteZeroTypes.h, FireballTypes.h, FireMagicTypes.h, IceSpikeTypes.h, IceWallTypes.h}`、`Combat/{CombatFormulaRuntime.*, CombatStatusFormula.*}`、`Multiplayer/{FPSStatusReplicationComponent.*, ColdSteelPlayerSpellCast.cpp, ColdSteelPlayerState.h/.cpp}`、`Movement/{FPSPlayerDodge.cpp, FPSImpactPushMovement.cpp}`、`Characters/FPSPlayerBodyReactions.cpp`、`UI/{ColdSteelSkillTreeDetail.cpp, ColdSteelSkillTreeScreen.h/.cpp, ColdSteelSkillTreeSources.cpp, SColdSteelSkillTreeCanvas.cpp, StatusEffectIconPainter.cpp}`。
   - 暴风雪台风眼与法阵离线配方：`Tools/Skills/{build_blizzard_typhoon_v6.py, generate_blizzard_eye_arcane_v3.py, author_blizzard_eye_arcane_v3.py, make_typhoon_review_sheet.py}`、`SourceAssets/BlizzardSpec20261128/{BlizzardEyeSigil.hlsl, typhoon-v6-assets.json, blizzard-eye-arcane-v3.json}`、`SourceAssets/{FireSpecs20261128, IceSpecs20261128}/Icons/make_*_spec_icons.py`。
4. **全量联机与性能加固（2026-11-29 审计收口）**
   - 5 项专精战斗回蓝统一改走 `RestoreMagicCrystalResources(Pawn, 0.f, Amount)`（单调递增 `MagicCrystalManaRestored` + `ClientMagicCrystalMana` 即时 RPC）并将高频冷却/回蓝奖励由 `CommitState()` 改为 `StageTraining()` 消除游戏线程同步写盘微卡顿。
   - 补齐 `absoluteZero` 服务端 `PendingCastSkill` 超时与卸杖 `CancelPendingNetworkCast()` 防锁死；统一 `FPSIceWall` / `FPSBlizzardZone` 的 `NetStartedAt / NetStateAt` 为 `GetServerWorldTimeSeconds()`；服务端收紧冰锥合枪 `LanceChargeAge` 校验；修复 `FPSIceArmorComponent::ExtendDuration` 旁观重播音效与 `FPSAbsoluteZeroNova` 晚入场二段闪光；缓存暴风雪台风眼法阵世界变换消除多余 RenderState 脏标。
5. **沉淀 SKILL 与仓库整理**
   - `skills/ue5-skill-magic-workflow/SKILL.md` & `skills/_shared/ue5-skill-magic-workflow/SKILL.md`
   - `skills/ue5-skill-magic-workflow/references/skill-tree-and-specializations.md`（增补火冰 8 技 7 节点专精标准、冷钢图标、单调回蓝与 `StageTraining` 防卡顿铁律）
   - `skills/ue5-skill-magic-workflow/references/arcane-circle-and-frost-vfx.md` & `skills/_shared/ue5-skill-magic-workflow/references/arcane-circle-and-frost-vfx.md`（增补高空云底悬挂法阵定位、D3D12 无头截帧参数、写实火焰体积云与 1P 洁净龙息）
   - `Docs/Publication/MagicSpecsCloseout20261129/cleanup-summary.json`（2,363 份一次性截帧/审查拼图/淘汰音频候选/重复图标副本/过程日志归档至 `trash/MagicSpecsCloseout-20261129/`，总计 `1,260.07 MB`，SHA-256 逐文件读回校验 0 错误）
   - `Docs/Publication/MagicSpecsCloseout20261129/Integration/shared-host-hooks.md`

---

## 2. 本地二进制与外部依赖边界（不入 Git）

按 `.gitignore` 与 `WORKFLOW.md` 第 5 节，以下大体积 UE 包、可编辑原始图/音频及回退备份保留于本机与 `F:/FPSGAMEData/`（待 NAS 备份），均可通过本批公开脚本一键重建/重导：

- UE 正式包（`/Game/Skills/...` `.uasset`）：
  - `/Game/Skills/FireTornado20261128/*`（漏斗/热浪网格、火焰 Niagara/材质、`S_FireTornado_{Cast,Loop,End}` 音频）
  - `/Game/Skills/Fireball/*`（熔核过载 Niagara/材质更新）
  - `/Game/Skills/FireMagic20260921/MeteorCataclysmR8/*`（陨星天灾 R8/R9 与热油同源火海资产）
  - `/Game/Skills/DragonBreath/*`（`M_DragonVolumeFlame_R2`、`MI_DragonVolumeFlame_R2`、`Range2x_NS_DragonVolume` R8.4 体积焰与洁净 1P 余烬）
  - `/Game/Skills/Blizzard/TyphoonV6/*`（`M_BlizzardTyphoonCloud`、`NS_BlizzardTyphoonCloud`、`T_BlizzardEyeArcaneV3`、`M_BlizzardEyeSigil` 等 5 份资产）
- 制作源、回执与清理清单（本地保留）：
  - `D:/FPS3D/FPSGAME/SourceAssets/{FireSpecs20261128, IceSpecs20261128}/Icons/Raw/*.png`（16 份 2×2 原始图源）
  - `D:/FPS3D/FPSGAME/SourceAssets/ArcaneCirclesV3_20261127/T_BlizzardEyeArcaneV3.png`
  - `D:/FPS3D/FPSGAME/SourceAssets/FireTornado20261128/{Meshes/*.obj, Icons/fire_tornado_raw.png, AudioR1/{Masters,Mixed,5 selected WAVs}}`
  - `F:/FPSGAMEData/ArtProduction/{DragonBreathR7_20261128, DragonBreathR8_20261128, FireTornado20261128, FireballSpec20261128, MeteorCataclysmR8_20261128}/**/{*.json, BeforeR6/*, BeforeR7/*}`
  - 本批逐文件 SHA-256 清理清单：`F:/FPSGAMEData/ArtProduction/Skills/MagicSpecsCloseout-20261129/cleanup-manifest.json`

---

## 3. 编译与验证状态

- **本地编译**：`FPSGAMEEditor Win64 Development` 最终增量编译链接零错误通过（`BUILD_EXIT=0`，`Binaries/Win64/UnrealEditor-FPSGAME.dll` @ `2026-11-29 13:10:01`，`61,320,704 B`，全部编辑文件 `STALE_COUNT=0`，日志 `Saved/BuildEditor/specs-mp-perf-audit-fix-20261129.log`）。
- **离线数据与视觉核验**：火冰 8 技专精节点全部 `implemented=true`、56/56 冷钢图标完整、绝对零度 `47/47` 参数键全匹配；暴风雪 `TyphoonV6` 与风眼 `ArcaneV3` 法阵、陨星 R8/R9、龙息 R7/R8.4 均已通过无头 D3D12 离屏多视角目检。
- **实机验证**：`runtime_tested=false`（UE 编辑器保持关闭，未执行交互式 PIE 实机验收）。
