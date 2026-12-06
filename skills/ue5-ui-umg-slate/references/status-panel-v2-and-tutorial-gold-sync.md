# 角色状态栏 V2、宽幅统一顶部提示栏与教程三层同步金色呼吸框规范

本文沉淀 `CharacterStatusPanelV2_20261206` 与 `NewPlayerTutorial20261204` UI 收敛过程中的可复用工程契约与性能防坑，适用于后续所有冷钢侧抽屉状态页、顶部常驻/教程提示条与教程引导高亮开发。

## 1. 统一宽幅顶部提示栏与抽屉净空避让（`UColdSteelProgressNotification`）

- **禁止另起教程方框**：新手指引与阶段任务提示必须统一合入玩家默认无底板顶部提示栏 `UColdSteelProgressNotification`（不再单独挂载方框 `UColdSteelTutorialBanner`），与正常升级/事件横幅共享完全一致的 `22px`/`18px` 加粗描边阴影字号、语义配色及瞬态让位规则。
- **宽幅延展防挤换行**：默认顶部提示栏最大宽度扩展至 `1480 px`（按视口宽度扣除左上任务栏与顶部罗盘/时钟净空自适应限宽，并移除 `InteractionNotice` 压缩 `SScaleBox`），确保中文长指引控制在 1–2 行舒展排布。
- **开抽屉顶栏防掉中屏**：右侧 HUD 抽屉打开时，只要左侧净宽 `LeftFree ≥ 780 px`（左距自适应 `352–396 px`），顶部提示栏应继续稳居左半区顶部居中，不得在 `1600×900` / `1920×1080` 掉入屏幕中部遮挡主视口。
- **轮询节流与脏检查**：新手提示同步按 `12 Hz` 节流（`BannerPollAccum >= 1/12s`），先比对标题/副文/显隐脏状态再写入 Slate/UMG，教程完成后直接跳过轮询。

## 2. 角色状态栏 V2（`CAPS / [P]`）视觉与结构契约

- **等尺寸 Hero 双徽章**：顶部身份卡右侧「自由属性点」与「LV」两张徽章卡严格统一为 `88×76 px`（随 `PixelScale` 同步缩放），保证视觉重心与顶底边完全齐平；左侧展示角色名、职业及灵魂/激活套装/体征感染/坐骑光环实时胶囊。
- **2×2 微雕核心资源 + 常驻生存三项**：淘汰扁平 `UProgressBar`，统一由 `UColdSteelDetailRow::ConfigureVitalTile` 复用 `UColdSteelResourceMeter` + `SColdSteelVitalsGlyph`（含 `Experience` 四角金星、`HUDGold/HUDGoldDim` 经验条），内联恢复率/百分比；下方常驻 `饱腹 / 水分 / SAN` 3 列薄微雕条。
- **560 px 响应式双栏与 6 类武器动态真值**：抽屉宽度 `≥ 560 px` 切左右双栏（左：基础属性 `2×3` 含 `(+N)` 绿/红标与 `26×26` 暖金 `+` 钮 + 战斗属性 `2×5` 含物/魔防实时减伤%；右：按当前主手武器自动切换枪械/近战/采集工具/弓/法杖/徒手 6 类真实字段 + 恢复与行动明细 + 全真实存档冒险记录），严禁保留空壳 `"—"` 死行或把枪械 0 值展示给近战武器；`< 560 px` 自动纵排。
- **三段式详情浮窗（`384 px`）与教程顶栏净空**：头行整合属性名+大号实时总值+摘要徽标，主体按「数值构成（零值隐藏）→ 实际收益/减伤结论 → 统一中文 `向下取整/四舍五入` 与 `+N%/×` 计算口径」排布；感染或 SAN 归零触发全属性削弱时自动切 `Danger` 珊瑚红边框预警；优先停靠右侧抽屉左外侧，且在加点教程期为顶栏预留 `Layout.TargetTop + 132 px` 净空，悬停顶行也不遮挡教程提示。

## 3. 教程三层同步 sRGB 金色呼吸高亮与零延迟清理

- **严格 sRGB 暗金阶梯**：全部高亮边框与底色必须经 sRGB 转换（`#3A3224 → #A88D56 → #E7C87E`），严禁写入 >1 的线性浮夸黄或荧光刺眼框。
- **共享相位 20 Hz 联动**：在属性加点教程期（`AttributePointsTutorial && AttributePoints > 0`），通过统一时钟相位 `FPlatformTime::Seconds() * 4.5`（20 Hz 节流，非教程或抽屉关闭直接零开销跳过）同步驱动三层呼吸框：① Hero `88×76` 自由属性点徽章 +「基础属性」分区卡片外框（`1.8 px`）与分区胶囊；② 6 项基础属性行边框（`1.25 px`）；③ 6 枚 `26×26` `+` 按钮（`1.6 px`）。非教程期有剩余点数保持静态沉稳暖金。
- **末点同帧清零与导航互斥文案**：分配最后 1 点自由属性时同帧立即调用 `RefreshCharacterSheet()`，零残留清除全部金色呼吸框；右侧竖栏在抽屉打开时自动收起，因此抽屉开启态的教程指引必须统一提示快捷键直切（`[P] / [Caps]`、`[I] / [Tab]`），右侧竖栏金色脉冲仅用于关包态入口提醒。

## 4. 高频 HUD 刷新与悬停浮窗性能红线

1. **禁止在 10 Hz HUD 刷新里反序列化目录 JSON**：`InspectEquippedArmorSet` 等套装件数统计必须把只读目录总件数缓存到 `static TMap<FName, int32> CachedSetTotals`，使每次刷新降为 O(已装备槽数) 零分配。
2. **禁止刷新当前不可见的抽屉页签**：`RefreshStatus()` 中调用 `RefreshCharacterSheet()` 前必须判定 `bStatusTabActive`（当前正处于角色状态页签），避免玩家停留在背包/仓库/制作页时以 10 Hz 白白重建 40+ Slate 状态行。
3. **禁止悬停静态属性行时每帧 `ForceLayoutPrepass()`**：`UpdateStatusTooltipPlacement()` 必须缓存 `(TooltipWidget, AnchorPos, AnchorSize, ContentRevision, ViewportSize, TopClearance)`，仅当目标、内容版本、视口尺寸或顶栏净空变化时才触发 `ForceLayoutPrepass()` 重算坐标，彻底消除 60–144 Hz 悬停 Slate 布局抖动。
