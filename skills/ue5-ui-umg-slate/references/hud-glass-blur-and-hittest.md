# Cold Steel HUD 毛玻璃模糊分级、命中层隔离与无焦点交互规范

提炼自 `HUDUnificationP0_20261129` 对主屏幕常驻 HUD 视觉统一、GPU 模糊降本及全栏位（事件轴、左上角菜单、右侧导航卡、底部快捷栏、专属 G 槽、左下状态卡）点击/焦点/拖拽回归排查的实测经验，适用于 UE 5.6–5.8 Slate / UMG HUD 开发。

---

## 1. `SBackgroundBlur` / `UBackgroundBlur` 命中层翻转防坑

在 UE 5.8 Slate 中，可见（`Visible`）的 `SBackgroundBlur` 会在绘制阶段递增 `++PostFXLayerId`，并把自身或其子级写入 `FHittestGrid` 的 `LayerId + 1` 层：

- 在 `SVerticalBox` / `SHorizontalBox` 同层布局中，相邻兄弟按钮原本共享同一 `LayerId`；若模糊卡片保留 `Visible`，其 `LayerId + 1` 会压过相邻按钮（尤其是负 Margin 贴合的下拉拉耳或紧邻槽位边缘），导致按钮顶边或整块点击被模糊底板吞掉。
- 在 `SButton` 内部直接嵌 `SBackgroundBlur`（如左上角菜单胶囊）时，若 `SBackgroundBlur` 为 `Visible`，它会在按钮内部抬高命中层级并拦截点击。

**强制规则：**

1. 纯背景装饰的 `UBackgroundBlur` / `SBackgroundBlur` **一律设为 `ESlateVisibility::HitTestInvisible`**（如事件轴 `TrackBlur`/`TimelineShellBlur`、左上角菜单内层 `SBackgroundBlur`、状态/时钟/武器卡底板模糊）。
2. 包裹可交互子槽位的容器模糊（如快捷栏外框模糊）**必须设为 `ESlateVisibility::SelfHitTestInvisible`**，让容器自身不吃点击、槽位子控件正常命中、槽间缝隙透传给玩法视口。
3. 按钮内部所有纯装饰文字、矢量图标、金角画刷与分割线均设为 `HitTestInvisible`，确保指针统一命中 `SButton` / `UButton`。

---

## 2. HUD 透玻视觉与 GPU 模糊分级（`ColdSteelHUDGlass.h`）

主 HUD 采用统一 78% 半透冷钢玻璃语言（`HUDGlassTint`、`HUDGlassBorder`、`HUDChipFill`、`HUDGoldRim`），同时严格控制场景全屏后缓冲回读次数：

1. **大半径降采样核**：UE 5.8 中 `BlurRadius > 9`（工程取 **`BlurRadius = 10`**，`BlurStrength = 5.5`）会触发引擎 **`2×` 降采样 + 5-tap 高斯核**，比小半径全分辨率模糊大幅降低像素着色开销。
2. **两档分级 CVar（`fps.HUD.GlassBlur`，默认 `1`，实时生效）**：
   - `0`：全 HUD 零回读，改用纯半透冷钢底色。
   - `1`（默认）：仅 **5 张主要大卡**（左下状态卡、右上时钟、事件轴、快捷栏、武器弹药栏）启用 `Strength=5.5, Radius=10`；**8 处窄小胶囊/竖卡**（右侧 6 张导航卡、左上菜单、灵魂紧凑条）保持 `Strength = 0` 并切换至 `CompactGlassTint (#12141AD6)`，单帧场景模糊回读由 `13→5` 次、总采样量降约 `80%`。
   - `2`：全量开启（供画质对比或高端机验证）。
3. **无底透明元素与 Alpha 归一化**：
   - 上方 360° 方位罗盘（左右 `15%` 边缘渐隐）与中下体力/坐骑条（`13 px` 深影矢量微标）按用户规范保持**无背景底板**，不叠加多余色块。
   - 自定义 Slate 绘制传入 `FLinearColor` 时必须使用归一化 `0..1` 浮点 Alpha（禁止误传 `150.f` 未除 `255.f` 导致实黑溢出，参见 `ColdSteelAmmoWheel.cpp` 修复）。

