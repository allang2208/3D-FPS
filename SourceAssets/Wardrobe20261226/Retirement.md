# 密陵守卫与衣柜 · 2026-12-27 收尾

[制作索引](../../Docs/Production/README.md) · [最终分级](Hand27.md) · [正式背带清单](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/harnesses.csv) · [当前包、来源与散列](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/published.json) · [归档汇总](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Retirement/summary.json)

## 现行版本

- 密陵守卫沿用 [PlayerR1](../PriestessGuardSet20261222/PlayerR1.md) 的套装、裁缝工单、图纸、制作源和图册，后续修形见 [PlayerR2 / K3](../PriestessGuardSet20261222/PlayerR2.md)。衣柜按 Release → Carry → Contact27 → Close27 → Hand27 追溯具体包。最终背带 R4 六份、R7 八份，展示模型 R5 十六份、R6 两份。不要按最大编号覆盖所有款式。
- 现场保留游戏正式资产、独有作者源、被读取的纸样与制版工具依赖、有效配方、正式印刷图页、必要的回退资料和数值回执。Kaitlin 身体与头部的两组网格和元数据仍由另一套制版脚本读取。共享构建目录、缓存、敌人原件和其他工作不在范围内。
- 工程 Content 对应 F:/FPSGAMEData/Content。Carry 的两组模型目录、制版和审图跨盘入口见 [locations.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/locations.json)。保留 [布线查看器](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/topology.html) 和 [LOD 汇总](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/report.json)。检测图、检验用图册网页和阶段宿主已归档。历史笔记记录制作时的状态和路径，复拍或复用历史中间件前按下节恢复。

## 清退和还原

本批次移出工作盘 27,432 个文件，共 78,566,875,032 字节，含 7,322 个检测图像文件。D 盘 52,810,437,258 字节，F 盘 25,756,437,774 字节。按移除文件的逻辑字节计，不含空目录、联接目标或其他进程读写。只卸下 2,440 个停用宿主的已核对联接，原始指向记录于 [host-links.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Retirement/host-links.json)，不自动重连。

- [Y 盘批次](Y:/备份/FPSGAME_Wardrobe_20261227/) 中 `trash/WardrobeHand27/` 存放 77 个有效分卷。清单、工具位于隔离区外，另见 [F 盘回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Retirement/)。每个 JSONL 文件记录原位置、物理位置、大小、SHA-256、处理原因、替代物和卷内路径。首次传输出错的 Stages024 已隔离到 Incomplete，使用 Frames000 恢复对应 572 张图。
- 用 Python 3.11 在 Y 盘批次根运行 `python restore.py "Wardrobe20261226/Carry/Hand27"`，先预览目标，确认后追加 `--apply`。也可改用清单中具体文件路径。只还原缺失项，遇到已有文件或变化的联接即保留现场。恢复历史图册时同时选择相应版本的原图目录。宿主优先从项目内脚本重新生成，切勿将试制包直接覆盖正式包。
- 另有 26 个被替换、已排除打包的旧版袖筒和内衬经 AssetHygiene 核对后保存在同批 trash 下的 [FPSGAME_AssetClean_20261227](Y:/备份/FPSGAME_Wardrobe_20261227/trash/WardrobeHand27/FPSGAME_AssetClean_20261227/)。用其 `restore.py --dry-run` 查看后再按需要恢复。复做依赖 FinishR5 的历史工序时先恢复对应的两份内衬。保留同名命中 62 份和受跨盘目录联接保护的 30 份候选。未执行全项目清退或游戏打包。
- Git 发布为本任务文字源码、工具、技能、配置差量和制作记录。UE 二进制、图标原件、外置作者库、现场检测与个人环境文件由本机管理。共享主工作区存在并行暂存且相对远端落后，于同仓隔离索引按最新远端合成。保留远端使用的最高皮料档，不引入无关皮料升级。未建立整工程 NAS 快照。
