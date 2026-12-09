# 烹饪工作台、主厨巴纳比、厨艺生活技能、1P/3P 碗勺进食、风车磨坊面粉加工与水晶粉饺全链路收尾发布归档（`CookingFlourCloseout20261209`）

本批公开 2026-12-07 至 2026-12-09 完成的 FPSGAME 食材→烹饪→进食→加工完整玩法闭环（仅限本轮范围，已剥离仓内并行未发布功能）：

1. **野生动物掉落收束与 4 阶皮革 / 大小生熟肉写实资产（`WildlifeLootConsolidation20261207`）**
   - 6 种野外动物收束掉落 `raw_meat_chunk`、`raw_large_steak` 与 `leather_t1..t4`，安全退役 27 项旧物品；4 种作物 `tomato/potato/carrot/wheat` 升级为 `食材`；新增 `FoodSpoilage` 数量加权均龄新鲜度堆叠与单机/联机无损旧档迁移。
2. **酒馆厨师 NPC「主厨巴纳比」与主厨调料商店（`VillageChefNPC20261207`）**
   - `AVillageTavernChef`、`UTavernChefAnimInstance`（1F 东厨三站零滑步巡视、对话停步锁脚转身与注视、2F/3F/室外零 Tick、专用服仅 4 Hz 权威坐标）、主厨调料商店 `chef.buy`（盐/糖/油/醋）。
3. **厨艺生活技能独立化与「生活」分类体系（`CookingLifeSkill20261207`）**
   - `skills.json` / `skill-tree.json` 新增独立生活技能 `cooking`（Lv.1–10，与战斗属性隔离），技能页与技能树新增「生活」分页、`SkillProgressVersion 40→41` 旧 `CookingXp` 无损迁移与联机合并。
4. **3D 实物互动厨台 V2、双菜系烹饪、全项目色阶标准、鸡蛋/高度场菜肴/粗陶砂锅/黄铜沙漏、1P/3P 碗勺进食与 2×1 宽盘图标（`CookingWorkbenchAndChefTurnaround20261207`）**
   - 居中镜头、砧板垂直俯视一击一刀、免切直投（`DirectDeckSlots`）、步骤乱序扣分失败、翠绿轮廓高亮、全 6 款小游戏统一隐藏主界面 HUD；
   - 新增全项目线性光色阶与对比度标准 `Docs/Art/prop-color-contrast-standard.md`；
   - 鸡蛋 `egg`、地编同源 2K 高度场菜肴（西红柿炒鸡蛋 / 番茄小炒肉 / 蔬菜肉汤）、粗陶宽耳砂锅套装与桌面实体黄铜沙漏（上汽 180° 翻转 / 流沙 / 黄金窗）；
   - 餐勺 `SM_EatingSpoon` 与 1P/3P（Jason & Kaitlin）V7.0 持笔式三指握勺、宽浅盘 (`plate_spoon_meal`) vs 深碗 (`bowl_spoon_meal`) 分流、勺吃后左手拉近抬碗就碗喝汤及喝水吞咽音效复用，全部碗碟成菜统一 `2×1` 横向占格与 `704×320` 俯拍特写图标。
5. **风车磨坊面粉加工系统与 V2 细密亚麻英雄面粉袋（`WindmillFlourMilling20261209`）**
   - `UFlourMillingSystem`（10 小麦 → 1 袋面粉 / 游戏时间 12 小时，绑定 `AFPSWeatherManager` 世界日历时钟，支持 1..20 袋批量与满包安全暂存）、`AVillageMillKeeper`「制作面粉」对话入口、`UColdSteelFlourMillingWidget`（工作台模板 × 高炉 12px 四色渐变流光进度条）、`flour` 2×2 占格与联机权威 `mill.start` / `mill.collect`。
6. **蒸菜新菜肴「水晶粉饺」与物理伤害/暴击率战斗增益闭环 + 12 项 P0 联机/性能收尾审计（`CrystalDumplings20261209`）**
   - 1 面粉（免切直投）+ 3 小生肉块（5 刀）+ 1 细海盐砂锅长时蒸煮（20–25s 黄金窗），UE 5.8 SM6 `MSM_Subsurface` 不透明透馅水晶材质与锅内直立单饺，真战斗闭环 `physicalDamagePercent` (+10%) + `critPercent` (+8%)；
   - 12 项 C++ P0 收尾加固（客机烹饪 `CampfireInventoryRevision++` / `ServerSoulDebits` / `CommitWorkshopCheckpoint` / 死亡拦截 / 即时 `TickShadowMirror`；磨粉时钟字段屏蔽消除 3s 全量 RPC 洪泛；蒸煮自动隐藏 `BrothComp`；桌面件与 1P/3P 餐具全关 RT/DF/Decal；专用服保留 `Motion.Load` 并跳过视觉/音效加载）与 `SM_CookingManual_Closed` 3-LOD 补齐。
7. **SKILL 沉淀与 SHA-256 退役清理**
   - 沉淀更新 `skills/ue5-food-cooking-workflow/SKILL.md`、`skills/_shared/ue5-food-cooking-workflow/{SKILL.md,references/*.md}`、`skills/_shared/ue5-item-asset-workflow/SKILL.md` 及 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`；
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/CookingFlourCloseout20261209/`（D 盘 `47` 份 / `5.29 MB`）与 `F:/FPSGAMEData/trash/CookingFlourCloseout20261209/`（F 盘 `166` 份 / `117.10 MB`）的 213 份一次性日志、缓存、QA 截图与 V1 废案（`sha256_mismatches=0`）。

> **构建与验证状态**：最新 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-09 20:43:01`，`74,142,208 B`，`BUILD_EXIT=0`，`STALE_SRC=0/12`，`DLL_U16=5/5`，`DLL_SYMS=6/6`）；全套无头资产导入与 D3D12 视觉验收均已留存回执；交互式双人 PIE 为 `runtime_tested=false`，待用户实机复验。

---

## 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 二进制资产遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 F 盘 `Content`：
  - `/Game/Items/WildlifeLoot20261207/`
  - `/Game/Characters/VillageChefNPC20261207/`
  - `/Game/Building/CookingWorkbench20261207/`
  - `/Game/Characters/JasonPlayer20261003/FoodNative20261010/Animations/J_Food_BowlSpoon_TwoHands`
  - `/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_9ff98e3473_J_Food_BowlSpoon_TwoHands`
  - 运行时 PNG 图标：`Content/ColdSteelData/Icons/{flour.png,CookingWorkbench20261207/*.png,WildlifeLoot20261207/*.png}`、`Content/ColdSteelData/Skills/cooking_life_cold_steel.png`。
- 全量 Blender 母版、2K PBR 原图、FBX、3P 密集动画关键帧 `SourceAssets/ThirdPersonBowlSpoon20261209/authored.json` 与导入回执完整保留于本机 `F:/FPSGAMEData/ArtProduction/` 与 `D:/FPS3D/FPSGAME/SourceAssets/`。
- 逐文件 SHA-256 退役归档清单与审计回执副本保留于本机 `F:/FPSGAMEData/ArtProduction/StorageLayout/CookingFlourCloseout20261209/`；NAS 版本待备份。
