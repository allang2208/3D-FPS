# AKM 火长矛 V4 / QBZ-191 过热 V3-V4.2 / 感电附魔 V1 精修收尾交付 · 2026-12-30

[制作索引](../../Production/README.md) · [武器 VFX 与联机契约](../../../skills/ue5-weapon-workflow/references/legendary-irons-overheat-firelance-v2-aaa-vfx.md) · [收尾联机检查清单](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md) · [感电附魔记录](../../Combat/enchant-electrified-melee-20260930.md)

## 最终认可版本范围

| 模块 | 最终交付版本与核心变更 |
|---|---|
| AKM 火长矛枪身系统 | V4 细腻烈焰螺旋锥（`SM/M_AKM_FireLance_{MachCone,RefractSheath,JetPlume,Breakthrough}` + 5 组 Niagara）；被动保持全自动模式（子弹物理伤害 `+25%`、腰射散布 `-25%`、有效射程 `-25%`、有效射程内暴击伤害 `+50%`）；连续开火 `30` 发蓄满 `100` 点热量条（停火 `3 s` 后每秒散热 `12` 点）；步战 / 滞空按 `G` 键触发参考三角洲威龙喷气节奏的 `1P` 刺刀突刺与镜头曲线（冷却 `6.5 s`、骑乘禁用、`LanceThrustMissDuration = 1.12 s` / `HitPlayRate = 1.00`）；途中遇硬表面、怪物或任意无法继续前进物体立即撞停结算前方 `3.5 m × 90°` 伞形火焰爆发（主要挂钩过热过载幅度 `0.60×–4.20×` 与面板/手持物理伤害、次要挂钩面板魔法伤害）并反向击退玩家约 `2.8 m`、外推目标 `3.4–4.6 m`，击杀任意目标即刻刷新冷却并返还 `50%` 热量；撞击接入 Candidate B 48 kHz/24-bit 独立 `1P`/`3D` 爆轰音效（`SW_AKM_FireLance_Impact_{1P,3D}` + `ATT`/`CON`）并叠加复用 `S_MeleeHit_Quick`。 |
| QBZ-191 碳纤维螺旋过热系统 | 废弃旧 `G` 键泄压/锁枪/淬火，升级为 V3/V4.2 纯热量递增自动过载：`20` 发积满 `100` 点热度（每发 `+5`、换弹/切枪保留、停火 `4 s` 后 `-10/s`），射速线性提升至满热 `+50%`，满 `100` 自动过载（`<85` 退出，后坐力 `+30%`、枪械稳定性 `-25%`、物理护甲穿透 `+25%`）；Blender 修补 `SK_QBZ191_Obsidian_Manny` 枪口截断缝隙（零改 103 骨 `RefSkeleton`）并将廉价横向喷火升级为贴合散热槽的 3A 超音速气刃与折射热浪/星屑火星；下方 HUD 过载进度条锁等默认体力条宽，文字置于右侧且过载态直接显示百分比。 |
| 附魔卷轴：感电的 | 恢复初版 V1 贴刃环绕电弧并精修为低频缓动细腻紫蓝细弧（`Hold 0.19–0.23 s + Fade 0.27–0.31 s`，`NS_ElectrifiedMelee` `Lifetime=0.62 s`），按实测刃截面外廓先建样条再激活避免穿模与首帧丢弧；补齐 `UFPSMeleeLightningComponent` 与 `AFPSLightningArc` 四重专用服守卫及点光 `WeaponTransientFX` 隔离。 |
| 联机/性能收尾与图鉴同步 | 修复 9 项 P0 联机/性能缺陷（单调脉冲序号 + `0.85 s` RTT 多播去重 + 晚进首包抑制、120 Hz 冷态停 `SetMaterial`/Niagara `Deactivate()`、`UPointLightComponent` 去除 `SetOnlyOwnerSee` 改本地分支门控、四重专服拦截）；清理 `status_effects.json` 与 `StatusEffectIconPainter.cpp` 中 5 条废弃 V2 状态、更新 `items.json` 火长矛设计图说明与 `ColdSteelQuickSlot.cpp` `G` 键浮窗说明、移除零引用 `qbz191_thermal_vent.{png,uasset}`；`validate_modification_copy_standard.py` 19 表 1005 项 + 18 卷轴 **`violations=0`**。 |

