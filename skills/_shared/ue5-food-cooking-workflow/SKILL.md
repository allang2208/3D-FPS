---
name: ue5-food-cooking-workflow
description: FPSGAME 食物与烹饪菜肴全链路标准工作流（基础参数 + 3D 建模与材质 + 配方配置 + 厨台制作流程 + 2×1 俯拍背包图标 + 1P/3P 进食动画 + 《主厨手记》食谱页与插画）。当新建或升级游戏内菜肴、食材、烹饪配方、厨台制作表现、菜肴背包图标、端盘/端碗进食动画或《主厨手记》新食谱页面时使用。
---

# FPSGAME 食物与烹饪菜肴全链路标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

---

## 0. 适用范围与端到端交付清单

凡新增一道正式烹饪菜肴（`cook_<key>` / `dish_<key>`）或升级既有食物资产，必须按 **7 个阶段闭环**落地，缺一不可：

```text
交付核销清单：
- [ ] 1. 基础参数：items.json（2×1 横向、保鲜、回饱食/水分/理智、真实 StatKey 增益、零自造词）+ 战斗闭环
- [ ] 2. 3D 建模与材质：Blender 5.1 水密雕塑 + 器皿兼容 + 锅内单件 + 2K 线性光 PBR/SSS + 3 级 Non-Nanite LOD
- [ ] 3. 配方配置：cooking-recipes.json（温区/刀数/黄金窗/美食简介/单行工序/真实属性增益）
- [ ] 4. 制作流程：厨台切配或免切直投 + 锅内实时单件 CookFactor 0→1 + 城镇全局仓库 + 服务端权威结算
- [ ] 5. 背包图标：2×1 横向 704×320 RGBA（35°–41° 俯拍拉近宽盘特写，同源 LOD0 Cycles 渲染）
- [ ] 6. 进食动画：1P/3P 左手端盘/碗 + 右手金属勺（区分浅盘免仰碗 vs 汤碗仰碗饮汤）+ 异步预载
- [ ] 7. 手记页面：《主厨手记》1024² 主图 / 512² 新食材无损水彩插画 + 排版贴士 + D3D12 0-Failure 实拍验收
```

**详细模板与参数参考（按需读取）**：
- JSON 模板、StatKey 战斗接线矩阵与 C++ 联机登记点：[food-data-and-code-hooks.md](references/food-data-and-code-hooks.md)
- 建模/材质/SSS、2×1 俯拍图标机位、1P/3P 进食动画与《主厨手记》插画规范：[food-art-icon-and-manual-spec.md](references/food-art-icon-and-manual-spec.md)

---

## 1. 基础参数规范（`items.json` 与属性闭环）

1. **碗碟成菜基础契约**：
   - `id`: `dish_<key>`，`category`: `"consumable"`，`type`: `"菜肴"`，`stack_max`: `1`，`maxUses`: `1`，`useDuration`: `2.4`。
   - **占格铁律**：所有碗碟类成菜统一 `grid_w: 2, grid_h: 1`（默认横向占 2×1 格，严禁改为 1×2 竖向或 1×1）。
   - **保鲜天数**：成菜一般 `spoilDays: 3..5`（新鲜食材按品类 `2..6`，面粉/油/盐等耐储调料可无保鲜或长保鲜），自动受 `FoodSpoilage` 与主仓库升级保鲜系数驱动。
   - **基础回复**：`useEffect` 配齐 `maxHungerPercent`、`hydration`、`sanity`（汤菜偏高水分，扎实肉/面食偏高饱食）。
2. **成菜增益与零自造专有名词铁律**：
   - 全部厨台菜肴增益挂入 `ActiveDishBuffs`（独立共存、默认 `600s`、上限 `MaxActiveDishBuffs=8`；按烹饪品质自动缩放：普通 `×1.00` / 精制 `×1.15` / 珍馐 `×1.30`）。
   - **严禁自行发明专有名词**（如「劲力 / 轻步 / 灵韵 / 舒气 / 强体 / 回气」）。`dishBuffs[].displayName` 必须采用 `<菜名> · <真实属性名>`，实际 UI 显示统一经 `UColdSteelCookingSystem::StatEffectDisplayName(StatKey)` 与 `FormatBuffEffectText(StatKey, Magnitude)` 动态派生。
   - **先查战斗闭环再填 `statKey`**：目前 `FPSStaminaModel.cpp` / `ColdSteelFormulaBonuses.cpp` 已实装 8 个菜肴战斗 `statKey`（`maxStaminaPercent`、`staminaRecoveryPercent`、`moveSpeedPercent`、`physicalAttackPercent`、`physicalDamagePercent`、`magicDamagePercent`、`magicCooldownPercent`、`critPercent`）。若新增其他 `statKey`（如 `maxHpPercent`、`damageTakenPercent`、`castSpeedPercent`），**必须同步在数值模型与角色面板接通真实效果**，严禁只配文案不生效。

