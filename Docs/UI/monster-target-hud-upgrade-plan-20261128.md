# 怪物生命、韧性、单行横向避让状态带与准星预瞄升级方案（2026-11-28）

## 1. 背景与目标

现行顶部怪物目标栏（`Docs/UI/target-bar-compact-plan-20261007.md`）采用 `8px` 生命细条、`6px` 韧性细条与纯色块三列文字状态卡，存在以下痛点：
1. 战斗中血条/韧性条过细、无受击残影与刻度，缺少打击反馈与厚重感；
2. 普通怪「向右蓄满触发硬直（`Legacy`）」与精英/领主「向下削空破韧（`Guarded`）」同色同标签，且 `Broken` 阶段 `DisplayToughness()` 返回 `0`，破韧爆发窗与回韧阶段难以瞬判；
3. 附加伤害动态撑高 20px，导致卡片高度在战斗中上下跳动；
4. 目标无位阶徽标（精英/领主/首领）与敌我色系分流（城墙/铁匠/坐骑沿用红色生命条）；
5. 状态栏仅靠 3px 竖条+长文本三列排布，易省略截断且多状态向下换行挤压准星主视角；
6. 仅受击后才显条，开火前无法通过准星预判怪物位阶、等级、血量尺度与韧性型态。

本次升级严格遵守冷钢 UI 规范、纯 UE5 Slate 原生绘制（零新增贴图/二进制资产）、D/F 双盘边界与 `< 800` 行单文件上限，落地经用户确认的 **v2 定稿方案**。

## 2. 核心设计规范（用户已拍板）

### 2.1 主卡尺寸、加粗槽体与特效
- **定宽主卡（绝不随状态增减跳宽）**：普通/精英/领主/友方恒定 `440px`（窄视口夹紧至 `ViewWidth - 24px`），首领（`EMonsterRank::Boss`）扩展至 `476px` 并在顶缘加绘中央亮金细线与加粗淡金四角弧线。
- **加粗微雕立体槽体**：
  - 生命条：**`14px`**（首领 **`16px`**）；
  - 韧性/硬直条：**`10px`**（首领 **`11px`**）；
  - 槽体层次：深凹底槽 + 内边框阴影 + 延迟追赶残影（`0.22s` 停顿 + `0.38s` 三次缓出，血条普通暖红/暴击赤金、削韧淡紫）+ 主渐变填充 + 上沿微雕高光带 + 底缘压暗 + 右端锋线辉光 + 受击瞬闪（`0.16s`）。
- **自适应血量刻度**：`≤1000` 每 `100`、`≤3000` 每 `250`、`≤8000` 每 `500`、`>8000` 每 `1000`，每逢第 5 格绘制主刻度线（零手动配置）。
- **低血斩杀提醒**：敌方非预瞄目标血量 `≤ 25%` 时，生命槽边框叠加柔和呼吸红光与危险红数值。
- **暴击与附加伤害内联**：取消原动态撑高的 20px 拆分行，改为顶行右侧单行内联呈现（如 `✦ 暴击 -215 (物145·魔70)` / `-145 (物98·魔47)`），面板高度零抖动。

### 2.2 韧性四态语义与敌我/位阶分流
- **韧性四态**：
  - `Legacy`（普通怪）：标签 **`硬直`**，银紫渐变向右蓄满；
  - `Guarded`（精英以上）：标签 **`韧性`**，冷紫渐变向左消耗 + 淡紫削韧残影；
  - `Broken`（破韧爆发窗）：标签 **`破韧`**（亮金），按 `Remaining / PhaseDuration` 绘制琥珀亮金填充 + 流动斜纹脉冲光效 + 右侧 `易伤 · X.Xs`；
  - `Recovering`（回韧阶段）：标签 **`回韧`**（冷银），冷银渐变回填 + 横扫高光 + 右侧 `恢复 · X.Xs`。
- **位阶与敌我色系**：
  - 精英 `精英`（暗金边）、领主 `✦ 领主`（暖金边）、首领 `✦ 首领`（赤金边 + `476px` 主卡 + `16/11px` 槽体）；
  - 友方（村庄城墙/城门/村民/马匹）采用 `友方` 青绿徽标、`ColdSteelUI::Success` 青绿渐变血条与青绿四角弧线，城防设施标签显示 `耐久`。

### 2.3 方案 B 独立单行状态带 · 四级横向延展与智能避让
- **绝对锁高**：状态带独立置于主卡正下方 **`4px`**，高度永久锁死单行 **`24px`**，**绝不换行、绝不下压遮挡玩家中央准星**。
- **动态安全走廊**：依据 `FColdSteelHUDLayout` 实时避让左侧 `UStatusEffectsHUD` 与右侧世界时钟/事件时间轴（`1920×1080` 上限 `680px`，`1440×900` 约 `620–633px`，`1280×720` 约 `560px`，事件详情展开时同步收缩避让）。
- **直接复用 116 种代码矢量图标**：通过 `ColdSteelUI::PaintStatusEffectIcon` 原生绘制 `14px` 矢量图标，辅以底部 `2.5px` 60fps 实时倒计时细条。
- **战斗优先级排序**：`P0 强控（冰冻/眩晕/击倒/恐惧/束缚/破韧） > P1 易伤/破甲/标记 > P2 高层 DOT > P3 常规减益 > P4 增益/护壁`。
- **四级自动避让**：
  - **Level 0（1–3 状态）**：全员方案 B 完整带字药丸（图标 + 名称 + 层数 + 秒数 + 进度条），居中收在主卡宽内；
  - **Level 1（4–5 状态）**：主卡保持定宽不动，状态带向左右对称外扩至安全上限内，全员保留汉字名称；
  - **Level 2（超宽混合折叠）**：超出安全上限时自动保留前排最高优先级 `K` 项完整带字，其余同行折叠为方案 A 紧凑药丸（图标 + 秒数 + 层数 + 进度条）；
  - **Level 3（窄窗/极端数量兜底）**：仍超出安全上限时保留核心前排 + 紧凑图标 + 末尾单个 `+N` 兜底药丸。

