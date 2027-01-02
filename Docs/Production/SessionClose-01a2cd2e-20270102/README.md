# 一月制作源与开发收尾

## 现役入口

- 以[唯一制作源索引](../../../SourceAssets/ProductionMasters_20261228/)按分支选择现役配方。[制作与恢复工具](../../../Tools/AssetHygiene/SourceConsolidation/)按分支读入独立工作目录。高密度母版、编辑稿、受许可素材和打包数据仍需已登记的本地资料。Git 不含完整资产库，不能据此独立复建全部内容。
- [正式台账查询](../../../Tools/AssetHygiene/CloseoutBoard/README.md)先查已完成、在办、受阻和保护范围。单独的历史匹配不会产生新任务。工作簿、历史卷地址、原始回执、交接清单和角色身份信息留在本地。
- 本会话按收束表核销 384 项，四份位面集市大厅 V36 至 V39 旧存盘仍保留。M24 历史备份按原决定暂缓。已转存的 62 项和另 50 项按原卷指纹核对并登记，目录与卷数分开统计。
- 版本库的制作索引省去私人归档位置和仅本地可用的证据字段。归档、批次登记和手动退役工具不随包分发。弓箭索引依赖只保留读取功能。发布分支按 Git 行尾格式存储，核对生产文件原始字节须用本地正式回执。

## 201 轻机枪后握把

[参数](../../../Tools/Weapons/QJB201Balanced20270102/edition.json) · [保护与误差](../../../Tools/Weapons/QJB201Balanced20270102/near.json) · [离线复建](../../../Tools/Weapons/QJB201Balanced20270102/rebuild.py) · [UE 保存读数](../../../Tools/Weapons/QJB201Balanced20270102/saved.json) · [专用包换版](../../../Tools/Weapons/QJB201Balanced20270102/migration.json)

本次只更新独立均衡后握把。LOD0 从 427,285 减至 133,979 个三角形，远档为 53,591、20,096、7,369。正常装配优先使用已有的 UGR2 共用握把，保留逐枪握姿与安装变换。不能据此推算正常装配的帧耗收益。UE 近零切线和副法线提示仍需实机观察。

从已配置的数据根取用 `ArtProduction/SourceAssets/Weapons/QJB201Balanced20270102`。高密度输入和局部保护点为复建所需，Production 下是同一版的可编辑模型和派生输出。使用 `rebuild.py` 指定全新输出目录。已保存成品不得用历史整组安装器或过渡版发布脚本重放。

## 地牢、技能与网格

- 蓝晶骑士预加载改用冰墙现役 SlamV3 特效。地牢宝库由服务器限时放行，同步碰撞、导航和内箱交互。客户端负责表现，晚加入不补播历史爆炸。主客机需要同版。未在本轮重新运行游戏、联机或画面测试。
- [160 件引擎读数](../VaultMeshReview20270102/mesh-summary.json)与[覆盖材质](../VaultMeshReview20270102/effective-slots.json)对应[后台只读脚本](../../../Tools/AssetHygiene/VaultMeshReview20270102/read_meshes.py)。原磁盘标签为零的 160 件均读得有效几何。默认材质需要复核的 19 件按使用方分开记录。未切换 Nanite 或批量重存网格。
- 远端基线缺少部分事件、手臂实现或相同版本的旧制作入口。详见[补丁适用范围](../../Publication/SessionClose-01a2cd2e-20270102/README.md)。这些差分留作集成，不能当成主分支已经包含相应功能。

## 本地恢复与移交

制作源沿用已有正式索引。临时试制、制表快照、预览和发布工作区由用户在各实盘的本批 trash 中处理。批次名为 `SessionClose-01a2cd2e-20270102`，逐件来源、目的、SHA-256 和身份核对记录保存在数据根的 `ArtProduction/StorageLayout` 同名目录。未为此次手动移交新增 NAS 副本。
