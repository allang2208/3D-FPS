# 左下角玩家状态栏、灵魂栏与底部资源条微雕升级方案（2026-11-28）

## 1. 背景与目标

对照已落地的怪物顶部目标栏冷钢微雕方案（`Docs/UI/monster-target-hud-upgrade-plan-20261128.md`），现行左下角玩家状态栏（`ColdSteelTopVitals.cpp`、`ColdSteelResourceMeter.cpp`、`ColdSteelSoulCounter.cpp`）及底部共享资源条存在以下视觉与信息层级断层：
1. 生命/魔法槽体仍为平涂双色渐变，缺少凹槽顶影、上沿高光、底缘压暗、右端锋线与受击瞬闪，视觉份量反而不及怪物血条；
2. 刻度线硬编码为 `100.f / MaxPoints`，后期高血高蓝时密集如栅栏；
3. 护盾叠层直接从左覆盖整个生命条高度，遮挡真实红血颜色；施法蓝耗预演缺少「蓝量不足转红警」反馈；
4. 左侧等级框（`64×56px`）上下留白孤立，缺少当前等级经验进度与未分配属性点提示；
5. 生存三项为 `6px` 细线且主卡写死 `184px` 高度（无警告时底端空洞、触发警告时向上挤压血蓝），「饥饿度/缺水度」数值 100=满存在语义歧义；
6. 灵魂栏宽 `360px` 与下方 `440px` 主卡形成半截锯齿错台，缺少冷钢淡金角线与顶缘微金线。

本次升级继续遵守 **2026-11-22 生存栏常驻不折叠规则**、纯 UE5 Slate 原生绘制（零新增贴图/二进制资产）、`20 / 16 / 14 / 12 / 11px` 正式字号档与 `RunTopVitalsAudit()` 全部 6 项断言兼容。

## 2. 用户已拍板的核心规格

### 2.1 共享资源槽体微雕升级（`ColdSteelResourceMeter`）
- **微雕层次**：`1px` 利落外框 + `#101113` 深凹槽 + 顶缘内阴影 + 延迟追赶残影（生命暖红、魔法/体力暖金，`0.22s` 停顿 + `0.38s` 三次缓出）+ 主渐变填充 + 上沿 `42%` 高光带 + 底缘 `28%` 压暗 + 右端 `3px` 锋线辉光 + `0.16s` 掉血/耗蓝瞬闪；
- **自适应刻度**：`≤1000` 每 `100`、`≤3000` 每 `250`、`≤8000` 每 `500`、`>8000` 每 `1000`，逢 5 主刻度加亮；
- **非遮挡冰晶护盾**：有护盾时于生命槽上沿绘制 `3.5–4px` 亮冰晶独立细条 + 冰蓝发光边框，完全不遮挡下方红色生命本体；
- **施法预演双态**：法力充足时在填充末端绘制暖金脉冲预扣段；法力不足时向右侧投影脉冲红警段并联动红边；
- **低值呼吸脉冲**：玩家生命 `≤25%` 或生存项归零时叠加呼吸外光晕与警告色边。

### 2.2 左下角玩家状态卡（`ColdSteelTopVitals.cpp`）
- **定宽动态高度**：保持 `440px` 宽；常规无警告状态由死高 `184px` 收紧至 **`162px`**（消除底端黑空洞），触发脱水/饥饿/SAN 危急时平滑扩至 **`194px`** 在底部展开圆角危机横幅（绝不挤压上方生命/魔法区）；顶缘绘制淡金中央细线。
- **满高精雕等级徽章（`70×82px`）**：含 `LV` 标、`20px` 粗体等级数、内嵌 **`4px` 微雕金色经验条**与 `11px` 经验百分比；存在未分配属性点（`AttributePoints > 0`）时右上角亮起 `+N` 暗金角标。
- **核心生命 / 魔法**：生命槽 **`15px`**（左侧 `12px` 心形矢量标，有护盾时数值旁显独立青蓝 `+N 盾` 胶囊，保持 `TopHealthValue` 文本与审计完全一致）、魔法槽 **`13px`**（左侧 `12px` 菱晶矢量标，有施法预演时数值旁显暖金/红警胶囊）。
- **生存三项（常驻不折叠）**：文案统一为更直觉的 **`饱腹 / 水分 / SAN`**，槽体由 `6px` 加粗至 **`8px`**，各自前置 `12px` 代码矢量小图标（餐叉/麦穗、水滴、眼瞳）。

