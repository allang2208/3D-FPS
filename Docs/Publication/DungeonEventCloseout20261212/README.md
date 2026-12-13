# 白崖深窟 · 随机事件对话、判定与联机结算

批次 `DungeonEventFormatAndAll25_20261212`、`Compact_20261212`、`DungeonEventCloseout20261212`。依据桌面版《矿洞随机事件_判定与奖励模型_20261211.xlsx》工作表 `02 逐事件映射` R5–R84，SHA-256 `ec48561f274268de48e330dfc84a820a1f26511d4f45795ae386e067508e2309`。原表留在本机。

## 源码与恢复

- [事件卡](../../../Source/FPSGAME/UI/ColdSteelDungeonEventDialogue.cpp)、[对话主题](../../../Source/FPSGAME/UI/ColdSteelNpcDialogueTheme.cpp)、[属性判定](../../../Source/FPSGAME/Dungeons/DungeonAttributeCheck.cpp)、[侦察](../../../Source/FPSGAME/UI/ColdSteelDungeonMap.cpp)、[会话关联](../../../Source/FPSGAME/FPSGAMEPlayerController.cpp) 和 [离屏工具](../../../Tools/WorldGeneration/QuarryCavern/UniversalEvents/verify_supply_pile_dialogue_pilot.py) 在工程原路径。普通 NPC 与事件卡分开计算尺寸。开场与结果正文只讲经过，精确明细由 `SummaryBadge` 展示。
- [结算与掉落](../../../Source/FPSGAME/UI/ColdSteelDungeonRewards.cpp)、[客机检查点](../../../Source/FPSGAME/UI/ColdSteelProfileRuntime.cpp)、[上行](../../../Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp)、[下行](../../../Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileSync.cpp)、[次数与状态](../../../Source/FPSGAME/Combat/ColdSteelFormulaBonuses.cpp)、[效果目录](../../../Content/ColdSteelData/status_effects.json) 在工程原路径。移除先出现的重复 `foremanDebtMark`，保留原本运行时最后命中的条目，图鉴只列一次。
- [物品表](../../../Content/ColdSteelData/items.json) 仅补入旧基线缺少的魔晶矿、清心解毒合剂和地灵供龛的四种酒水。用于发奖和供奉识别；合剂净化、酒水多次饮用与醉酒效果仍依赖本机完整消耗品和生存系统。物品与状态表的本机入口 `Content/ColdSteelData/` 对应 `F:/FPSGAMEData/Content/ColdSteelData/`。
- **公开树覆盖 15 个池内事件。** 以 `10a9ef24b` 为基线，保留 [路由](../../../Source/FPSGAME/Dungeons/DungeonEventPoolRouter.cpp) 原有的 5 个通用、10 个矿洞专属 ID。[事件节点](../../../Source/FPSGAME/Dungeons/DungeonRandomEventNode.cpp) 接入判定、文案与结算，补齐诡异落地镜；[房间生成](../../../Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.cpp) 和 [战斗进度](../../../Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.cpp) 接入战斗封门、清场和重新开门。同步补齐旧树缺少的对话选项色调、工头召唤落点和客机镜像通知接口。准星提示与通知使用旧版 HUD 接口。
- **本机完整池为 25 个事件。** 另外 10 个池内事件及固定断桥、宝库内箱等需要完整的房间、角色、任务及生存系统。对应判定、文案、奖励及事务调用点见 [节点接入片段](Integration/Dungeons/DungeonRandomEventNode.cpp.inc)；M4、契约和新版 NPC 外壳见 [矿洞接入](Integration/Dungeons/)、[会话接入](Integration/FPSGAMEPlayerController.cpp.inc)、[界面接入](Integration/UI/) 与 [双信物交接](../MineKeepsakesObelisk20261213/README.md)。这些片段用于后续合入，公开树无法单独复现本机全流程。
- `Integration/` 以 `Source/FPSGAME/` 为相对根。`.inc` 标明本机宿主 UTF-8/LF 的 SHA-256 和原行号，用函数名定位、按块合入对应完整宿主；不要整文件覆盖或把片段作为独立翻译单元。多人分支中保留了同一函数的守卫与调用点，关联的剧情、角色和房间实现仍需原宿主。`-EventSettlement` 在完整宿主中使用 [回归源码](Integration/Dungeons/DungeonEventSettlementAudit.cpp) 和 [命令入口](Integration/UI/ColdSteelDungeonFogCheckCommandlet.cpp.inc)；不能只复制检查文件到旧基线。

## 已有记录与待办

- 2026-12-12 本机 `FPSGAMEEditor Win64 Development` 构建成功，14:26:39 DLL SHA-256 `FEB3398B0E257F984ED338E0F4FF1048D3A83A3B643A3AEEF3BFB808811E80BB`。35 组预览与实际判定一致。早于本次联机收尾的 D3D12 离屏检查 60/60，最大按钮溢出 0 px，冒险者遗物 720p / 1080p 卡片为 691.2×284 / 860×262。
- 当时隔离 `NullRHI`：结算 38/38（含 1,000 个种子）、地图生命周期 64/64。模拟主客角色，无真实网络传输。这些是本机当时的记录，未对裁剪后的公开树做构建或实机验收。
- 研究员安抚奖励、藏宝库爆破道具、真实多人和性能验证留待后续。无新网格或附带 UE 二进制资产。NAS 暂无本批独立快照。

## 退役与工作流

239 个检测产物（234,270,178 字节，含 126 张 PNG、1 个 GIF、8 组测试槽、构建日志、隔离存档及对比脚本）移至 `trash/DungeonEventCloseout20261212/`。另存去重前的旧配置行与本次发布辅助脚本。逐文件原址、去向、大小、SHA-256、原因与替代物保存在本机 `F:/FPSGAMEData/ArtProduction/UniversalEvents/DungeonEventCloseout20261212/`，主清单 `retirement.json` 的 SHA-256 为 `6dbd60391ebd22a0ae8f0a39a26e10dbf06717f9d5a46a6ea72842b5deec11e1`。恢复时只取所需文件，核对散列，避免覆盖后续同名输出。

本机主分支落后 58 个提交且共享索引有并行暂存内容，发布使用工程内临时的空检出工作树 `Work/DungeonEventPublish_20261213/git-head` 和独立索引，逐路径合并到远端基线。提交、远端回读和依赖范围记在同批 `publication.json`，辅助脚本的归档见 `publication-tools.json`。

后续制作见 [事件标准与重试](../../../skills/ue5-world-interaction/references/dungeon-random-event-pipeline.md)、[界面与侦察](../../../skills/ue5-ui-umg-slate/references/dialogue-overhaul-and-mine-warfog-map.md)、[客机结算与版本合并](../../../skills/ue5-multiplayer-netcode/references/dungeon-event-authority-and-profile-sync.md)。