---

## 3. `LeftAlt` 光标态焦点窃取、缝隙透传与拖拽样式还原

常驻 HUD 按钮多在 `LeftAlt`（`FInputModeGameAndUI`）下临时点击，存在三类高频回归点：

1. **禁止常驻 HUD 按钮抢占键盘焦点**：
   - 所有可点击 HUD 按钮（事件轴 5 键、右侧 6 张导航卡、左上菜单等）必须禁用焦点：Slate 直接 `.IsFocusable(false)`；UMG `UButton` 在 `RebuildWidget()` 之前用 `PRAGMA_DISABLE_DEPRECATION_WARNINGS / Btn->IsFocusable = false; / PRAGMA_ENABLE_DEPRECATION_WARNINGS` 关掉。否则按下并拖离按钮后会残留键盘焦点，吞掉后续 `WASD`/快捷键并导致悬停卡死。
2. **多按钮外框与子槽位严格区分 `SelfHitTestInvisible` vs `HitTestInvisible`**：
   - 右侧导航列容器、快捷栏外框与专属 G 槽（`RuneBladesSlotSurface`）必须为 `SelfHitTestInvisible`（绝不可误设为 `Visible` 吞掉缝隙点击，也不可误设为 `HitTestInvisible` 导致内部按钮/悬停提示完全失效）；槽间金线菱芯分隔符保持 `HitTestInvisible`。
3. **拖拽高亮恢复必须回写当前设计系统 Token**：
   - `ColdSteelQuickDrag.cpp` 的 `HighlightQuickBar` 在拖拽结束恢复槽位底色与描边时，必须统一引用当前 P0 透玻槽底（`#0E1015D6`）与 `HUDGlassBorder`，禁止硬编码旧版实心不透明画刷导致拖完变黑块。

---

## 4. 离屏真实 Slate 命中与焦点核验模式（仅按需验收时使用）

排查 `FHittestGrid`、模糊层拦截、焦点残留或 `UInvalidationBox` 关抽屉回归时：

- **禁止使用 `-NullRHI` 做命中验收**：`-NullRHI` 会跳过 `FSlateRHIRenderer` 与真实绘制路径，无法复现 `SBackgroundBlur` `++PostFXLayerId` 与 `SInvalidationPanel` 慢路径缓存网格。
- **标准离屏命令**：使用 `-game -RenderOffScreen -SkipStartupMenu` 启动真实 Slate 渲染循环，通过 `FTimerManager` 分步触发目标动作（开/关抽屉、切 `fps.HUD.GlassBlur` 档位、拖拽释放），并在每步用：
  - `FSlateApplication::Get().SetCursorPos(Pt)` + `ReleaseAllPointerCapture()`
  - `FSlateApplication::Get().LocateWindowUnderMouse(Pt, App.GetInteractiveTopLevelWindows(), false, 0)`
  校验 `WidgetPath.GetLastWidget()->GetTypeAsString()`、键盘焦点归属及 `DisplayRoot` 缓存几何有效性。临时探针与日志在核验通过后必须彻底清除，不留在正式源码中。

---

## 5. 源码参考入口（相对 `FPSGAME.uproject`）

- 透玻 Token 与分级 CVar：`Source/FPSGAME/UI/ColdSteelHUDGlass.h`、`ColdSteelUIStyle.h/.cpp`
- 四层隔离与事件轴：`Source/FPSGAME/UI/ColdSteelHUDConstruction.cpp`、`ColdSteelHUDWidget.cpp`、`ColdSteelEventTimeline.cpp`
- 全栏位命中/焦点/拖拽参考：`ColdSteelGameMenuWidget.cpp`、`ColdSteelPanelNavigation.cpp`、`ColdSteelHotbarLayout.cpp`、`ColdSteelQuickDrag.cpp`、`ColdSteelFireballHUD.cpp`、`ColdSteelHUDNavigation.cpp`、`ColdSteelAmmoWheel.cpp`、`ColdSteelStaminaHUD.cpp`
