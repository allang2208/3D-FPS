# 火龙卷（`fireTornado`）设计与交付记录

- **功能标识**：`FireTornado20261128`（当前：`R2` 写实烈焰龙卷升级）
- **技能定位**：火焰分支 II 阶中级主动攻击魔法，位于技能树火焰主干 `fireball (Col 0)` 与 `meteor (Col 2)` 之间（`fire` 分支 `lanes: 2`，`flameArmor` 位于 `Lane 1, Col 1`，`meteor` 前置为 `fireball Lv7` + `anyOf [fireTornado, flameArmor] Lv6`）；同步排在 `SkillCatalog` 与技能页火球之后、陨星之前。
- **构建与验证状态**：
  - `FPSGAMEEditor Win64 Development` 编译链接通过（R2+专精全量构建 `561/561`，`0 error`，退出码 `0`，日志见 `Saved/BuildEditor/fire-tornado-spec-20261128.log`）。
  - **R2 写实烈焰龙卷与指示器修正已落地**（2026-11-28，全部 14 项资产无头编译保存，回执见 `F:/FPSGAMEData/ArtProduction/FireTornado20261128/R2/vfx-import-receipt.json`）：
    - 修正地面通道指示器 `M_FireTornadoAimCorridor` 箭头方向朝前（`along + abs(lat) * 0.68`）并加强亮度可读性；
    - 重制三层螺旋褶皱+贴地吸卷裙边火柱 `SM_FireTornadoFunnel`（`6896` 三角面）与外围热浪折射罩 `SM_FireTornadoHeatHaze`（`1008` 三角面）；
    - `M_FireTornadoFunnel` 升级为 `BLEND_ALPHA_COMPOSITE` + 顶点 WPO 螺旋翻涌 + 龙息 R6 / 陨星 V6 深红→烈橙红→暖金核心色板 + 暗焦烟边缘 + 唯一 `EyeAdaptationInverse`；新增 `M_FireTornadoHeatHaze` 折射热浪；
    - 粒子材质切换复用 Mantaflow 64 帧燃烧图集（`T_MeteorWakeFields` / `T_MeteorImpactFields`）构建 `M_FireTornadoFlame`、`M_FireTornadoBurstFlame` 与带底部火光反照的 Substrate 体积受光深炭黑烟 `M_FireTornadoSmoke`（零新增重型贴图）；
    - `NS_FireTornadoColumn` 升级为 6 层半径自适应发射器（`IncandescentCore` / `MantaflowFlameBody` / `GroundSuctionCollar` / `OuterFlameWhips` / `EmberStorm` / `CrownSootPlume`），升级 `NS_FireTornadoGather`（3 层），新增起手爆燃 `NS_FireTornadoLaunchBurst`（4 层一次性）；
    - C++ 运行时接入热浪罩、起手爆燃、流明校准动态火光（起手 `7500 lm` 衰减至 `2800~5200 lm` 无阴影脉动火光）、有界 6 槽冷却熔岩裂纹焦痕拖尾、`0.85s` 消散尾段、`UThermalTargetSubsystem::RegisterFire`、`UGrassDeformSubsystem` 及遵循 `fps.Camera.Shake` 的近距离轻微镜头热浪震感。
  - **R2 未启动 UE 编辑器、未执行 PIE 实机试玩或截图验收**（待用户重新打开编辑器实机查看）。
  - **定制音频已落地**：通过 Colab L4 生成候选并按用户选型完成频段互补混音（`Cast`：`s403`；`Loop`：`s501` 低频旋风 + `s502` 高频烈焰噼啪 + 0.75s 恒功率无缝循环；`End`：`s301` 气柱坍缩 + `s603` 余烬尾声）与 `48 kHz / 24-bit` 单声道空间母带化，已无头导入 `/Game/Skills/FireTornado20261128/Audio/`（`S_FireTornado_{Cast,Loop,End}`、`ATT_FireTornado`、`CON_FireTornado`，回执见 `F:/FPSGAMEData/ArtProduction/FireTornado20261128/R1/audio_import_receipt.json`）。

## 1. 数值公式与关键成长表（Lv1 → Lv20）

令 $K = L - 1$，$g = K / 19$：

