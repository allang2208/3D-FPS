# 外围据点纯魂升级位包与每日补给满仓防吞结算规范

本页沉淀自 `OutpostUpgrades20261128` 与 `QuarryLumberMpPerf20261129`，适用于伐木场、白崖采石场及后续外围生产据点的升级持久化、每日入仓结算与夜袭容错。

## 1. 位包升级状态与权威购买

1. **统一 `uint64 OutpostUpgradeRanks` 4-bit/轨位包**：单个 `uint64` 可紧凑承载多个外围据点 × 4 轨（每轨 `0..15` 阶），经 `ATemperateHillsWorld` 复制给所有玩家并随世界持久化，避免新增大量独立复制字段或破坏旧存档。
2. **权威单入口校验与展示同源**：所有每日主料配额、升级副产品清单、车队速率、工人效率及应急抢运资格必须由同一纯头文件 `VillageOutpostUpgrades.h` 计算；UI（修女升级抽屉、`SColdSteelWorldMap` 路线悬停卡与底栏胶囊）直接读公式，严禁硬编码 `+50`。

## 2. 每日复合交货的满仓防吞顺序

当每日交货同时包含**大宗基础原料**（木材/石头，支持 `Pending*` 延迟暂存队列）与**高价值升级副产品**（精炼铁锭、钢板、附魔材料等，无独立无限队列）时：

1. **必须先塞高价值副产品，再按剩余容量装入大宗主料**：若先塞满大宗主料，仓库最后几格被占满会导致后续高价值副产品被直接丢弃（静默吞货）。
2. **副产品支持逐件拆分塞入**：按堆叠组插入失败时，按 `1` 件步长尽量填满至最后 `1` 格，仅将真正超容的剩余数量记为溢出，并以 `EColdSteelNoticeTone::Warning` 明确告知玩家溢出件数。
3. **主料按副产品落仓后的真实剩余容量入库**：通过快照口径 `RemainingMainCapacityInSnapshot()` 计算剩余可用空间，超出部分自动转入 `PendingLumberWood` / `PendingQuarryStone`，待玩家腾出仓位后自动补发。

## 3. 19:00 夜袭截止与应急抢运边界

1. **入村收尾段免没收**：19:00 触发夜袭阻断时，若满载车队已处于回村段且进度 `>= 80%`（`bFinishingInVillage`），视为已进村收尾，不将当日记为 `ForfeitDay`。
2. **Lv2 应急车队 `70%` 次晨抢运**：被真实阻断的日期写入 `PendingRescueDay`，次日 `EmergencyRescueDeadlineHour` 前清剿完成自动按 `70%` 补发；营地销毁或 F6 重置时必须同步复位 `PendingRescueDay = -1`。

## 4. 参考实现

- `Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h`
- `Source/FPSGAME/WorldGeneration/VillageOutpostPersistence.cpp`
- `Source/FPSGAME/UI/ColdSteelWarehouseModel.cpp`
- `Source/FPSGAME/UI/SColdSteelWorldMap.cpp`
- `Source/FPSGAME/UI/SOutpostUpgradePanel.{h,cpp}`
- `Source/FPSGAME/WorldGeneration/QuarryOperationsSubsystem.cpp` / `LumberMillOperationsSubsystem.cpp`
