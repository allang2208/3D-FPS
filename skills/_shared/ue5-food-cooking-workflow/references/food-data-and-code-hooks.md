# FPSGAME 食物数据模板、战斗接线与 C++ 联机登记表

> 本文档为 [ue5-food-cooking-workflow](../SKILL.md) 的工程代码与配置参考。

---

## 1. `items.json` 成菜标准模板

路径：`D:/FPS3D/FPSGAME/Content/ColdSteelData/items.json`

```json
"dish_<key>": {
  "id": "dish_<key>",
  "name": "<中文菜名>",
  "category": "consumable",
  "type": "菜肴",
  "rarity": "uncommon",
  "level": 1,
  "price": 150,
  "grid_w": 2,
  "grid_h": 1,
  "stack": 1,
  "stack_max": 1,
  "maxStack": 1,
  "spoilDays": 4,
  "desc": "<简明风味、制法与真实属性增益说明，零自造专有名词>",
  "icon": "",
  "icon_fallback": "<中文菜名>",
  "ue_icon": "Icons/CookingWorkbench20261207/dish_<key>.png",
  "world_mesh": "/Game/Building/CookingWorkbench20261207/Props/SM_Dish_<PascalKey>.SM_Dish_<PascalKey>",
  "maxUses": 1,
  "useEffect": {
    "maxHungerPercent": 45,
    "hydration": 15,
    "sanity": 12
  },
  "useDuration": 2.4,
  "useCooldown": 0,
  "dishBuffs": [
    {
      "buffId": "dish_<key>_<stat_short>",
      "displayName": "<中文菜名> · <真实属性名>",
      "statKey": "<已接通的真实 StatKey>",
      "magnitude": 10.0,
      "durationSeconds": 600
    }
  ]
}
```

---

## 2. `cooking-recipes.json` 配方标准模板

路径：`D:/FPS3D/FPSGAME/Content/ColdSteelData/cooking-recipes.json`

```json
{
  "id": "cook_<key>",
  "name": "<中文菜名>",
  "method": "simmer_stew",
  "methodLabel": "蒸煮",
  "output": "dish_<key>",
  "outputCount": 1,
  "tier": 2,
  "difficulty": "进阶",
  "requiredChefLevel": 1,
  "unlockCostSouls": 0,
  "unlockedByDefault": true,
  "targetTempMin": 92,
  "targetTempMax": 104,
  "targetTosses": 0,
  "cookSeconds": 22.0,
  "idealTimeMin": 20.0,
  "idealTimeMax": 25.0,
  "minPlateTime": 14.0,
  "maxOvercookTime": 36.0,
  "manualSummary": "<2~3 行风味与口感简介，供《主厨手记》左页展示，不写机械操作说明>",
  "desc": "<厨台内完整制作提示与真实增益说明>",
  "inputs": [
    {"item": "raw_meat_chunk", "count": 3},
    {"item": "flour", "count": 1},
    {"item": "seasoning_salt", "count": 1}
  ],
  "steps": [
    {"action": "chop", "item": "raw_meat_chunk", "targetCuts": 5, "label": "处理食材 · 切小生肉块（5刀，面粉免切）"},
    {"action": "add", "item": "flour", "count": 1, "label": "砂锅放料 · 投入磨坊面粉（免切入锅）"},
    {"action": "heat", "targetHeat": 2, "label": "合盖调火 · 开中火上汽翻转沙漏"},
    {"action": "simmer", "duration": 22.0, "label": "长时蒸煮 · 稳火待入黄金窗（20–25秒）"},
    {"action": "plate", "label": "准点出锅 · 黄金窗口点击素陶盘装盘"}
  ],
  "stageZones": [
    {"label": "备菜切配", "speed": 0.74, "targetCenter": 0.52, "perfectWidth": 0.13, "goodWidth": 0.32},
    {"label": "火候控温", "speed": 0.92, "targetCenter": 0.58, "perfectWidth": 0.11, "goodWidth": 0.28},
    {"label": "准点出锅", "speed": 1.06, "targetCenter": 0.46, "perfectWidth": 0.10, "goodWidth": 0.26}
  ],
  "buffs": [
    {"buffId": "dish_<key>_<stat_short>", "displayName": "<真实属性名>", "statKey": "<StatKey>", "magnitude": 10.0, "durationSeconds": 600}
  ]
}
```

