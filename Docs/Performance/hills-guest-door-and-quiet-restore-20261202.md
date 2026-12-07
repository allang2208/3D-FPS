# 丘陵客机开门复核与平静据点恢复

2026-12-02 · [总计划](hills-entry-loading-audit-plan-20261202.md) · [A、B 原始基线](hills-entry-ab-20261202.md#ab-results)

## 51 次权限拒绝从何而来

上一轮客机日志在同一帧先记下 `door_use_attempt`，随后由客机本地的门组件打印“无权威”。这与房主收到请求后因距离或门态不符而拒绝，发生在不同的位置。[客机原始日志](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryAB-20261202-211644/client.log)

测试驱动通过 Python 反射调用控制台命令，再立即调用 `PlayerController::InputKey`。UE 5.8 的 `PyUtil::InvokeFunctionCall` 在反射调用外设置 `FEditorScriptExecutionGuard`。此时门组件将 RPC 的执行位置查询交给所属 Pawn，`AActor::GetFunctionCallspace` 因编辑器脚本保护直接选择本地。门组件原有的权威检查遂在客机拒绝操作。原声明和 UHT 产物均把 `ServerToggleDoor` 标为可靠的服务端 RPC。[测试驱动](../../Source/FPSGAME/Development/HillsEntryBaselineInput.cpp) · [门组件及权威检查](../../Source/FPSGAME/Movement/FPSDoorPushComponent.cpp)

修复后的隔离测试命令只入队 W、E 的按下和松开，在保护结束后的原生 Tick 按原顺序派发。事件绑定发起时的世界、实际本地控制器和 Pawn；换图或更换附身后丢弃过期按键。采集会分别记录 E 键入队与实际派发时的脚本保护标志和 RPC 执行位置。门本身继续使用原来的距离、视线、角色状态与权威检查。


## 同一扇门的请求、处理与复制

监听服和一个本机 UDP 客机从主场景经原队伍传送流程进入正式丘陵。房主让开通道，客机自己走到关闭门扇约 134 厘米处，按一次 E。记录中，客机入队时是 `script_guard=1 / Local`，原生 Tick 派发时是 `script_guard=0 / Remote`。房主为远端玩家确认 `door_opened`；从客机发起请求到观察到同一扇门由关变开约 56 毫秒。此次客机“无权威”拒绝为 0。收集的是隔离开发实例的输入链路，专用服、异地网络及其他门型不在本轮范围内。[逐端同门回执](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryDoorCallspace-20261202-222154/door-callspace.json) · [环境和退出记录](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryDoorCallspace-20261202-222154/review.md)

## C · 一座神像，两段装配

- 在正式丘陵快速档，权威端确认是已修复或占领的远端据点入口后，按存档原种子独立请求本世界选中的神像和底座。请求先于原共享建筑批次提交；共享清单和整村装配仍保持原内容。选择方法、朝向、坐标及高度与原教堂一致。[资源请求与地面条件](../../Source/FPSGAME/WorldGeneration/ForestVillageEntry.cpp) · [权威神像创建](../../Source/FPSGAME/WorldGeneration/TemperateHillsChapel.cpp)
- 独立资源和最终地面都可用后，仍由原夜袭会话的恢复入口决定能否提早创建。该入口先恢复存档时钟，核对世界身份、可写状态、白天时段、未清怪物、待出精英、波次及传送门。当前世界的权威神像创建一次；教堂稍后装配时复用同一 Actor。客机继续通过身份和门态复制获得场景状态。[会话与存档恢复](../../Source/FPSGAME/WorldGeneration/HillsNightPersistence.cpp)
- `ForestStructuresAssembled` 继续约束玩家生成和远端活动范围，已修复据点仍按既有 40 米规则放行。完整档、旧丘陵和非平静存档沿用常规组装与恢复。需要回到 A、B 的顺序时，在进入丘陵前设置 `fps.Hills.QuietOutpostShrine 0`。


## C 的实测范围

同一正式编译模块在两个独立的 v2 存档副本上直接返回已修复伐木场。两次均为单机 NullRHI，世界 ID、种子、存档原件的哈希和恢复后的护佑均有记录。两次均正常退出。[两档阶段时序、身份与保存回执](F:/FPSGAMEData/ArtReviews/HillsForestPath/EntryDoorCallspace-20261202-222154/PhaseCReview/phase-c-results.json)

| 存档状态 | 会话与神像 | 玩家放行 |
| --- | --- | --- |
| 10:45 左右，平静，护佑 1800/1800 | 会话在共享建筑装配开始前 3.40 秒恢复，教堂复用同一座 `ChapelShrine_0`；最终计数为 1 | 输入在该建筑装配调用结束后约 2.47 秒放行，沿用据点范围 |
| 04:06 左右，第 29 夜，存有活动传送门及 10 名存活袭击者 | 提前创建次数为 0，村庄就绪后恢复第 29 夜，最终计数同为 1，护佑 1800/1800 | 按村庄常规分支放行 |

3.40 秒取自同一趟里的“会话恢复完成”与“全村建筑开始装配”两个打点。本轮测得的是阶段顺序与状态正确性。整段进场提速需要在下一批按落点放行时做同条件对照。未对 v1 另行运行用例，沿用原兼容读取路径。开发目标 `FPSGAMEEditor Win64 Development` 已构建并落盘。[构建日志](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryDoorCallspace-20261202-222154/c-publish.log) · [逐文件恢复清单](F:/FPSGAMEData/ArtProduction/HillsForestPath/EntryDoorCallspace-20261202-222154/recovery.json)
