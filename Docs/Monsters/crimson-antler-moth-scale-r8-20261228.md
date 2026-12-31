# 赤角飞蛾 · R8 3 倍体型缩放与 2 倍贴地飞行高度重构

[制作与构建回执](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/ScaleR8_20261228/r8.json) · [修改前备份清单](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/ScaleR8_20261228/Before/manifest.json) · [R7 战斗系统加固](crimson-antler-moth-combat-r7-20261227.md)

适用于 `ACrimsonAntlerMoth`。保持 `/Game/Monsters/CrimsonAntlerMoth/` 全部 29 份正式资产（`SK_CrimsonAntlerMoth`、3-LOD `DA_Moth_LOD`、17 体 `PhysicsAsset` 及 R4/R5/R6 全部 13 条 60 fps 动作）原样不变，采用运行时 `BodyScale = 3.0` + 统一动作时钟 + 状态感知浮空抬升方案完成全链路同步调整。

## 核心改动对照（1× R7 → 3× R8）

| 维度 | R7 原版（1×） | R8 巨型版（3×） |
|---|---|---|
| 体型尺寸（L × W × H） | `72.3 × 190.1 × 117.1 cm` | **`217.0 × 570.3 × 351.4 cm`**（`Mesh RelativeScale3D = 3.0`，`BoundsScale = 1.35`） |
| 根胶囊与导航规格 | `38 × 88 cm` | 物理胶囊 **`62 × 148 cm`**，经 `ConfigureWideBodyStairs(62, 204)` 显式绑定 `HandBrain` 导航 |
| 贴地飞行净空 | Idle `1.9..22.4 cm` / FlyForward `11.9..27.2 cm` | 3× 基础净空叠加上空 **`+60 cm`** 世界抬升（`AirborneHoverLiftMeshCm = 20 cm`）→ FlyForward 净空 **`95.7..141.6 cm`**（均 `118.5 cm`，为 3× 基准的 **2.02×**），Idle 净空 **`65.7..127.2 cm`** |
| 落地与俯冲衔接 | 静态 `RelativeZ = -31.9 cm` | `MeshBaseRelativeZ = +24.7 cm`；击倒/倒地/死亡时 `HoverWeight` 顺滑归 `0` 保证 **0 cm 100% 贴地**，起身顺滑抬回；近战撞/扫/扑按招式曲线适度压低对齐玩家胸高 |
| 移动与转向速度 | 巡逻 `195` / 追击 `385 cm/s`，转向 `440°/s` | 巡逻 **`285`** / 追击 **`540 cm/s`**，转向 **`260°/s`**，加减速 `1200 / 1150 cm/s²` |
| 动画节奏与振翅频率 | 巡飞 `1.0×`、招式/倒地/死亡 `1.0×` | 巡飞振翅 **`0.68×`**（`RefFlySpeed = 540 cm/s`，转弯压翼 `±18°`）；攻击/击倒/起身/死亡统一 **`ActionPlayRate = 0.82×`**（剪辑秒单时钟同步动画、突进、命中、波前与特效）；受击/眩晕 `0.85×` |
| 追击停距 / 索敌 / 脱战 | `177.5`（保底 `106`）/ `2100` / `3800 cm` | **`315 cm`**（保底 `168 cm`）/ **`2800 cm`** / **`5200 cm`**，垂直容差 `260 cm`（礼赞 `420 cm`） |
| 赤角重撞（AntlerRam） | 起手 `217.5` / 命中 `172.5` / 突进 `73.6 cm` | 起手 **`450`** / 命中 **`360`** / 突进 **`144 cm`**（`900 cm/s`，`15..240 Hz` 最小余量 `+54.0 cm`） |
| 翼爪横扫（MeleeSweep） | 起手 `262.5` / 命中 `256.5→269.5` / 步进 `18+36.4 cm` | 起手 **`480`** / 命中 **`445→475`** / 步进 **`45+85 cm`**（`±84°`，`15..240 Hz` 最小余量 `+9.24 cm`） |
| 折翼俯冲（Dive） | 起手 `245..430` / 命中 `285` / 突进 `235.2 cm` | 起手 **`440..780`** / 命中 **`460`** / 突进 **`406 cm`**（`1450 cm/s`，`15..240 Hz` 最小余量 `+81.71 cm`，顶棚净空检 `220 cm`） |
| 绯尘翼风（WingGust） | 起手 `340..760` / 波前 `840` / 眠雾 `R=260 cm` | 起手 **`520..1180`** / 波前 **`1320`**（`0.36 s`）/ 眠雾 **`R=420 cm`**（`±46°`） |
| 琥珀催眠礼赞（Lullaby） | 起手 `460..1380` / 波前 `1520` | 起手 **`760..1950`** / 波前 **`2160 cm`**（`0.58 s`，`±38°`） |
| 体积互斥 / 特效 / F6 | 3 珠 `Normal` (`R=44/32`) / F6 `56 cm` | 3 珠 **`Heavy`**（胸 `R=92` + 双翼肩 `R=68@±86`）、3× 骨骼相机护盾（`22→66 / 30→90 cm`）、`MothFilament` 全量按 `BodyScale` 同步放大且剔除距扩至 `14000 cm`、F6 占位 `120 cm` |

## 涉及源码与校验

- 核心源码：`MothStroke.h`、`CrimsonAntlerMoth.{h,cpp}`、`CrimsonAntlerMothAnimInstance.{h,cpp}`、`MothFilament.cpp`、`EntityBodyContact.cpp`、`DevelopmentSpawnComponent.cpp`、`MothCombatR7Checks.inl`、`MothWireAudit.cpp`、`Tools/Monsters/CrimsonAntlerMoth/CombatR7/reach.mjs`。
- 数学复核：`node Tools/Monsters/CrimsonAntlerMoth/CombatR7/reach.mjs` 跑通 14 档帧率（`15..240 Hz`）× 100 相位共 4,200 次采样，`ram +54.0 cm` / `sweep +9.24 cm` / `dive +81.71 cm` 零空挥。
- 原生构建：经 V3.5 队列 `Tools/Build/Build-Editor.ps1` 提交（票号 `0639340651392099157-0d2171bea44e454eba2ede7fa0af5ba8`），`AfterBarrier` 复核复用已实链 152 步批次 `0639340651351438207-db8f357fa8fd46198d41dbc2e1fb4f0d`（`ExitCode=0`，`OriginalLinkedModule=true`，`UnrealEditor-FPSGAME.dll` `2026-12-28 22:48:35`，`98,329,088 B`，全部 10 份 C++ 源 `OUR_STALE_COUNT=0`，`.obj` 均于 `22:42–22:43` 实编入库）。
- **未测试说明**：按用户全局规则未主动启动 UE 编辑器、PIE 或无头运行测试（`runtime_tested=false`），交由用户在游戏中实机体验；未修改 `SK_CrimsonAntlerMoth` 等 F 盘资产包，亦未改动血量/伤害/大体积词条（`LargeBody` 韧性 ×2）等数值平衡，待用户按需确认。

## 恢复说明

对照 [Before/manifest.json](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/ScaleR8_20261228/Before/manifest.json) 逐一恢复上述 11 份文本文件并经 `Tools/Build/Build-Editor.ps1` 重编 `FPSGAMEEditor` 即可无损退回 R7，不涉及资产回滚。