| 项目 | 公式 | Lv1（MAtk=50） | Lv10（MAtk=50） | Lv20（MAtk=50） |
|---|---|---:|---:|---:|
| 单跳基础魔法伤害 | $\lfloor (18 + 2.5K) + \text{MAtk}\times(3.2 + 0.16K)\rfloor$ | 178（3 跳约 534） | 272（4 跳约 1088） | 377（5 跳约 1885） |
| 龙卷风半径（视觉 1:1 联动） | $\text{Lerp}(160, 320, g)\text{ cm}$ | 1.60 m | 2.36 m | 3.20 m |
| 龙卷风高度（视觉 1:1 联动） | $\text{Lerp}(420, 780, g)\text{ cm}$ | 4.20 m | 5.91 m | 7.80 m |
| 直线前进距离 | $\text{Lerp}(1200, 2400, g)\text{ cm}$ | 12.0 m | 17.7 m | 24.0 m |
| 推进速度 / 持续时间 | 固定 `4.0 m/s`；$D / 400$ | 3.0 s | 4.4 s | 6.0 s |
| 伤害间隔 | 固定 `0.4 s` | 0.4 s | 0.4 s | 0.4 s |
| 基础魔法消耗 | $75 + \lfloor 45g\rfloor$ | 75 MP | 96 MP | 120 MP |
| 基础释放后冷却 | $20 - \lfloor 4g\rfloor$ | 20 s | 19 s | 16 s |
| 每跳灼烧 | 基础 `0` 层（专精 `炽焰叠灼` 解锁 `1→3` 层；`烈火延燃` 延长至 `4.0 s / 0.50×`） | 专精解锁 | 专精解锁 | 专精解锁 |
| 风压减速 | 基础 `0%`（专精 `热浪阻滞` 解锁 `12%→48%` / `1.2 s`，全怪有效） | 专精解锁 | 专精解锁 | 专精解锁 |
| 向心牵引 | 基础 `0 cm`（专精 `风暴聚引` 解锁 `55→165 cm`，核心 `+20%`；**普通怪物及破韧怪物均生效**） | 专精解锁 | 专精解锁 | 专精解锁 |
| 终点爆燃 | 专精 `终点爆燃` 解锁（`140%/220%/300%` 单跳伤害、`1.25×` 半径）；`爆炎震荡` 增幅至 `1.75×` 并附加 `0.6/1.2 s` 眩晕与 `180/320` 削韧 | 专精解锁 | 专精解锁 | 专精解锁 |
| 场上上限 / 悬停时长 | `maxActive=3` / `hoverDuration=30 s` | 3 道 / 30 s | 3 道 / 30 s | 3 道 / 30 s |
| 修炼经验 | 升级 `100 × L`；每跳命中 `+2`、直杀 `+10`、多目标 `+8`、多杀 `+10` | — | — | — |

## 1.5 专精树路线与 UI 提示（`skill-tree.json:specializations.fireTornado`）

- **点数规则**：每升 `1` 级获得 `1` 点专精点（满级 `20` 点），总点池 `27` 点，全部 7 个节点 `implemented: true`：
  - **灼烧线**：`炽焰叠灼`（3 级×1 点，Lv1 起，每跳 `+1` 层灼烧 `2.5 s / 0.30×`）→ `烈火延燃`（2 级×2 点，需炽焰叠灼 2 级，每级 `+0.75 s / +0.10×`）。
  - **风压线**：`热浪阻滞`（4 级×1 点，Lv1 起，每级 `+12%` 减速 `1.2 s`）→ `风暴聚引`（3 级×2 点，需热浪阻滞 2 级，每级 `+0.55 m` 向心牵引，调用 `ReceiveFormationPull`，对**普通怪物及破韧状态怪物**均生效）。
  - **终爆线**：`终点爆燃`（3 级×1 点，Lv1 起，抵达终点或撞墙/冰墙消散时爆炸，半径 `1.25×`、伤害 `140%/220%/300%` 单跳）→ `爆炎震荡`（2 级×2 点，需终点爆燃 2 级，半径再 `+20%/+40%`，附加 `0.6/1.2 s` 眩晕与 `180/320` 削韧）。
  - **核心（Lv13 起）**：`炼狱焚爆`（1 级×3 点，需第二层任一 1 级且累计投入 `10` 点）— 自动激活终点爆燃（最低 `140%`）并引爆爆区内敌人的当前灼烧层数（每层 `+0.55×` 魔攻，封顶 `12` 层，不清除原灼烧）；同时龙卷风移速 `−15%`、聚引距离再 `+20%`。
- **金色高亮闪动卡片提示（全局专精通用）**：`ColdSteelSkillTreeDetail.cpp` 在技能已习得且存在可用专精点时将「打开 XX 专精」入口渲染为冷钢淡金呼吸闪动卡片（动态金边、暗金玻璃底、亮金点数徽章与「可分配」标签），同步在 `SColdSteelSkillTreeCanvas.cpp` 为主技能树有可用专精点的卡片叠加淡金呼吸外光晕，并补齐 `BuildSpecPreview()` 火龙卷专精前后对比表。
- **7 枚冷钢精绘专精图标**：落盘于 `Content/ColdSteelData/Skills/Specs/fire_tornado_{cinder_stack,searing_heat,heat_drag,vortex_pull,end_blast,blast_shock,inferno_core}.png`（核心 `infernoCore` 附淡金内框，总览见 `F:/FPSGAMEData/ArtReviews/FireSpecs20261128/R1/spec_icons_contact_sheet.png`），已接入专精画布与右侧详情面板。