## 工程资产与仓库边界

- **本地工程根**：`D:/FPS3D/FPSGAME`（`Content/` 联接至 `F:/FPSGAMEData/Content/`）。
- **已保留的最终制作源与脚本**：
  - AKM 火长矛 V4：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMFireLanceKineticV2_20261225/SpiralFlameV4_20261227/`、`D:/FPS3D/FPSGAME/SourceAssets/AKMFireLanceAudio_20261228/`（Candidate B 源与 1P/3D 母带、provenance/manifests）、`Tools/Weapons/AKMFireLanceKineticV2_20261225/` 7 份核心重建脚本。
  - QBZ-191 V3/V4.2：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/QBZ191OverheatV3_20261229/{FBX,Textures,Shaders}/` 与回执、`Tools/Weapons/QBZ191OverheatV3_20261229/step{0,1,2}_*.py`、`Tools/QBZ191Obsidian_20261215/Overheat/definition.json`。
  - 感电附魔 V1 精修：`Tools/Skills/build_electrified_melee.py`。
- **未执行的高面数 P2 候选项（按用户决定暂不动）**：`SK_QBZ191_Obsidian_Manny`（283,884 三角面）与 `SM_QBZ191_OBS_Crown`（64,352 三角面）保持原样。
- **GitHub 主线结构适配**：`origin/main` 保留单文件 `FPSGAMECharacter.cpp`、单条下方进度条 `ColdSteelStaminaHUD.cpp` 与未拆分 `VillageSmartTurret.cpp`，本次提交以 `origin/main` 为基线逐项重放本会话改动，未夹带本地并行会话源码与商业/UE 二进制包（`.uasset` / `.fbx` / `.wav` / `.png` / `trash/` 均按 `.gitignore` 留存本机）。

## 同盘 `trash` 归档与恢复清单（非 NAS，待用户手动删除）

全部 153 份冗余阶段制品、旧版 V2/V3 备份、检测截图、GIF、日志与一次性脚本已按原盘移入对应盘 `trash`（同盘隔离，不计入即时释放空间，待用户手动删除后释放 **253.23 MB**），逐文件 SHA-256 恢复清单保存在隔离目录外：`F:/FPSGAMEData/ArtProduction/Closeout_20261230/trash_manifest.json`。

| 盘符 | `trash` 目录 | 文件数 | 原始体积 |
|---|---|---:|---:|
| D 盘 | `D:/FPS3D/FPSGAME/trash/WeaponVFXAndElectrifiedCloseout_20261230/` | 19 | 2,060,463 B (1.97 MB) |
| F 盘 | `F:/FPSGAMEData/trash/WeaponVFXAndElectrifiedCloseout_20261230/` | 134 | 263,474,890 B (251.27 MB) |
| **合计** | — | **153** | **265,535,353 B (253.23 MB)** |

另早先收尾审计已将 4 份零引用 QBZ-191 V2 `.uasset`（`SM/M_QBZ191_{SlagBurst,ThermalVortex}`，`350,178 B`）备份至 `Y:/备份/FPSGAME_AssetClean_20261230/QBZ191OverheatV2_Retired/` 并退场。

## 构建与验收口径

- 本地开发工程经 V4.2 `Tools/Build/Build-Editor.ps1` 完成 `FPSGAMEEditor Win64 Development` 编译、链接与对象完整性校验（`BUILD_EXIT=0`、`STALE_COUNT=0`），详见 `Work/CloseoutAudit_20261230/` 回执。
- 离线校验：`validate_modification_copy_standard.py` 零违规（工作区与 `origin/main` 发布树双通过）、UE 5.8 `-NullRHI` 资产冷启核验全通（`Work/CloseoutAudit_20261230/asset_audit_report.json`）。
- 运行验收状态：**`runtime_tested=false`**（未启动交互式 UE Editor 或 PIE 联机对局，交由用户实机体验）。
