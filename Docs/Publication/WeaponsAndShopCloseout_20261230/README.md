# 武器封补、四店通用改造图、M4 零扭曲换弹、沙鹰后置瞄具、HK416 弹匣与 G18 大弹鼓 V4 收尾交付 · 2026-12-30

[制作索引](../../Production/README.md) · [武器与专服契约 SKILL](../../../skills/ue5-weapon-workflow/references/weapon-seal-rear-optic-drum-and-reload-contracts.md) · [收尾联机检查清单](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)

## 最终认可版本范围（6 项工作流 + 收尾 P0 加固）

| 模块 | 最终认可版本与核心交付 |
|---|---|
| 1. 枪械下机匣封底与 AKM 侧壁修补（`RearGripLowerSealAudit_20261229`） | 全 25 份现役武器资产（4 静态网 + 21 骨骼网）水密实心封补与 AKM 侧壁外向绕序修复（UE5 GeometryScript `.bin` `cw >= 98%` 硬门禁，全员 Non-Nanite 4-LOD / 保留 `DA_FactoryWeapon_LOD` 与全部骨骼/形态键）。 |
| 2. 四店通用特殊改造图与五栏卡片（`ShopUniversalModPlans_20261229`） | 新增 `ColdSteelShopCatalog.{h,cpp}` 收口 32 张 `>=2` 武器可用通用特殊改造设计图（铁匠 12 / 木匠 2 / 枪店 16 / 魔法店 2，`items.json` 32/32 命中、全为 `special` 档），接入权威交易校验与强锁单购；商店 UI 新增「装备 / 设计图 / 制造材料 / 消耗品 / 其他」五栏标签页。 |
| 3. M4 枪族站立右甩与零扭曲换弹（`M4FamilyReloadAndTossFix_20261229`） | 统一 M4A1 / HK416 / M16A2 / QBZ-191 战术与空仓右甩交接及 `IgnoreActorWhenMoving(Owner, true) + bUseCCD + WakeRigidBody()` 物理隔离（14/14 Chaos 站立/移动右甩全过）；零扭曲（`Δrx=Δry=Δrz=0.000°`）原味 GMod 手势逐弹匣贴合 126 条动画并补齐 6 条独立 40 发 `_ext` 换弹轨道。 |
| 4. 沙漠之鹰三构型方案 A 后置瞄具（`DesertEagleRearOptic_20261230`） | 原厂 / 金色子弹 / 霰弹手炮系统 `RD-01` 与 `HX-10` 统一迁至后套筒 `WPN_Slide` 基准，配套三款 2K CNC 后置底座 `MI_DE50_RearSaddle_{Factory,Pyre,Ferro}` 与全 11 骨架 `Seat_Optic` 形态键，覆盖单/双持、3P `FerroSeats`、拾取与改造台预览。 |
| 5. HK416 全 6 份弹匣上端镂空修复（`HK416MagTopSealFix_20261230`） | 修复 3 份骨骼枪身与 3 份静态弹匣顶部供弹口/卡榫孔/扩容接缝镂空（+0.0 MB 显存，升级 4-LOD / 3-LOD），并补齐 `HK416Attachments::Configure` 复用分支 7 项 RT/DF/GI/Decal/45m 剔除锁。 |
| 6. G18 50 发大弹鼓方案 B V4 升级（`G18Drum50Upgrade_20261230`） | 重构 `Ø58 mm` 6 螺栓轮毂环（6 放射筋零干涉）+ 哑光磷化发黑精钢 4K PBR（单不透明槽 `M_G18_Drum50_PBR` `ps=211`、`WeaponWetness=True` + `SelfWetSource()`、4-LOD Non-Nanite `[29816/12200/4880/1830]`、仅雕上方裸露顶发 `9×19mm` 实弹），同步刷新工匠台 `FramedFirearms/`（`1254×1254`）与独立改枪台 `AttachmentIcons20260913/`（`1024×1024`）双形态图标及 `gunsmith.json`（`violations=0`）。 |
| 7. 收尾联机/专服 P0 加固 | 补齐 `FPSPlayerBodyEquipment::CaptureWeapon` 专服 `-NullRHI` 下原厂 G18（单/双持）与 HK416（三枪身）原厂弹匣隐槽兜底及 `M_G18_ReserveMagazine` / `X13Reserve` 过滤，杜绝专服 3P 双弹匣重影。 |