### 2.4 P2 准星预瞄显条
- 复用 20 Hz `RefreshHUDTargetDisplay()`，在非菜单/非光标态执行单次轻量 `RangedAttackQuery::LineTraceSingle(ECC_Visibility)`（腰射 `35m` / 开镜 `65m`），命中存活敌对怪物（带 `UMonsterCombatComponent` 且非友方）即记录预瞄目标与距离；
- 视觉区分：柔和冷钢底（84% 基底透明）、淡蓝灰角线与右上 `◎ 预瞄 · XXm` 标，展示位阶/等级/生命刻度/韧性型态与既有状态；移开准星 `0.08s` 防抖后 `0.17s` 速退（总 `0.25s`）；
- 开火命中瞬间同坐标无缝转正为 100% 交战锁定态，零布局跳动；若当前锁定目标已击杀或进入淡出尾段，瞄准新怪物可立即切换预瞄。

## 3. 代码改动清单

| 文件 | 改动说明 |
|---|---|
| `Source/FPSGAME/Monsters/MonsterHitFeedback.h` | 新增 `ToughnessPhaseDuration`、`bFriendly`、`bAimPreview`、`DistanceMeters` 字段 |
| `Source/FPSGAME/Monsters/MonsterCombatComponent.h` | 新增 `ToughnessPhaseDuration()` 1 行内联只读访问器 |
| `Source/FPSGAME/FPSGAMECharacterCombatFeedback.cpp` | 同步填充 `ToughnessPhaseDuration` |
| `Source/FPSGAME/UI/ColdSteelHUDWidget.h` | 扩展目标展示/双残影/闪击/位阶/P2 预瞄成员（非反射成员追加，保偏移稳定），声明 `PaintTargetHUD` |
| `Source/FPSGAME/UI/ColdSteelHUDMeters.cpp` | 接入生命/韧性双 `FColdSteelGhostTransition`、首击预设残影起点、破韧切换与受击瞬闪时钟 |
| `Source/FPSGAME/UI/ColdSteelHUDNavigation.cpp` | 接入 `RefreshHUDTargetDisplay` 的 20Hz P2 准星预瞄采样、位阶缓存、全量状态优先级排序及 `ReadHUDTarget` 优先级仲裁 |
| `Source/FPSGAME/UI/ColdSteelHUDTargetBar.cpp`（新建） | 独立承载升级版目标主卡、微雕加粗槽体、韧性四态光效与暴击内联拆分绘制 |
| `Source/FPSGAME/UI/ColdSteelHUDTargetRibbon.cpp`（新建） | 独立承载单行锁高 24px 的四级横向避让状态带与 116 种代码矢量图标绘制 |
| `Source/FPSGAME/UI/ColdSteelCrosshair.cpp` | 移除旧 140 行内联绘制块，委托 `PaintTargetHUD(...)` |

## 4. 视觉预览归档
- 静态对比图 v2：`F:/FPSGAMEData/ArtReviews/MonsterTargetHUD/Preview20261128/monster-target-hud-preview-v2.png`
- 交互模拟器 v2：见会话 Artifact `monster-target-hud-preview.html`

## 5. 编译与链接回执（2026-11-28）
- 构建日志：`Saved/BuildEditor/monster-target-hud-20261128.log`
- 本功能 6 个 `.cpp` 全部独立编译通过（`0 error / 0 warning`）：
  - `ColdSteelHUDTargetBar.cpp.obj`（`2026-11-28 16:19:19`）
  - `ColdSteelHUDTargetRibbon.cpp.obj`（`2026-11-28 16:19:20`）
  - `ColdSteelCrosshair.cpp.obj`（`2026-11-28 16:28:44`）
  - `ColdSteelHUDMeters.cpp.obj`（`2026-11-28 16:28:49`）
  - `ColdSteelHUDNavigation.cpp.obj`（`2026-11-28 16:28:51`）
  - `FPSGAMECharacterCombatFeedback.cpp.obj`（`2026-11-28 16:29:46`）
- 最终 DLL 链接与复核：同期外部文件 `OffhandShieldComponent.cpp` 于 `16:32:34` 修复并完成链接，`Binaries/Win64/UnrealEditor-FPSGAME.dll` 更新于 `2026-11-28 16:33:10`（`59,709,440 bytes`）；全部 9 个改动源文件及 6 个 `.obj` 均早于最新 DLL，随后复检 `FPSGAMEEditor Win64 Development` 输出 `Target is up to date / Result: Succeeded`（`0 error`）；未启动 UE / 未实机 PIE 试玩（`runtime_tested = false`）。
