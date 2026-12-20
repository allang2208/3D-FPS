# 天文台、伐木场、采石场和翠影湖定稿

版本 \`StaffRelease_20261220\`。工作工程为 D:/FPS3D/FPSGAME，Content 联接到 F:/FPSGAMEData/Content。加载使用 /Game 包名。[资源清单](packages.json)给出 118 个运行及复用包的路径、类型与本机版本摘要。外部模型、动作原料、声音、纹理和 UE 二进制留在本机，公开仓库不含完整游戏资源。

## 现用版本

- 天文台博士用 R6 身体、坐姿、旋梯、思考和观星，平地行走、站姿、记录和学习仍取 R4。男研究员 R7，女研究员 R8，日程与休眠沿用 ResearchR9。制作源在 F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion 下。R3 至 R6 的部分 Blender 文件、R5 台阶目标、R6 静止姿态和蒙皮权重是后续版本的输入。
- 伐木和采石用 Refit 的工装和上下车，MasonBench 的定稿动作接 MasonBenchLive 低台，其余工位用 SiteFit。保留 WorkFit 人体和工具数据、MasonContact 的实际抓握样本及 MasonForward 的求解输入。活动作者源在 ArtProduction/SourceAssets/WorldGeneration/OutpostWorkers 下。
- 渔夫由 FisherLook 捏脸，FisherShift 通勤、FisherCuff 工作服和外出服，骑行复用 RiderTransferR18。小屋独立修复状态沿用 CabinRepair，费用和任务待决定。Fishery 负责升级与入仓，FishGrid 规定四种鱼默认 1×3 和 256×768 图标。作者源见 ArtProduction/SourceAssets 下的 WorldGeneration/FishingCabin 和 UI/FishingCabin。
- 三个对应技能分别记录[持握和动作](../../../skills/ue5-motion-workflow/references/outpost-worker-contact.md)、[存档及联机](../../../skills/ue5-save-load-replication/references/resident-fishing-authority.md)、[鱼类图标及占格](../../../skills/ue5-item-asset-workflow/references/fish-inventory-grid.md)。

## Git 接入范围

本次以 origin/main 的 9b38bed0f09b1120d63a9608832a8d9e48ebad7a 为比较基准。直接提交天文台人物与门、工人动画实例、接触和握持表、钓鱼类型及服务端抛竿状态、四项物品定义和旧档重排规则、工位制作脚本、图标生成器、相关技能和复查工具。远端没有 FPSHatHairDeformer.h，研究员文件在发布投影中略去未使用的引入。未改动远端原有的奖励时刻。

公开基线缺少水域生态、营地调度、任务子系统和部分仓库接口，部分共享源码的版本也不同。将这些接入点放在 [Integration](Integration/) 中，避免让远端主模块直接引用缺失的接口。这里的接入包没有替代正式工程中的源码，也不代表远端能独立构建本机完整功能。

- [changes.json](Integration/changes.json) 对每项记录相对路径、输入与输出的 UTF-8 无 BOM、LF 规范化散列。新文件在 new 下，扩展名 .in 避免被 UE 自动编译。共享文件只保留本次差异。并行修改的文件按最终合并前提分离，前置版本不一定对应一个公开提交。
- 在匹配的开发基线上使用 \`python reconstruct.py <工程根> <全新外部目录>\`。脚本只在新目录重建文件，遇到不匹配会停止。对照正式工程合入，保留其他工作和同版钓鱼声音接口。天文台调度和门口行为的相关段落另见 ResearchR9.h.inc 和 ResearchR9.cpp.inc，按方法合入已有任务类，不替换战斗和被动奖励逻辑。双方均须重编同一版本。
- 2026-12-20 的后台编辑器目标构建、43 项隔离检查和本地回环结果来自完整开发工程。渔夫迟加入检查使用预设行程。这些记录不能替代公开版本构建、实际地图完整通勤、真人多人钓鱼或 GPU 性能测试。

## 本地归档与恢复

[退役包与分类](retired-packages.json)记录 46 个旧版本包。本批共 12362 个文件，按原相对路径移入 D:/FPS3D/FPSGAME/trash/StaffRelease_20261220 和 F:/FPSGAMEData/trash/StaffRelease_20261220。只做同盘移动，没有释放磁盘空间。没有把其他营地、共享源、回滚资料或联接目标整体移走。

原路径、目标、字节数、SHA-256、理由和恢复说明见 [本地清单](F:/FPSGAMEData/ArtProduction/StorageLayout/StaffRelease_20261220/README.md)。回退先保留现场，仅将散列一致、原位置空闲且未占用的文件恢复到原位。不要批量覆盖现用版本。可编辑源与长期配方保留原位置，重做早期流程前应按清单恢复其暂存输入。旧批次 README 中的截图、GIF、工作目录和试作路径仅是历史记录。无新增 Y 盘版本。

### 隔离目录后续变化

上面的 12,362 是首次移动并通过 SHA-256 核对的数量。2026-12-20 23:23 再次读取时，F 盘项目 trash 目录已空，原因未确认。D 盘 5,539 件仍在。F 盘随后只补回了可按原始哈希匹配的 1,420 件。其余 5,403 件目前未找到匹配副本，含 46 个退役的旧动作和骨骼包，不能按原路径承诺恢复。正式及复用包清单的 118 项在本次复核时均存在且哈希一致。以同批 StorageLayout 下的 archive-status.json 和 unavailable.json 为当前恢复依据。