---

## 2. 3D 建模与 PBR/SSS 材质规范

1. **器皿复用与空间对齐铁律**：
   - **浅盘类（炒菜 / 蒸饺 / 煎烤装盘）**：复用标准素陶浅盘尺寸（`27.5 × 27.5 × 5.19 cm`，`MinZ = 0.000 cm`），确保 100% 兼容厨台装盘位 `CookingTabletop::PlatePos` 及 1P/3P 左手端盘手位。
   - **深碗汤炖类（汤 / 炖菜）**：复用标准粗陶汤碗尺寸（`25.2 × 25.2 × 11.8 cm`，`MinZ = 0.000 cm`）。
2. **网格、LOD 与碰撞门禁**：
   - **成品菜肴 `SM_Dish_<Key>`**：Blender 5.1 雕塑，水密（`open_edges=0`）、**Non-Nanite + 3 级自动 LOD**（参考 `18k–24k / 7k–9k / 2.5k–4k` 三角，`auto_compute_lod_screen_size=True`）、零近零切线告警、1 个紧贴 `KBoxElem` 简单碰撞（用于手握/掉落/摆放，禁止复杂三角碰撞）。
   - **锅内实时单件 `SM_CookingPiece_<Key>`**：若为新形态食材/半成品（如月牙蒸饺、新肉块），同步制作低中面 3 级 Non-Nanite LOD 单件，支持 `CookFactor`（`0→1`）标量参数驱动生熟色泽/透光度渐变。
3. **2K 线性光校准 PBR 与半透食材策略**：
   - 贴图统一 `2048×2048`，`NeverStream=False`、`TMGS_SHARPEN2`；`_BC` `TC_DEFAULT sRGB=True`、`_N` `TC_NORMALMAP DirectX sRGB=False`、`_ORM` `TC_MASKS sRGB=False`。
   - 线性光亮度锚点：`LinLuma_P50 ∈ [0.18, 0.40]`、`sRGB_P98_V ≤ 0.80`（杜绝白天过曝死白或发灰）。
   - 半透晶莹食材（粉饺皮、冻肉、晶果等）使用 UE 5.8 SM6 延迟不透明 **`MSM_Subsurface`（`BLEND_OPAQUE`）**，将 `_ORM.B` 复用为透光厚度遮罩（零透明排序穿帮、`+0 MB` 额外贴图显存），严禁用 `BLEND_Translucent`。
4. **落盘与质检**：
   - UE 包统一落盘 `/Game/Building/CookingWorkbench20261207/{Props,Materials,Textures}/`（已由 `DefaultGame.ini` 常驻 Cook 覆盖）；制作源存 `F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/<Batch>/`；必须输出 Blender Cycles + UE 5.8 D3D12 四视角验收图板至 `F:/FPSGAMEData/ArtReviews/CookingWorkbench/<Batch>/`。

---

## 3. 配方配置规范（`cooking-recipes.json`）

- 配置文件：`Content/ColdSteelData/cooking-recipes.json`（JSON 修改后须校验语法且零乱码）。
- **烹饪流派选择**：
  - `method: "stir_fry"`（`methodLabel: "爆炒"`）：熟铁炒锅 + 颠勺次数 `targetTosses` + 中/旺高温区（如 `155–210°C`）。
  - `method: "simmer_stew"`（`methodLabel: "炖煮"` 或 `"蒸煮"`）：粗陶砂锅 + 合盖上汽翻转黄铜沙漏 + 控温计时黄金窗 `idealTimeMin..idealTimeMax`（如炖汤 `12–16s`、长蒸 `20–25s`）。
- **手记文案两条硬约束**：
  1. `manualSummary` 写 **2–3 行风味与食材简介**（严禁把机械操作步骤塞进 `manualSummary`）。
  2. `steps[].label` **单行控制在 ≤ 19 个全角字符内**，避免《主厨手记》右页出现单字孤行换行。
- `buffs[].displayName` 必须与 `UColdSteelCookingSystem::StatEffectDisplayName(statKey)` 完全一致，不得出现自造别名。

---

## 4. 制作流程接入规范（厨台交互、仓库与联机权威）