**排版防呆**：`steps[].label` 严控 **≤ 19 全角字**，保证《主厨手记》右页单行对齐、不产生单字孤行换行。

---

## 3. 菜肴 `statKey` 真实战斗闭环矩阵

| `statKey` | `StatEffectDisplayName` | 战斗数值接入位置 | 状态 |
| --- | --- | --- | --- |
| `maxStaminaPercent` | 体力上限 | `FPSStaminaModel.cpp` (`FoodStaminaMaximumMultiplier`) | 已接通 |
| `staminaRecoveryPercent` | 体力恢复 | `FPSStaminaModel.cpp` (`FoodStaminaRecoveryMultiplier`) | 已接通 |
| `moveSpeedPercent` | 移动速度 | `FPSStaminaModel.cpp` (`FoodMoveSpeedMultiplier`) | 已接通 |
| `physicalAttackPercent` | 物理攻击 | `FPSStaminaModel.cpp` (`FoodPhysicalAttackMultiplier`) | 已接通 |
| `physicalDamagePercent` | 物理伤害 | `FPSStaminaModel.cpp` (`FoodPhysicalDamageMultiplier`) → `CombatFormulaRuntime.cpp` | 已接通 |
| `magicDamagePercent` | 法术伤害 | `FPSStaminaModel.cpp` (`FoodMagicDamageMultiplier`) | 已接通 |
| `magicCooldownPercent` | 技能冷却 | `FPSStaminaModel.cpp` (`FoodMagicCooldownMultiplier`) | 已接通 |
| `critPercent` / `critRatePercent` | 暴击率 | `FPSStaminaModel.cpp` (`FoodCritRateBonusPercent`) → `ColdSteelFormulaBonuses.cpp` (`Derived("crit")`) + `ColdSteelStatusTooltipData.cpp` | 已接通 |
| 其他键（`maxHpPercent` / `damageTakenPercent` / `castSpeedPercent` / `hpRegenPerSec` 等） | 已支持文案映射 | **未接入战斗公式时禁止直接使用**；启用前必须同步接通对应计算与角色面板 | 按需补齐 |

---

## 4. 全链路 C++ 登记检查表

