# 共享宿主最小化合入与并行分支对照（`MagicSpecsCloseout-20261129`）

为严格遵守 `WORKFLOW.md` 第 7 / 8 节（不夹带并行未收口会话代码、不污染共享工作树与本地 `.git/index`），本次基于 `origin/main` 临时索引构建纯净提交，对存在并行会话修改的共享宿主文件采用 **仅重放本批必需挂点** 的手术补丁，明细如下：

1. **`Config/DefaultGame.ini`**：仅合入 `+DirectoriesToAlwaysCook=(Path="/Game/Skills/FireTornado20261128")` 与 `+DirectoriesToAlwaysCook=(Path="/Game/Skills/FireMagic20260921/MeteorCataclysmR8")`（`/Game/Skills/Blizzard` 与 `ColdSteelData/Skills` 在 `origin/main` 既有父目录条目已覆盖）；剥离并行盾牌、村墙根、商铺灯光、战锤、工匠重铸、采石洞窟条目。
2. **`Source/FPSGAME/FPSGAMECharacter.cpp`（对照本机 `FPSGAMECharacterActionAvailability.cpp`）**：本机工作树包含并行拆分的 `FPSGAMECharacterActionAvailability.cpp`；公开提交将 `FPSFireTornadoComponent.h` 引入、`CreateDefaultSubobject<UFPSFireTornadoComponent>(TEXT("FireTornadoSkill"))`、`SuspendPreview()` 与 `HasQueuedAction()` 4 处挂点直接合入 `origin/main` 单文件 `FPSGAMECharacter.cpp`，不发布并行拆分文件。
3. **`Source/FPSGAME/UI/ColdSteelStatusModel.h`**：仅合入火冰 8 技专精（`FireTornado*`、`Fireball*`、`FireMagic*`、`IceSpike*`、`IceWall*`、`Blizzard*`、`AbsoluteZero*`、`bApplySpecs` 双口径与 `FireTornadoSkill`）；剥离并行 `ActiveShield`、仓库扩容、伐木场运木、修女开场与横幅通知声明。
4. **`Source/FPSGAME/UI/ColdSteelInventoryTypes.h`**：仅合入 `FireTornadoCooldown / Duration / bFireTornadoReserved / ReservedMana` 4 个存档字段；剥离并行 `PendingLumberWood`、`PendingQuarryStone`、`WarehouseUpgradeRanks` 与 `IsShield`。
5. **`Source/FPSGAME/UI/ColdSteelQuickSlot.cpp`**：仅合入 `fireTornado` 冷却/手部占用/金边准备分支；剥离并行未合入 `origin/main` 的 `FindCachedSlotComponent` HUD 缓存改动。
6. **`Source/FPSGAME/UI/ColdSteelSkillTreeScreen.cpp`**：仅合入专精脉冲绘制画刷与 `SpecPulseTime += Delta`；保留 `origin/main` 原 `P` 键快捷键（剥离并行右导航栏 `P→T` 改动）。
7. **`Source/FPSGAME/UI/ColdSteelStaffReadout.cpp`**：仅合入 `fireTornado` 状态文案与 `选择路径 / 选择方向`；剥离并行底栏 HUD 统一进度条改动。
8. **`Source/FPSGAME/UI/ColdSteelProfilePawn.cpp` / `ColdSteelProfileRuntime.cpp`**：仅合入 `FireTornadoCooldown` 冷却推进与 `FireTornadoSkill` 加载/影子档复制；剥离并行主仓食物腐败时钟与 `SetHeardNunWorldIntro`。
9. **`Source/FPSGAME/Skills/ColdSteelSkillModel.cpp`**：仅合入 `FireTornadoSkill` 升级通知与成长明细；剥离并行 `OffhandShieldComponent` 盾击分支。
10. **`Source/FPSGAME/Development/ColdSteelDevelopmentTools.cpp`**：仅合入 `fireTornado` 调试列表与定义查询；剥离并行盾牌分类条目。
11. **`Source/FPSGAME/Monsters/FPSCombatHealthComponent.cpp`**：仅合入火焰易伤 `FireVulnerabilityMultiplier()`；剥离并行马具减伤与 `RespawnTimer` 改动。
12. **`Source/FPSGAME/Movement/FPSPlayerDodge.cpp`**：仅合入 `FPSFireMagicComponent.h` 与 `DragonBreathDamageTakenMultiplier()`、`IceWallCoverDamageMultiplier()`、`FrostBastionDamageMultiplier()`；剥离并行 `MeleeGuardComponent` 统一格挡重构。
13. **`Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileSync.cpp` / `ColdSteelPlayerState.h` / `ColdSteelTeamTravel.cpp`**：仅合入 `FireTornado` 冷却归零、`PendingFireTornadoStats` 与传送/离场清理；剥离并行 `gunsmith_unlocked`、`PendingLumberWood`、据点日结 RPC、传送命令与白崖深窟入口。
14. **`Source/FPSGAME/UI/ColdSteelHUDNavigation.cpp` & `Weapons/Shield/OffhandShieldComponent.cpp`（不入本次提交）**：本机在并行未合入的 `MonsterTargetHUD` 列表中登记了 `TEXT("fireVulnerability")`，以及顺手修复了并行 `OffhandShieldComponent.cpp` 的 1 处类型推导编译错误；两份目标均不在 `origin/main`，后续对应分支合入时直接保留即可。
15. **`Source/FPSGAME/UI/ColdSteelInventoryRules.cpp`**：仅合入 `#include "../Skills/ColdSteelSkillTree.h"` 并在 `MigrateLegacyWoodFootprints` 与 `MigrateAuthoredGridFootprints` 中调用 `ColdSteelSkillTree::ReconcileSpecs(Next)`（确保火球专精上限重平衡后旧存档可正常通过校验）；剥离并行马匹/仓库/斧头占位改动。
16. **`Docs/Production/README.md`**：仅基于 `origin/main` 增补本批 10 条魔法/专精功能条目及本次收口交付登记，不夹带并行村庄/据点/战马条目。