## 2. 机制规则与联机闭环

- **施法前提**：仅当前装备法杖可施放（`requiresStaff: true`）；未发射前切离法杖、取消、死亡或满 `30 s` 悬停自动全额退还魔力并清除预留冷却。
- **积蓄与通道预览**：首次按绑定键在杖尖凝聚悬浮旋转火涡（独立于手部，冷却暂停）；凝聚后长按快捷键或持法杖左键显示世界空间贴地走廊预览（`M_FireTornadoAimCorridor`，按墙体/冰墙/断崖实时截断），松手释放；短按则直接沿当前朝向发射。
- **运动与碰撞**：沿直线贴地爬坡前进，实墙、`AFPSIceWall`（撞击结算一次伤害后消散）或陡崖停止消散；开放栏杆通过 `MagicOcclusion::IsOpenBarrier` 不阻挡。伤害每 `0.4 s` 对圆柱内无实墙遮挡敌人独立结算，同步触发玻璃破碎、随机暴击、火系附魔词条与仅针对普通/微弱怪的柔和向心牵引。
- **存档与联机**：`SkillProgressVersion` 升至 `35`（向后兼容旧档迁移）；完整接入 Phase 0/1/2/3 服务端权威 RPC、`PendingFireTornadoStats`、服务端 35 s 超时看门狗、换图/断线清理与 DedicatedServer 安全路径。

## 3. D / F 双盘落盘清单

| 类别 | 路径 |
|---|---|
| 配置与 Cook | `Content/ColdSteelData/skills.json`、`Content/ColdSteelData/skill-tree.json`、`Config/DefaultGame.ini` |
| 可编辑制作源（D 盘） | `SourceAssets/FireTornado20261128/Icons/{fire_tornado_raw.png, make_fire_tornado_icon.py, fire_tornado_cold_steel.png}`、`SourceAssets/FireTornado20261128/Meshes/{make_tornado_funnel_mesh.py, SM_FireTornadoFunnel.obj, SM_FireTornadoHeatHaze.obj}` |
| UE 资产脚本（D 盘） | `Tools/Skills/author_fire_tornado_assets.py`、`Tools/Skills/run_author_fire_tornado_assets.ps1` |
| 核心新增 C++（D 盘） | `Source/FPSGAME/Skills/{FireTornadoTypes.h, FireTornadoDamage.h, FireTornadoAssets.h, FireTornadoPath.h/.cpp, FPSFireTornado.h/.cpp, FPSFireTornadoComponent.h/.cpp, ColdSteelFireTornadoModel.cpp}` |
| 正式 UE 资产（F 盘 Content 映射） | `/Game/ColdSteelData/Skills/fire_tornado_cold_steel` + `Content/ColdSteelData/Skills/fire_tornado_cold_steel.png`；`/Game/Skills/FireTornado20261128/{SM_FireTornadoFunnel, SM_FireTornadoHeatHaze, M_FireTornadoFunnel, M_FireTornadoHeatHaze, M_FireTornadoEmber, M_FireTornadoFlame, M_FireTornadoBurstFlame, M_FireTornadoSmoke, M_FireTornadoAimCorridor, M_FireTornadoScorch, NS_FireTornadoGather, NS_FireTornadoColumn, NS_FireTornadoLaunchBurst}` |
| 资产回执（F 盘） | `F:/FPSGAMEData/ArtProduction/FireTornado20261128/R2/vfx-import-receipt.json`（14 包 SHA-256，替代 R1 10 包）、`R1/audio_import_receipt.json`（5 包音频 SHA-256） |
| 定制音频落盘（D/F 盘） | 候选/混音脚本/母带（D 盘）：`SourceAssets/FireTornado20261128/AudioR1/{Cast*,Loop*,End*,mix_fire_tornado_layers.py,Mixed,Masters}`；正式 UE 包（F 盘）：`/Game/Skills/FireTornado20261128/Audio/{S_FireTornado_Cast, S_FireTornado_Loop, S_FireTornado_End, ATT_FireTornado, CON_FireTornado}` |
| 编译日志 | `Saved/BuildEditor/fire-tornado-20261128.log`、`Saved/BuildEditor/fire-tornado-r2-20261128-retry.log`、`Saved/BuildEditor/fire-tornado-spec-20261128.log` |