| 阶段 | 文件 | 必查/必改项 |
| --- | --- | --- |
| 桌面锅内表现 | `Source/FPSGAME/Building/CookingWorkbenchVisualComponent.{h,cpp}` | 若有新锅内单件：加载网格 + `SyncWokPiecesWithRecipe()` 生成与 `CookFactor 0→1` 驱动；免切食材加 `DirectDeckSlots`；蒸菜（`methodLabel` 含「蒸」）隐藏 `BrothComp`；可动道具/`SteamISM`/`HoverProxies` 全关 RT/DF/Decal |
| 厨台 UI 与主 HUD 抑制 | `Source/FPSGAME/UI/ColdSteelCookingWidget.cpp`、`ColdSteelHUDWidget.cpp` | 区分蒸煮/炖煮动态提示词与 `"炖蒸"` 筛选；新小游戏统一并入 `ColdSteelHUDWidget::NativeTick` 的 `SetMinigameHUDHidden` |
| 烹饪系统与 Buff 文案 | `Source/FPSGAME/Building/CookingSystem.cpp`、`ColdSteelCookingNetwork.cpp` | 确认 `StatEffectDisplayName` / `FormatBuffEffectText` 覆盖新 `statKey`；确认城镇全局供货、过期校验、客机 `CampfireInventoryRevision++` / `ServerSoulDebits` / `CommitWorkshopCheckpoint` / 即时 `TickShadowMirror` 无回归 |
| 1P 进食动画 | `Source/FPSGAME/Items/FPSPotionUseComponent.cpp` | 浅盘加入 `IsShallowPlateDish()`；注册 `BowlDishMeshPath()`；加入 `BeginPlay()` 异步预载 `Paths` 与 `DishMeshes`；保留专用服 `Motion.Load(...)` 后早退跳视觉/音频 |
| 3P 联机进食 | `Source/FPSGAME/Characters/FPSPlayerBodyConsumable.cpp` | 自动复读 `BowlDishMeshPath()`；核查 `ConsumableParts` 关闭 RT/DF/Decal 且专用服不创建 |
| 《主厨手记》插画 | `Source/FPSGAME/Building/CookingManualArtwork.h` | `ForItemOrKey()` 与 `Gather()` 登记 `T_CookIllust_<dish_id>` 及新食材 `T_CookIllust_<item_id>` |
| 《主厨手记》排版 | `Source/FPSGAME/UI/ColdSteelCookingBookWidget.cpp` | 核对 `SubMeta`、`StepCategoryLabel` 与 `ChefTipForRecipe()` 巴纳比专属贴士 |
| 自动化 D3D12 审计 | `Source/FPSGAME/UI/CookingManualFlowAuditCommandlet.cpp` | 断言菜谱加载、TOC 条目、无损贴图分辨率（在 `FinishAllCompilation()` 后）与真实属性文本 |
| 常驻 Cook | `Config/DefaultGame.ini` | 确认资产位于已有 `/Game/Building/CookingWorkbench20261207` 或 `/Game/Building/CookingManual20261208` 下，否则追加 `DirectoriesToAlwaysCook` |

---

## 5. 联机与专用服硬约束

- **权威结算与防 2s `TickUpload` 覆写**：开锅扣料、品质评级、成菜入袋、配方解锁、厨艺 XP、食用消耗与 `ActiveDishBuffs` 写入一律只在服务端权威执行，严禁客机直改背包或 Buff。客机烹饪/解锁 RPC（`ColdSteelCookingNetwork.cpp`）必须先校验存活（`Char->IsAlive()`）、`IsGuestInitialized()` 并定期清理限流表；服务端落账后同步递进 `CampfireInventoryRevision++`、记入 `ServerSoulDebits`、走 `CommitWorkshopCheckpoint(P, GuestSlot)`，并立即置 `bServerDirty = true` / `bForceOwnerMirror = true` / `TickShadowMirror(0.f)` / `ForceNetUpdate()`，杜绝 2 秒周期上传将新菜覆盖丢失。
- **长时世界时钟工坊防 RPC 洪泛（`FlourMillingSystem` 模式）**：挂在 `FColdSteelProfile` 上、按 `AFPSWeatherManager` 每秒推进的后台加工字段（如 `FlourMillJob.ElapsedGameHours` / `LastClockGameHours`）必须在 `ColdSteelPlayerProfileSync.cpp::TickShadowMirror` 的 `WithoutFoodTime` 判脏快照中归零屏蔽，避免触发 60–80 KB/3s 的全量可靠 RPC 洪泛；仅在离散状态变更（`bActive` / `BatchCount` / `bComplete`）时刷脏，完成瞬间显式调用 `MarkGuestProfileDirty()`，并在 `ColdSteelPlayerProfileAdmission.cpp` 清洗越界字段、`ColdSteelStationNetwork.cpp` 拦截死亡角色请求。
- **城镇供货一致性**：`CanUseWarehouseSupply(Station)` 在单机、主机、客机与专用服采用同一套世界坐标与酒馆站判定，杜绝客机显示“备料齐备”而服务端拒单。
- **专用服隔离**：`IsRunningDedicatedServer()` / `NM_DedicatedServer` 下跳过厨台桌面网格、锅内粒子/单件、3D 手记组件、RenderTarget、1P/3P 餐具 `UStaticMeshComponent` 与进食音效创建，保持专用服零视觉/显存开销；仅 `UFPSPotionUseComponent::BeginPlay` 需先保留 `Motion.Load(...)` 以维持 `MinimumContactDelay` 权威接触时机。
