# 目录收紧 `stack_max` 时的多段消耗品旧档拆瓶迁移（2026-12-03）

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能；源码入口位于 `Source/FPSGAME/UI/ColdSteelProfilePersistence.h`、`ColdSteelProfileLoading.cpp`、`ColdSteelProfileRuntime.cpp`、`ColdSteelInventoryRules.cpp` 与 `Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp`。

## 1. 根因教训（2026-12-03 旧档拒载与联机吞瓶）

当物品目录把既有消耗品的 `stack_max` 向下收紧（例如四款酒饮升级为 `maxUses=2/3` 后由 `stack_max=6` 改为 `stack_max=1`）时：
- **单机拒载**：只把旧实例的 `I.StackMax` 改成 `1` 而未拆分 `I.Count > 1`（如旧档背包有 `beer_1999 Count=5`），随后 `CommitState` 调用 `ValidateProfile` 触发 `I.Count > AllowedStack`（`5 > 1`），整档迁移提交失败并锁死持久化（`bPersistenceBlocked=true`）。
- **联机吞瓶**：若仅在单机 `ReloadProfile()` 做拆瓶，主机加载硬盘旧客机影子档（`CreateShadowModel`）或校验客机上传档案（`SanitizeGuestProfile`）仍会直接进入 `SanitizeNetworkItem` 的 `if (MaxStack <= 1) Item.Count = 1;`，把多余的 4 瓶静默删除。

## 2. 必须遵守的统一迁移契约

1. **单一共享实现**：统一通过 `ColdSteelProfilePersistence::MigrateMultiUseConsumableStacks(Profile, Definitions, ...)` 执行属性同步与无损拆瓶，严禁在单机与联机各写一套分叉逻辑。
2. **四条入口全覆盖**：
   - 单机/本地读档：`UColdSteelStatusModel::ReloadProfile()`（放在主循环同步背包容量之后、`CommitState` 校验之前）。
   - 联机主机影子档：`UColdSteelStatusModel::CreateShadowModel()`（与 `RefreshWeaponTuning`/`RefreshBeltTuning` 并列）。
   - 联机客户端镜像：`UColdSteelStatusModel::AdoptNetMirror()`。
   - 联机客机上传入房：`AColdSteelPlayerState::SanitizeGuestProfile()`——**必须在 `SanitizeNetworkItem` 循环之前调用**，且对不可信网络上传传入有界防伪造拆瓶上限（`MaxExtraPerItem = 12`），兼顾旧档无损与防刷物品。
3. **容器落位与零丢失**：原实例收敛为 `Count = TargetStack`，溢出实例分配新 `InstanceId` 并在支持旋转的情况下优先落回原容器：背包→夹层→主仓库（`WarehouseLayoutVersion >= 1` 时满页自动扩页至 `MaxPages`）；箱子/马匹背包满时转主仓库；地面掉落轻微环形散开。
4. **可读校验诊断**：`ColdSteelInventoryRules.cpp` 的 `ValidateProfile` 对 `I.Count > AllowedStack` 显式输出物品名与 `Count/AllowedStack`，不吞进泛化“存档数据未通过校验”报错。