1. **厨台桌面、蒸煮/炖煮分流与渲染隔离（`CookingWorkbenchVisualComponent.{h,cpp}`）**：
   - 需切配的生鲜食材走砧板俯视逐刀切片（`ChoppedBoardComps`）；免切食材（如 `egg`、`flour`）纳入 `DirectDeckSlots` 免切直接点击下锅。
   - **蒸煮 vs 炖煮分流**：若配方 `method == "simmer_stew"` 且 `methodLabel` 含 `"蒸"`（如水晶粉饺），**必须隐藏不透明棕汤面 `BrothComp`**（避免 `Z=10.2 cm` 汤面淹没 `Z=8.4 cm` 锅内直立蒸件），并在 `ColdSteelCookingWidget.cpp` 同步切换蒸煮动态文案（`待起蒸/蒸煮计时/揭盖装盘/蒸烂/倒入锅内`）及 `"炖蒸"` 筛选标签。
   - 若菜品有专属锅内单件（如 `SM_CookingPiece_Dumpling`），在 `SyncWokPiecesWithRecipe()` 绑定生成数量与熟度 `CookFactor 0→1` 驱动；全部桌面可动道具、`SteamISM` 与 CustomDepth `HoverProxies` 统一关闭 `VisibleInRayTracing`、`bAffectDistanceFieldLighting`、`bReceivesDecals`。
   - 出锅阶段自动读取 `items.json` 的 `world_mesh` 在 `CookingTabletop::PlatePos` 居中贴底生成成品盘（`MinZ=0`）。
