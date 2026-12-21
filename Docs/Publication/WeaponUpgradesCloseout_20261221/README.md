# 武器配件 4K PBR 全面升级、三挺机枪翻新与联机收尾交接（2026-12-21）

2026-12-21。本次 Git 发布基于远端 `origin/main`（`57568dfbb`）分离本轮 13 项武器与配件升级、联机/专服收尾修复、制作脚本、技能沉淀与退役归档摘要。正式开发入口为 `D:/FPS3D/FPSGAME`，游戏 `Content` 联接到 `F:/FPSGAMEData/Content`，运行时一律以 `/Game/...` 引用；完整 4K PBR 母本、FBX、贴图与改前无损回滚包留在本机 `F:/FPSGAMEData/ArtProduction/`。

## 交付范围

| 模块 | 现用版本与重建/恢复入口 |
|---|---|
| QBZ-191 冲刺衔接 & 腰射散布/镭射收束 | `gunsmith.json` 接入 `blessed_laser` `hip_spread_mult=0.35`（`-65%`）、`laser` `0.72`（`-28%`）、`ue_qbz191` `spread_mult=1.6`；冲刺衔接与腰射散布消费路径见本批 `Integration/` 补丁。 |
| 战术枪灯 `FL-01`（`flashlight`） | [Tools/Weapons/Flashlight_20261220](../../../Tools/Weapons/Flashlight_20261220/README.md)，正式包 `/Game/Weapons/TacticalDevices20260913/FL01_R3`（53 个 3–4 LOD 网格 + 4 套静态光照启用主材质 + 8 张 4K 贴图），母本 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2`。 |
| 全景红点 `RD-01`（`panoramic_red_dot`） | [Tools/Weapons/PanoramicRedDot_20261220](../../../Tools/Weapons/PanoramicRedDot_20261220/README.md) · [`PanoramicRedDotAssets.h`](../../../Source/FPSGAME/Weapons/PanoramicRedDotAssets.h)，正式包 `/Game/Weapons/PanoramicRedDot_20261220`（9 变体 3-LOD、红点中心与 `SightRear` 弹着点同轴；S12K 保留独立 `S12K_Game_R3`）。 |
| 通用制退器 `M7-3B` & 竞赛制退器 `KRS-42` | [Tools/Weapons/MuzzleBrakes_20261220](../../../Tools/Weapons/MuzzleBrakes_20261220/README.md) · [`MuzzleBrakeAssets.h`](../../../Source/FPSGAME/Weapons/MuzzleBrakeAssets.h) · [LMGMuzzles_20261221](../../../Tools/Weapons/LMGMuzzles_20261221/fit_lmg_muzzles.py)，正式包 `/Game/Weapons/MuzzleBrakes_20261220`（24 变体，覆盖步枪/手枪/狙击/S12K/PKM/M249）。 |
| 通用消音器 `NT4-S` / `KESTREL-9K` & 传说 `VEX-30M Heavy` | [Tools/Weapons/Suppressors_20261220](../../../Tools/Weapons/Suppressors_20261220/README.md) · [`SuppressorAssets.h`](../../../Source/FPSGAME/Weapons/SuppressorAssets.h) · [`VexHeavySuppressorComponent.{h,cpp}`](../../../Source/FPSGAME/Weapons/VexHeavySuppressorComponent.cpp)，正式包 `/Game/Weapons/Suppressors_20261220`（36 变体；`vex_30m_heavy` 全 16 枪数值与击杀强化必暴击+50% 权威闭环）。 |
| 斜握把 `KAG-45M` & 垂直握把 `VGR-90S` / `SVF-4K` | [CantedGrip_20261220](../../../Tools/Weapons/CantedGrip_20261220/README.md) · [`CantedGripAssets.h`](../../../Source/FPSGAME/Weapons/CantedGripAssets.h) · [VerticalGrips_20261220](../../../Tools/Weapons/VerticalGrips_20261220/README.md) · [`VerticalGripAssets.h`](../../../Source/FPSGAME/Weapons/VerticalGripAssets.h)，正式包 `/Game/Weapons/CantedGrip_20261220`（19 变体）与 `/Game/Weapons/VerticalGrips_20261220`（37 变体）。 |
| 工学共振握把 `HRX-8M` / `HRX-8M-C` & 棱镜阻手器 `PRX-7H` | [ResonanceGrip_20261220](../../../Tools/Weapons/ResonanceGrip_20261220/README.md) · [`ResonanceGripAssets.h`](../../../Source/FPSGAME/Weapons/ResonanceGripAssets.h) · [PrismHandstop_20261220](../../../Tools/Weapons/PrismHandstop_20261220/README.md) · [`PrismHandstopAssets.h`](../../../Source/FPSGAME/Weapons/PrismHandstopAssets.h)，全 16 枪 30 枪身 0 手套穿插（`HRX-8M-C` 紧凑正圆 QD；`prism_handstop` 统一命名「棱镜阻手器」）。 |
| 可伸缩战术枪托 `VKT-68S`（`tactical_telescopic`） | [Tools/Weapons/TelescopicStockUpgrade_20261221](../../../Tools/Weapons/TelescopicStockUpgrade_20261221/README.md)，隔离材质包 `/Game/Weapons/TelescopicStockVKT68S_20261221` + 全 14 枪 4-LOD 原位升级，改前 27 份备份保留于 `F:/FPSGAMEData/ArtProduction/TelescopicStockUpgrade_20261221/Backup_BeforeReplace/`。 |
| PKM / M249 / QJB-201 三挺机枪 4K 哑光写实升级 | [PKMUpgrade_20261221](../../../Tools/Weapons/PKMUpgrade_20261221/README.md) · [M249Upgrade_20261221](../../../Tools/Weapons/M249Upgrade_20261221/README.md) · [M249StockFix_20261221](../../../Tools/Weapons/M249StockFix_20261221/fit_m249_v5_legendary_stock.py) · [LMG201Upgrade_20261221](../../../Tools/Weapons/LMG201Upgrade_20261221/README.md)。M249 拆分原厂机械照门与联动拉机柄、默认无脚架（`m249_bipod` 可改装）、接入 CODMod 开火/消音音轨并修复传说托；QJB-201 R2 暂停当前阶段，二期精修与通用枪口适配已记入 [Backlog.md](../../Backlog.md)。 |
| 收尾联机/专服加固与技能沉淀 | 补齐三挺机枪专服 3P 枪声路由与 `-NullRHI` 3P 隐藏槽逻辑兜底、`UVexHeavySuppressorComponent` fail-closed/生产工具防呆/单左手回退、1P 配件组件 HWRT/DF/Decal 隔离、18 套新配件主材质 `used_with_static_lighting=True` 及 3 个 M249 附属件 4-LOD；沉淀 [attachment-and-lmg-4k-pbr-upgrade-contracts.md](../../../skills/ue5-weapon-workflow/references/attachment-and-lmg-4k-pbr-upgrade-contracts.md) 与 [closeout-audit-checklist.md](../../../skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)。 |

## 共享宿主增量补丁与本机依赖

- 本轮直接提交全部独立新增源码、纯本轮变动的武器 C++ 头文件/源文件、14 套 `Tools/Weapons/` 重建脚本、技能规范、AlwaysCook 配置与 `gunsmith.json` 精确增量。
- 涉及并发会话尚未推送至 `origin/main` 的共享宿主文件（如 `FPSGAMECharacterFiring.cpp`、`FPSPlayerBodyGunEffects.cpp`、`FPSPlayerBodyEquipment.cpp`、`FPSPlayerBodyWeaponAssembly.cpp`、`LongGunAudio.cpp`、`ColdSteelPlayerHitValidation.cpp`、`ColdSteelPlayerHitSettlement.cpp`、`WeaponOwnershipPreloadSubsystem.cpp` 等），均以精确范围补丁保存在 [`Integration/`](Integration/order.json) 下，不夹带任何并发会话未发布代码；本机活动工程已全部编译落盘（`FPSGAMEEditor Win64 Development` `BUILD_EXIT=0 / STALE=0`），无需重放。
- 全部 4K PBR `.blend` 母本、贴图、FBX、`.uasset` 包与改前无损 `Backup_BeforeReplace/` 均留在本机 `F:/FPSGAMEData/`，未纳入公开源码仓库。

## 退役归档与验证边界

- [retired-summary.json](retired-summary.json) 对应本机逐文件 SHA-256 恢复清单 `F:/FPSGAMEData/ArtProduction/WeaponUpgradesCloseout_20261221/retired.json`。
- 共将 **`2,201` 份 / `5,534.31 MiB`** 一次性 `Work/` 探针与日志、8 套已退役 `Stage/` 宿主副本、中间概念/旧版 `Concept_R1/R2` & `Model_R1`、`.blend1` 自动备份、`__pycache__` 及 14 组检测截图/审片图同盘移入 `D:/FPS3D/FPSGAME/trash/WeaponUpgradesCloseout_20261221`（`1,624` 份 / `3,793.11 MiB`）与 `F:/FPSGAMEData/trash/WeaponUpgradesCloseout_20261221`（`577` 份 / `1,741.20 MiB`），同盘隔离释放量计为 `0`；5 份验证/导入 JSON 回执已先保留至对应 `ArtProduction/<Task>/Game_R3/`，其他并发会话的 `PanoramicRedDot_20261220/S12K_Game_R3` 与全部改前 `Backup_BeforeReplace/` 完好保留。
- 本次交接已完成 `FPSGAMEEditor Win64 Development` 编译（`BUILD_EXIT=0 / STALE=0`）与独立新进程 UE 5.8 `-NullRHI` 冷重载资产复核（`SM=237 / SK=3 / MAT=50 / TEX=78 / AlwaysCook缺漏=0 / P0异常=0`），未启动交互式 UE Editor 或 PIE 联机实测（`runtime_tested=false`），未生成独立 EXE 或 NAS 快照。