### 2.3 灵魂栏方案 A（`ColdSteelSoulCounter.h/.cpp` + `ColdSteelSoulHUD.cpp`）
- 左下角 HUD 启用紧凑模式（`SetCompactHUDMode(true)`）：**`204×34px`** 精致灵焰挂条左对齐悬于主卡正上方 `6px`（彻底消除旧 `360px` 错台与 `40px` 空白占位），补齐冷钢淡金四角短弧线与顶缘微金线；`+ / − 灵魂` 变动飘字于右侧独立横飞，上方拾取流水自动顺滑下移释放左下视野；背包内 `SoulWallet` 维持全宽形态不变。

### 2.4 底部联动微调（`ColdSteelStaminaHUD.cpp` + `ColdSteelExpHUD.cpp`）
- **中下体力 / 坐骑体力**：玩家体力槽 **`9px → 11px`**、坐骑体力槽 **`9px → 10px`**，自动继承共享微雕槽体高光、锋线与耗体残影；
- **贴底全宽经验条**：升级为纯 Slate 自绘 **`6px` 暗金微雕渐变 + 10% 细刻度 + 推进锋线辉光**，与等级徽章内经验条同源同步。

## 3. 代码改动清单

| 文件 | 改动说明 |
|---|---|
| `Source/FPSGAME/UI/ColdSteelMeterPresentation.h` | 扩展 `PaintResourceMeter` 可选参数（`FlashAlpha`、`bPulseBorder`、`bMajorTicks`），保持外部调用 100% 兼容 |
| `Source/FPSGAME/UI/ColdSteelResourceMeter.cpp` | 升级微雕立体槽体、自适应主/副刻度、非遮挡冰晶护盾、施法不足红警、受击/耗蓝瞬闪与体力残影 |
| `Source/FPSGAME/UI/ColdSteelVitalsSlate.h`（新建） | 纯 Slate 轻量绘制组件：`SColdSteelVitalsGlyph`（5 种 12px 矢量标）、`SColdSteelMicroExpBar`（等级徽章微经验条与贴底 6px 经验条） |
| `Source/FPSGAME/UI/ColdSteelHUDWidget.h` | 追加非侵入瞬态指针与动态高度/缓存成员（追加于类尾，保持反射偏移不变） |
| `Source/FPSGAME/UI/ColdSteelTopVitals.cpp` | 接入 `15/13/8px` 微雕槽、满高精雕等级徽章（含经验进度与 `+N` 属性点角标）、`饱腹/水分/SAN` 图标文案、护盾/耗蓝独立胶囊与动态危机横幅 |
| `Source/FPSGAME/UI/ColdSteelSoulCounter.h/.cpp` & `ColdSteelSoulHUD.cpp` | 接入方案 A 紧凑 `204×34px` 灵焰挂条、自绘四角淡金弧线、顶缘微金线与右侧飘字 |
| `Source/FPSGAME/UI/ColdSteelStaminaHUD.cpp` | 体力条 `9→11px`、坐骑体力 `9→10px` |
| `Source/FPSGAME/UI/ColdSteelExpHUD.cpp` | 贴底 `6px` 经验条升级为微雕暗金渐变 + 10% 细刻度 + 锋线辉光，同步驱动等级徽章经验进度 |

## 4. 视觉预览归档
- 高清对比图：`F:/FPSGAMEData/ArtReviews/BottomLeftVitals/Preview20261128/bottom-left-vitals-preview.png`
- 交互模拟器：见会话 Artifact `bottom-left-vitals-preview.html`

## 5. 编译与链接回执（2026-11-28）
- 构建目标：`FPSGAMEEditor Win64 Development`（`0 error`，日志 `Saved/BuildEditor/bottom-left-vitals-final-20261128.log`、`Saved/BuildEditor/vitals-attr-pulse-fix-20261128.log`）
- 正式 DLL：`Binaries/Win64/UnrealEditor-FPSGAME.dll`（`60,010,496 bytes`，更新于 `2026-11-28 19:19:32`）
- 修复回执：`ColdSteelHUDNavigation.cpp` 内 `DrawHollowGlow` 由 `FSlateDrawElement::MakeBox(..., FLinearColor::White)` 改为纯空心抗锯齿圆角描边 `FSlateDrawElement::MakeLines`（彻底消除 `TopLevelSurface` 与 `+N` 胶囊内部被白底覆盖的问题），`ColdSteelHUDNavigation.cpp.obj`（`19:17:17`）零错编出并已完整编入最新 DLL；未启动 UE / 未实机 PIE 试玩（`runtime_tested = false`）。
