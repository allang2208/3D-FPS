# 自动步枪生产源 · 五枪并行收束

批次 `RifleCloseout-20261231-2245`。只认各枪已写出的 completed.json 与台账结项状态。索引位于 `SourceAssets/ProductionMasters_20261228/RifleEditions`，FData 对应 F 盘 FPSGAMEData。枪身制作资料、正式控制器输入、共享设备和恢复记录分开维护。

| 分项 | 独立索引 | 需要保留的分支 |
| --- | --- | --- |
| AR03 | M4A1.json | R8，霜穹秘仪，能量加速 R6。R3 构造供 R4，旧出图只作对照。V10 裸手及认可手套不变。 |
| AR04 | HK416.json | Reworked，寂静猎手，液压重锤。保留 V10 到 V16 各层实际贡献及 12 月 30 日六件弹匣封补成品。不要再叠加同一修补。 |
| AR05 | QBZ191.json | RearGrip，黑曜 V5.1 与枪口修补，鳞甲 R3.1。Prow 的 UV、旧形面输入和 V5 仍为作者分支供体。旧包防并发比较使用原有 SHA-256 前置指纹。 |
| AR06 | M16A2.json | 原厂、晨曦裁决、星陨仪轨各六握法。以正式采集为准，保留 108 条后续定稿和 88 条棱镜修订。R3 挂座从 SK0 至 SK2 与 records.json 计算几何。 |
| AR07 | ASH12.json | Oden 原厂、蚀日 Signal、蔷薇线 Slim，标准与加长弹匣均保留。交接对应关系在 handoffs.json。|

## 正式输入与重建

在工程根使用 Python 3.11、NumPy、Pillow、Blender 5.1。执行 `python -B Tools/AssetHygiene/SourceConsolidation/Round18/export_current.py AR03 M4A1_Edit_01`。将 AR03 替换为表内编号，末尾指定未使用的 Work 目录名。离线重建不读取旧版、归档、隔离区、先前工作目录或 UE 正式包。正式制作输入在 F 盘 ArtProduction/SourceAssets/Weapons/RifleEditions。M4A1、HK416 和 QBZ-191 的 60 个共用声音输入以 M4A1 的 Sound 为准。分枪动作、枪身以及实际握法各自保留。

Models 由现役封补和合并后的 FBX 生成独立编辑场景。保留宿主的骨架、变形、材质槽和正式路径映射。Motion 的 NPZ 递交局部位姿、四元数、缩放和帧率。音频比较 PCM，图标比较 RGBA。当前整枪入口覆盖基础几何、采样动作、声音和图标。重导 UE 仍须沿用原包及制作链的 LOD、渲染、材质、动画通知、湿润、V10、枪身特效、碰撞等设置。不要直接用中间 FBX 替换原包。

作者源和过程对照见每枪回执中的 Authors/report.md 与清单。原厂或传说母版按各自作者入口编辑。最终网格和动作作为后续修订的输入，保留来源和分层编辑能力。HK416 使用已封补现役形状，未从缺失的封补前几何重新推算。ASH-12 保留现版棱镜指骨，不使用缺失的早期高精度模板替换。UE 仅后台读取，未发布、未运行游戏或视听验收。

## 归档和交接

F 盘 FPSGAMEData/RetiredSources/待转存NAS/武器/自动步枪 下按枪保留 Originals、Inputs、Master 及回读证明。每个项目独立归档，附加数据流按 manifest 还原。用户自行转存 NAS。逐文件核销记录在 ArtProduction/StorageLayout/RifleCloseout-20261231-2245 下。只允许从明确的隔离清单逐项人工清退。其他枪的已核准制作入口、共用输入、工作副本和正在编辑的文件均不属于本轮清理对象。
