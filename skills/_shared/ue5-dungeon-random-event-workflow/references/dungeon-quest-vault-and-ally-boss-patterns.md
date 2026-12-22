# 地牢剧情支线联动、游离封闭密室、多态首领友军化与水渠多槽 LOD 规范

本参考沉淀自树篱迷宫主线/真结局闭环（Phase 1–2 + Phase 3C 女祭师友军助战 AI + 游离封闭石室 `HM_LeafVortex_Vault` + 大过渡房下沉圣泉水渠 `TransitionSpringRill`，2026-12-21～22，均已完成编链与 UE 5.8 无头/D3D12 校验、`runtime_tested=false`），适用于后续所有带多结局路线、游离密室遭遇或 Boss 转友军助战的地牢剧情开发。

---

## 1. 两阶段事件↔主题房联动与确定性联机保底

1. **无条件结构强联动（2-Pass 固定点求解）**：
   - 当某随机事件产出强依赖特定主题房交互（如 `strangeLeafPile` 产出遗骸必须有 `T1 HM_Theme_Ossuary` 主石棺可葬）时，在 `SolveLayout()` 内先预判或两趟固定点校验：只要事件池抽中前置事件，**100% 自动拉入对应主题房**，并用隔离 `PinRng` 避免牵连其余随机序列，彻底杜绝「拿到任务物却无交任务房」的死链。
2. **玩家持物保底与联机确定性复制**：
   - 进入地牢时权威端扫描入场队友背包，根据是否持有关键道具或未解锁图纸写入紧凑保底旗标并通过 `OnRep_SeedGuarantees` 复制至客机，确保房主与所有客机基于 `(RunSeed, GuaranteeFlags)` 重建 1:1 相同的房间、事件与水渠布局。
3. **避免过度强绑定高需求采集房**：
   - 像 `T3 沉陷圣泉迷苑` 这类普通轮转主题房若承载高频采集花材（`sunken_spring_iris`），不应为采集难度去强绑主题房轮转；优先在较大过渡房（`6×5 / 6×6`）嵌入同款微生态水渠（`SM_HM_SpringRill_Stone/Water`）并复用既有园圃 HISM 草丛池（`+0 MB VRAM`），同时压测 `400` 局全旗标组合确认 `overlaps=0 / linkage_viol=0`。

---

## 2. 游离封闭密室（`HM_LeafVortex_Vault`）架构与联机增援规则

1. **空间游离与地图绝对隐蔽**：
   - 封闭密室作为不与主迷宫连通的游离几何放置于安全偏移区，使用与隐藏房间一致的 v3.2 POM 砖壁/地砖材质（Non-Nanite 3-LOD + 解析 `KBoxElem` 碰撞）。
   - 在 `ColdSteelDungeonMap` 与探寻寻路逻辑中显式排除游离密室（及守卫隐藏通道石门后的未揭露房间），防止轮廓大地图提前剧透。
2. **联机持续增援与团灭封口状态机（Server Authority）**：
   - 只要密室内**仍有至少 1 名存活玩家**，未参战队友或阵亡后在女神像复活的玩家均可再次交互原入口节点进入密室持续增援；
   - 仅当密室内**全员团灭（存活玩家数归零）**时，全员于女神像复活并置本局密室封口不可再入；击败密室守卫后发放任务道具（如 `priestess_son_remains`）并开启单向返回主迷宫传送门。
3. **传送/返程双端朝向硬门禁**：
   - 服务端在传送玩家进入密室或送返主迷宫时，设置 `PC->SetControlRotation(TargetRot)` 后**必须同步调用 `PC->ClientSetRotation(TargetRot, false)`**；否则 Listen/DedicatedServer 远端客户端不会更新本地控制旋转，落点会面朝墙壁或背对敌人。

---

## 3. 多态最终 Boss 路线与零显存开销 Boss 转友军（Phase 3C 范式）

1. **三态因果与战中可打断和平（防多人软锁）**：
   - 类似 `HM_HubConv` 香钵点燃熏香油和平女祭师的机制，**必须同时支持战前与战斗中随时交互打断狂化**，避免多人局中一名队友抢先开怪导致携带道具的队友无法触发和平线。
   - 同时兼容正逆双序（「先熏后葬」与「先葬后熏」均正确置位 `bTrueBossRoute`），和平瞬间立即抬起全部门闸供全队折返，并在大地图高亮标出后续线索房。
2. **零显存圣洁外观切换与可插拔 Boss 替换口**：
   - 复用既有 Boss 骨架/动作切换友军外观时，优先使用零贴图 Fresnel 叠加母材（如 `M_SW_SacredTealOverlay`，`+0 MB VRAM`，`MonsterPreloadRegistry` 预载）+ 既有材质槽切色与无阴影光轮，专服跳过纯视觉组件。
   - 在王庭刷怪入口（`SpawnStageBossActorAuthority`）抽离单一路由分支口，新隐藏 Boss 外模/AI 完工前可先以占位标记（`TrueEndingBossPlaceholder`）贯通整套开场演出、友军 AI 与真结局宝箱，待 3B 资产落地一行替换。
3. **友军零友伤、稳态辅助与消散渲染防抖**：
   - 切友军态必须移除 `"Enemy"` 标签、注册 `MonsterTargeting::RegisterPlayerAlly`、在 `IsValidSpellVictim` / `GatherSpellAreaVictims` 仅锁敌方 Boss，并在关联投射物（如 `FPSFireballProjectile` `SweepSingle`）放行友方玩家穿透；
   - 周期辅助效果（如每 14 s 为存活玩家脉冲 `+8 SAN`）必须在 `Tick()` 权威路径独立驱动，不能仅挂在某一次施法准备回调里；
   - 复制时间锚点（`SacredFadeStartedAt`、`BarrierShatterStartedAt`）默认值必须为 **`-1.0`**（严禁用 `0.0`，防止 `ServerClock - 0.0` 误触发）；
   - 战后化光消散期（`bSacredFadingOut`）严禁在通用 `Tick()` 中先无条件 `SetVisibility(false)` 又在 `TickSacredFadeVisuals()` 改回 `true` 引起每帧 RenderState 抖动，隐藏守卫仅限 DedicatedServer。
4. **真结局秘宝库宝箱配置**：
   - 复用 `AMineCavernRewardChest` 须走 `SpawnActorDeferred → ConfigureChestWithProfile(HedgeMazeTrueBoss) → FinishSpawning`（`LootProfile` 标 `ReplicatedUsing`），并核查周边金币堆/摆件净空，避免中央装饰堆遮挡宝箱本体或弹出掉落物。

---

## 4. 多材质槽 LOD 水体/构件运行时覆写与重导入一致性

- 凡带有多个材质槽（尤其手工离线 LOD1/LOD2 带独立材质槽）的水体网格（如 `SM_HM_SpringRill_Water` 3 槽），导入脚本必须为全槽绑定同一有效水材杜绝 LOD 切换露 `WorldGridMaterial` 棋盘格；运行时 C++ 调用 `SetMaterial` 与 `ClearwaterRain::Apply` 时必须循环 `0 .. Surface->GetNumMaterials() - 1` 覆盖全槽，禁止写死槽 `0` 导致远距退回无雨静水。
