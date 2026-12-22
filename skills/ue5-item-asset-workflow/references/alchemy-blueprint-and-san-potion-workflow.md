# 药品设计图体系、配方锁态与多效 SAN 药水闭环参考

本参考沉淀自 **药品设计图体系（`AlchemyPlans` + 绿色腰线 `MI_AlchemyGreen`）**、**「定神熏香油（`calming_incense_oil`）」**（3-LOD 正式瓶模 + 7 步炼金 + SAN 回复与减伤闭环 + 《炼金手记》卷四）以及 **「圣泉白鸢尾（`sunken_spring_iris`）」** V2 植物采集全链路（2026-12-21～22，均已编链与无头/D3D12 校验、`runtime_tested=false`）。

---

## 1. 药品设计图体系（`AlchemyPlans`）标准范式

1. **零新增 3D 显存的绿色腰线卷轴**：
   - 复用既有 3-LOD 卷轴资产 `SM_WovenScroll` 与母材 `M_WovenScroll`，仅新建材质实例 `/Game/Items/MagicScroll/Woven/MI_AlchemyGreen`（`CordColor=[0.042, 0.255, 0.068, 1.0]`，`Drawing=1.0`，确认 `used_with_ism=True`）做到 `+0 MB` 3D 贴图显存；
   - 背包图标统一为 `512×1024`（1×2 占格）绿绳卷轴 RGBA，导入设 `TC_EDITOR_ICON` + `TEXTUREGROUP_UI` + `sRGB=True`。
2. **权限、联机与图册隔离边界**：
   - 核心模块 `Source/FPSGAME/Items/AlchemyPlans.{h,cpp}` 参照 `EquipmentPlans` / `ModificationPlans` 落地：支持背包/夹层右键「使用图纸」或双击消耗一卷永久学习、世界丢弃 3D 绿绳卷轴（专服零网格碰撞盒）、已学重复图纸可于商店出售、接入 F6 开发者生成菜单；
   - 联机学习经 `ColdSteelInventoryRequests.cpp` 的 `LearnCraftPlan` 严格在服务端权威扣除并走 `CommitCampfireState` + `QueueInventoryReply`（`bServerDirty=true`、`ForceNetUpdate()`）；
   - **严格隔离**：药品设计图归属炼金系统与《炼金手记》，严禁混入 `DesignFolioCollection.h` 的《装备与武器设计图册》。
3. **配方锁态（`requiresUnlock`）与《炼金手记》排版**：
   - `alchemy-recipes.json` 支持 `"requiresUnlock": true`（既有基础配方缺省 `false` 保持零回归），由 `UColdSteelAlchemySystem`、制药台 UI 与《炼金手记》统一过滤锁态；
   - 《炼金手记》新增卷页须配套 2 张专属无损图版（`512×1024` V2 药瓶版画 + `512×512` 钢笔水彩主材插画，撤除占位图），并核查总目右栏在解锁 `≥ 12` 条配方后的行高防溢出排版，以 `AlchemyManualFlowAuditCommandlet` 全页正反向翻页验收。

---

## 2. 多效 SAN 药水与地牢限定道具边界

1. **全链路 SAN 减伤 Buff（`CalmingIncenseEndsAt`）**：
   - 即时回复与限时减伤同时接入 `FPSSurvivalComponent`（`CalmingIncenseEndsAt` 标 `COND_OwnerOnly` 复制、重饮刷新时长、死亡清除并持久入存档快照）与 `StatusEffectsComponent` HUD 状态卡；
   - 减伤倍率（如 `0.75` 即降 SAN 效果 `-25%`）必须覆盖全部 SAN 扣减入口：`ApplySanityDamage`、地牢环境持续衰减、负面 SAN 消耗及 `DungeonRandomEventNode` 随机事件扣 SAN，避免出现单口漏减。
2. **离地牢掉落物 vs 村内炼金成品**：
   - 地牢内任务遗物（如 `priestess_son_remains`、`horrific_eyeball`）在 `items.json` 标记 `drop_on_dungeon_exit: true` 并纳入 `UColdSteelStatusModel::IsDungeonExitDropItem()`，离场自动掉落地牢地面并在地牢无人重置后销毁；
   - 村庄制药台产出的成品药水（如 `calming_incense_oil`）不加离场掉落标记，允许跨局携带进入地牢触发保底与秘仪交互。

---

## 3. 写实可采植物（`AHedgeMazeSpringIris`）资产与性能门禁

- **表面材质**：严禁仅用纯色常量或粗糙基础材质交付写实植物；采用 2K 四象限植物 PBR 图集（`_BC` `sRGB/TC_DEFAULT`、`_N` `Linear/TC_NORMALMAP` 注意 OpenGL→DX `flip_green_channel=True`、`_ORS` `Linear/TC_MASKS` 存 AO/Roughness/Subsurface）+ `MSM_TWO_SIDED_FOLIAGE` `TwoSided` 母材。
- **Nanite / LOD / 描边与专服**：可逐株采集且需绿色 CustomDepth 交互描边的植物保持 **Non-Nanite** + 3 级手工/离线 LOD（如 `11.7k–15.8k → 3.0k–4.2k → 1.0k–1.6k`，屏占比 `[1.0, 0.35, 0.14]`）；客户端强制关闭 `VisibleInRayTracing` / `AffectDistanceFieldLighting` / `ReceivesDecals` 并设 `CullDistance=5800`；专用服跳过网格创建，仅保留权威 `bHarvested` 复制与交互体积。
