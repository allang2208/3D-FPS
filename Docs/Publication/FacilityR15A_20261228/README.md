# 废弃设施 R15A 交接

本批于 2026-12-28 暂停。开发阶段的[同机位结果与覆盖边界](../../Production/FacilityBlackoutR15Audit.md)、[逐怪记录](../../Production/FacilityDeathR11.md)及[排查方法](../../../skills/ue5-performance-packaging/references/facility-r15a.md)保留在工程内。收尾期间没有启动 UE、构建或重跑游戏。

## 正式版本

- 正式关卡为 `/Game/GameMaps/L_Dungeon_Randomized`。按 [659 包清单](packages.json) 的包名和 SHA-256 识别当前交付，阶段号表示最后一次发布该包的批次。表内不含其他公共依赖。18 件大厅网格与 8 件增量分别见[大厅清单](../../../Tools/Dungeon/FacilityR15/casters.json)和[增量清单](../../../Tools/Dungeon/FacilityR15/audit_casters.json)。
- 制作源保留于工程的 `SourceAssets/FacilityHillsFinish20261201/BlackoutR9、BlackoutR10、BlackoutR12` 与外置制作库的 `SourceAssets/DungeonFacility`。构件采用 Components 和 TangentExchange，套件采用 Kit 和 Meshes。旧的切线处理前导出已退役。重建依赖原始资产、既有目录和批次输入，Git 不含商店资产、UE 二进制包、编辑模型和授权依赖。
- 本机工程已合入本批实现。远端基线缺少武器持有预载、主动流送等共享源码，并且世界地图基线有并行改动。因此 Git 直接收录可独立发布的制作脚本、房型覆盖层、设施 Cook 路径、M08 制作修订、文档和技能。配套运行时代码与共享入口作为一组[源码差分](Integration/FacilityR15A.patch)保存，不在 Git 主线上激活不完整的依赖链。
- [源码清单](Integration/sources.json)记录 71 个文件在本批第一次修改之前与最后一次修改之后的 SHA-256，采用 UTF-8、无 BOM 和 LF。空的改前散列表示新文件。已将补丁应用于隔离的改前文件并逐个核对改后散列。此项只验证差分可重放。恢复到其他分支之前先核对改前散列，基线有差异时按块合并并保留后续工作。已合入的本机工程不要重复套用。

## 存储与恢复

- 备份批次为 `FPSGAME_FacilityR15A_20261228`。终稿包与关键配方在隔离区外的 `Accepted-R15A.zip`，对应回执为 `accepted.json`。项目存储索引保留实际盘符与路径。此前已转存的 R9 改前文件与 R14 发布基线仍属 `FPSGAME_AssetClean_20261227`。
- `trash/runs.zip` 存放退役宿主、编译输入、帧时追踪与审查原图。`trash/stages.zip` 存放分阶段制品、早期导出、检测脚本和回退副本。两个压缩包均已读回核对 SHA-256，并逐成员核对。使用批次根目录的 `restore.py` 选择原始路径，解至全新暂存目录。联接只记录指向，不会自动重建。切勿用旧宿主覆盖正式库。
- D 盘移出 1,704,175,676 字节，F 盘移出 19,506,841,215 字节。合计 30,176 个文件，约 19.75 GiB，按已移出的文件长度计。另有 105 个差异包和 4 个旧计划保存在 F 盘同名 trash 批次，不计释放量。未动主工程缓存、共享 DDC 和其他任务的暂存区。
