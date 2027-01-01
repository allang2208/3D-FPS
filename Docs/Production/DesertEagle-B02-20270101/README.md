# 沙漠之鹰 B-02 · 标准动作源退役

2027-01-01 · [统一台账](../outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx) · [现役制作入口](../../../Tools/AssetHygiene/DesertEagle-B02-20270101/README.md) · [正式集合索引](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/DesertEagleCollection_20261230.json) · [恢复卷](F:/FPSGAMEData/RetiredSources/待转存NAS/武器/手枪/PI-HG04-B02-R01/20270101-1534/)

## 范围

本次仅承接 HG04 上轮未处置的五份完整工程。R7、R8、R9、R10、R11 标准工程和五份对应还原配方已逐一退出活动目录。旧 R11 装配脚本及两份历史组装脚本快照随原件归档。当前 R12 入口和两份说明原位更新。上轮已处置的 [HG04 导出件](F:/FPSGAMEData/ArtProduction/StorageLayout/PistolCloseout-20261231-2333/HG04/change-set.json)不重复计数。

R12 原本直接打开 R11，R11 打开 R10。当前由 R12 认可源提供七段动作与空仓拇指接触，脚本重新组成骨架 NLA 时间轴，再将 615 个检视修正帧逐一应用到每帧 1,144 个顶点，重新生成 R13。保留 R12 和 R13 两份认可成果。枪身上的 R11_CatchLift、手部校正键名等仍为有效通道。原制作记录、审片和历史发布清单不作为当前加载入口。

[HG04](../../../SourceAssets/ProductionMasters_20261228/PistolEditions/DesertEagle.json) 单持、左右手、双持、战术冲刺、Ferro 与金弹等正式路径不变。没有修改 AKM、725 等武器使用的 V9 基准、公共纹理、游戏配置或 UE 包。PKM 由其他会话负责。

## 重建记录

|阶段|输入与结果|
|---|---|
|[认可对照](Reference.json)|单独读取 R13 认可母版，提取网格、NLA、校正层和声音指纹。|
|[独立重建](Trial.json)|空目录仅提供 R12、时间表、检视修正数组、14 张共用贴图及两份程序。无旧工程、预制 R13、归档、工作缓存或隐藏回退。|
|[正式入口复取](official.json)|切换后的索引在另一空目录重组相同动作，输出几何 FBX、曲线流和两个可编辑 Blender 工程。|
|[旧路径断开后](post-switch.json)|移走旧件，再从正式入口生成、保存和复开。三个阶段的两个分支均与各自的既有认可签名一致。|

每版 193 个网格、58,397 个顶点、17 个动作数据块、7 段骨架轨、7 段手部校正轨、3 段机械校正轨、6 条嵌入声音。动作区间第 1 至 6,730 帧，180 Hz。比较的是网格与动作数据，以及形态键、贴图依赖、声音和时间轴，未要求 FBX 容器逐字节相同。另核对 [159 份保护文件](protected.json)。未启动交互编辑器、实机或重新导入 UE。

## 恢复和交接

- [三卷回读记录](archives.json)共 823 个成员，按卷计数。Originals.zip 保留改前集合、旧工程、还原配方和工具。Inputs.zip 保留关联输入及共用资料。Master.zip 保存新母版、重建工具和切换凭据。各卷关闭后读回成员、长度与 SHA-256，再次核对整包。当前批次留在 F 盘待用户转存 NAS。
- 按 [迁移映射](migration.json) 的 archiveMember 恢复。Project 对应工程根，FData 对应 FPSGAMEData。新版的四个候选文件以 changes 中的 target 为准。需要旧版时在独立目录恢复 Originals 和 Inputs，先校验两个卷和成员清单，不覆盖现役母版或台账。
- [旧件和改前入口](quarantine.json)共 17 件。[本轮临时工作副本](scratch.json)由同一任务产生，清退后保留日志与数值结果，不计入旧版释放量。五个旧工程约 1.45 GiB。F 盘同时保留完整备份，当前不能把工程移出量视作磁盘净增空间。