## 工程资产保留清单与仓库边界

- **本地工程根**：`D:/FPS3D/FPSGAME`（`Content/` 联接至 `F:/FPSGAMEData/Content/`）。
- **已保留的最终制作源与核心重建脚本（仅留终版，其余阶段制品已归档同盘 `trash`）**：
  - D 盘核心重建脚本（15 份）：`Tools/Weapons/{RearGripLowerSealAudit_20261229,M4FamilyReloadAndTossFix_20261229,DesertEagleRearOptic_20261230,HK416MagTopSealFix_20261230,G18Drum50Upgrade_20261230}/` 对应核心 `.py`。
  - F 盘终版制作源与回执：`M4FamilyReloadAndTossFix_20261229/FinalSource/`（126 终版轨道 + `solved_exact_gmod_permag.json` + `accepted_manifest.json`）、`DesertEagleRearOptic_20261230/Optics/`（`DE50_RearOptics_Master.blend` + 3-LOD 镜体 FBX + 2K 底座贴图）、`HK416MagTopSealFix_20261230/HK416_MagTopSeal_Master.blend`、`G18Drum50Upgrade_20261230/Production/`（`G18_Drum50_SchemeB_GameReady.blend` + 4-LOD FBX + 3×4K PBR 贴图 + `IconsRaw/` + 回执）。
- **GitHub 主线结构适配**：`origin/main` 保留单文件 `FPSGAMECharacter.cpp` 且尚未合入部分并行会话消费者，本次以 `origin/main`（`74e2ea1aa`）为基线精确重放本会话全部 22 份可直接合入的源码/配置、15 份核心脚本、4 份 SKILL 沉淀与索引记录，其余 6 处本地并行基线消费者以同目录 `.patch` 保留增量记录（零夹带并行会话代码与 `.uasset`/`.fbx`/`.blend`/`.png`/`trash/` 二进制）。

## 同盘 `trash` 归档清单（非 NAS，待用户手动删除释放空间）

全部 **1,108 份** 阶段制品、旧版替换备份、一次性诊断/拼板脚本、检测截图与日志已按原盘可逆移入对应盘 `trash`（同盘隔离不计即时释放，用户手动清空后可释放 **4,379.64 MB / 4.28 GB**），逐文件 SHA-256 清单存于隔离目录外：`F:/FPSGAMEData/ArtProduction/Closeout_20261230/WeaponsAndShopCloseout_20261230_trash_manifest.json`。

| 盘符 | 同盘 `trash` 路径 | 文件数 | 原始体积 |
|---|---|---:|---:|
| D 盘 | `D:/FPS3D/FPSGAME/trash/WeaponsAndShopCloseout_20261230/` | 577 | 1,255,583,174 B (1,197.42 MB) |
| F 盘 | `F:/FPSGAMEData/trash/WeaponsAndShopCloseout_20261230/` | 531 | 3,336,798,524 B (3,182.22 MB) |
| **合计** | — | **1,108** | **4,592,381,698 B (4,379.64 MB)** |

## 构建与验收口径

- 本机编辑器构建：V4.2 `Tools/Build/Build-Editor.ps1` 实编实链发布 `FPSGAMEEditor Win64 Development`（批次 `0639342271497200334-b9846fc8d8564b0fb8a827a3bca7b0bc`，`Reused=false / LinkedModule=true / ExitCode=0 / IntegrityState=Verified / CheckedObjects=2437 / LayoutMismatches=0 / PublishedSlot=blue / OUR_STALE_COUNT=0`）。
- 离线校验：UE 5.8 `-NullRHI` 冷读审计 43 份触及模型（批次 `0639342268933422371-3d3d49f9a8b740e39c19b4e872a7bb45`，`exit=0`，全员 Non-Nanite 3~4 级有效屏占比 LOD）；`validate_modification_copy_standard.py` 零违规（本地与发布工作树双通过）。
- 运行验收状态：**`runtime_tested=false`**（未启动交互式 UE Editor 或 PIE 联机对局，交由用户实机体验）。