2. **城镇全局仓库、小游戏主 HUD 隐藏与长时加工工坊**：
   - 城镇供货半径内（`UColdSteelCookingSystem::CanUseWarehouseSupply`）自动汇总**背包 + 夹层 + 主仓库**新鲜食材（自动剔除过期腐败物），扣料遵循「背包优先 → 夹层 → 主仓库」原子顺序；城外烹饪台仅统计与扣减背包。
   - 所有 3D 交互小游戏（含烹饪台）进入时统一经 `ColdSteelHUDWidget::NativeTick` 驱动 `SetMinigameHUDHidden(...)` 隐藏主界面状态/事件/教程横幅。
   - 食材前置加工若需跨游戏日历长时作业（如风车磨坊 `UFlourMillingSystem`：10 小麦 → 1 袋面粉 / 12 游戏小时），绑定唯一世界时钟 `AFPSWeatherManager`（`DaySerial*24 + NormalizedDayTime*24`），并遵守 [food-data-and-code-hooks.md](references/food-data-and-code-hooks.md#5-联机与专用服硬约束) 的时钟判脏屏蔽契约。
3. **联机权威与专用服卫生**：
   - 全部扣料、品质评分、发菜、厨艺 XP 与任务进度推进严格在服务端 `ExecuteAuthoritativeCook` 执行；客机结算/解锁后必须递进 `CampfireInventoryRevision++`、记入 `ServerSoulDebits`、走 `CommitWorkshopCheckpoint` 并立即 `bServerDirty + bForceOwnerMirror + TickShadowMirror(0.f) + ForceNetUpdate()`（防止客机 2s `TickUpload` 覆写丢菜/退魂）。
   - 专用服（`IsRunningDedicatedServer()` / `NM_DedicatedServer`）严禁加载或生成任何桌台食物网格、锅内单件、特效、音频、手记 RT 或 UI；`UFPSPotionUseComponent::BeginPlay` 在专用服仅执行 `Motion.Load(...)` 保留 `MinimumContactDelay` 后立即早退。

---

## 5. 背包图标规范（统一 2×1 默认横向俯拍特写）

1. **分辨率与比例**：统一 `1408×640` 2× 超采 Cycles `AgX - Base Contrast` 离线渲染 → Lanczos 缩至 **`704×320 RGBA`**（`2.20:1` 宽幅，严密匹配 2×1 横向背包卡槽）。
2. **构图铁律（用户确认 2026-12-09）**：
   - **禁止** 80° 近垂直居中缩成小圆盘留出左右大黑边，**禁止** 侧摆直立勺子抢占宽度。
   - 采用 **35°（浅盘）~ 41°（汤碗）俯视角拉近特写 + `90 mm` 镜头 + 适度 3D 横向宽盘拉伸**（浅盘 `scale=(1.36, 1.0, 1.12)`，汤碗 `scale=(1.42, 1.0, 0.72)`），让菜品主体填满 94%–97% 画面且边缘零裁切。
   - 参考标准脚本：`Tools/CookingWorkbench/render_dish_icons_2x1_topdown.py`、`Tools/CookingWorkbench/author_crystal_dumplings.py`。
3. **落盘**：导出 `Content/ColdSteelData/Icons/CookingWorkbench20261207/<dish_id>.png`，原件归档 `F:/FPSGAMEData/ArtProduction/SourceAssets/.../Icons/`，在 `items.json` 配置 `ue_icon`。

---

## 6. 进食动画接入规范（1P + 3P 碗碟双持勺食）

1. **`UFPSPotionUseComponent`（`Source/FPSGAME/Items/FPSPotionUseComponent.cpp`）三处必登**：
   - `IsBowlDish()`：所有 `dish_*` 前缀默认命中碗碟双持进食流（左手端盘/碗 + 右手 `SM_EatingSpoon` 金属勺）。
   - `IsShallowPlateDish()`：**凡浅盘菜（炒菜、蒸饺、无汤拼盘等）必须显式加入**，走 `plate_spoon_meal`（免去末尾仰碗喝汤动作）；汤碗菜不加入，走 `bowl_spoon_meal`（含仰碗饮汤与吞咽音效）。
   - `BowlDishMeshPath()` + `BeginPlay()` 异步预载数组 `Paths` 与 `DishMeshes.Add(...)` 映射必须注册新 `dish_<key>`，防止回退成蔬菜肉汤或首次卡顿。
2. **3P 联机同步（`Source/FPSGAME/Characters/FPSPlayerBodyConsumable.cpp`）**：
   - 自动复用 `BowlDishMeshPath()`（挂 `hand_l`）与 `EatingSpoonMeshPath()`（挂 `hand_r`），由 `DisplayState.Contacts` 跨机复制；确认 `ConsumableParts` 禁阴影按 `ShouldWorldBodyCastShadow()` 控制、关 RT/DF/Decal 且专用服零生成。
   - 进食触口时刻通过 `Model->UseConsumableAtContact` 服务端权威扣道具、加饱食/水分/理智并激活 `ActiveDishBuffs`。

---

## 7. 《主厨手记》食谱页面接入规范

1. **魔法书风复古钢笔水彩插画**：
   - 风格统一：文艺复兴植物/厨艺图鉴风，细腻铁胆棕墨钢笔排线 + 柔和复古水彩晕染，纯白 `#FFFFFF` 背景、**零文字、零边框、完整不裁切**。
   - 规格：**成菜主图 `1024×1024 RGBA`**（`T_CookIllust_<dish_id>`），**新增专属食材 `512×512 RGBA`**（`T_CookIllust_<item_id>`）；使用带边界泛洪内部保护的 `extract_etching_rgba(..., protect_interior=True)` 提取透明通道（防白面粉、浅瓷盘、半透粉饺高光被抠空），并适度加深棕墨对比度与既有 3 菜视觉重量一致。
   - 原图归档：`F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/RawIllustrations/`；产物落盘：`F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures/`。
2. **UE 5.8 无损导入（零干扰既有资产）**：
   - 登记至 `Tools/CookingManual/author_cooking_manual_assets.py` 与 `import_cooking_manual_ue.py` 的 `etchings` 列表；设置 `COOK_ONLY_ETCHINGS=<新贴图名>` 无头增量导入，强制 `TC_EditorIcon` + `TMGS_SHARPEN3` + `TF_Trilinear` + `NeverStream=True`。
3. **代码排版与专属贴士**：
   - `Source/FPSGAME/Building/CookingManualArtwork.h`：`ForItemOrKey()` 与 `Gather()` 预载清单同步注册新菜肴与新食材插画。
   - `Source/FPSGAME/UI/ColdSteelCookingBookWidget.cpp`：核对 `SubMeta`（爆炒/慢炖/长蒸）、`StepCategoryLabel`（慢炖入味 vs 旺汽蒸煮）与 `ChefTipForRecipe()`（新增巴纳比专属实操贴士，忌落入不匹配的通用汤汁提示）。
4. **D3D12 实拍与硬门禁**：
   - 在 `CookingManualFlowAuditCommandlet.cpp` 追加新菜谱、无损贴图分辨率（须在 `FAssetCompilingManager::Get().FinishAllCompilation()` 之后校验）与新 `statKey` 断言。
   - 编译 `FPSGAMEEditor Win64 Development`（`BUILD_EXIT=0`, `STALE=0`），运行：
     `UnrealEditor-Cmd ... -run=CookingManualFlowAudit -d3d12 -AllowCommandletRendering -RenderOffscreen -NoSound -unattended -nop4 -nosplash -NoLiveCoding -NoAssetRegistryCacheWrite -Multiprocess`
   - 必须 **`failures=0`** 且肉眼核验目录页（`01_toc_composited.png`）与新菜谱 3K 纸页（`02_recipe_*_page_rt.png` / `_composited.png`）无马赛克、无孤行换行、无自造词、无黑块。
   - 最后更新 `Docs/Production/README.md` 对应菜肴与《主厨手记》条目，汇报须标明 `runtime_tested=false`。
