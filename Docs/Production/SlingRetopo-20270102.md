# 简易斜挎包 · 分区重拓扑与四级 LOD

本批 `SlingRetopo-20270102` 对应 `WR-SIMPLE-SLING-BAG-LOD-R01`，接续[穿戴恢复目录](../../SourceAssets/ProductionMasters_20261228/WearableEditions/ue_simple_sling_bag/index.json)和[手工分级记录](../../SourceAssets/Wardrobe20261226/Hand27.md)。仅发布两个刚体网格。新包、发布回执及 FBX 以上述新批次为准，旧版的几何数据供追溯与原始输入使用。

## 佩戴与掉落

- [两种体型的穿搭表](../../Content/ColdSteelData/player_body.json)按各自的默认上身及 14 个上衣入口选择 30 条背带。Jason 和 Kaitlin 都使用 `rigid_pack.mesh` 挂接 `SM_Carry_SM_SimpleSlingPouch`。佩挂包体通过工程 Content 联接及 Carry20261226 的内层联接落到 D 盘。
- [物品](../../Content/ColdSteelData/items.json)标识 `ue_simple_sling_bag`。掉落及完整背带陈列走 `world_static_mesh` 对应的 `SM_SimpleSlingBag`，实盘在 F。专服使用原来的独立拾取盒。本轮不更改扭摆参数、支点、绑带蒙皮、骨架、材质、贴图、图标、背包容量或网络协议。
- 三十条背带的近景均为 3,444 个三角面，已有三级分段。保留基线贴身走线、卡扣和骨骼权重，避免无收益的重绑。每条的当前原包散列及实际入口在[角色路由凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingRetopo-20270102/Routing.json)中。不同穿法互斥。

## 正式结果

| 用途 | 改前 LOD0 三角面 | 现役 LOD0 / 1 / 2 / 3 三角面 | 改前 LOD0 顶点 | 现役各级渲染顶点 |
|---|---:|---|---:|---|
| 随身包体 | 427,659 | 101,029 / 42,521 / 16,515 / 6,415 | 1,277,698 | 71,796 / 31,646 / 14,987 / 6,948 |
| 掉落及陈列 | 131,000 | 87,474 / 32,398 / 13,434 / 5,344 | 89,994 | 71,487 / 28,266 / 13,439 / 6,232 |

两件的切换屏幕尺寸为 1 / 0.295 / 0.116 / 0.044。四级均保留原有分区。包壳与展示件沿用各自的包围盒、原点与碰撞策略。展示原包的边界略宽于原 LOD0，重建时保留该宽度用于拾取与陈列。姿态绑定和房间内的动态碰撞继续由原代码处理。两份包合计从 67,918,121 字节降至 16,142,253 字节。

[Blender 分组导出](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/groups.py)将原角法线和重建切线写入两份四档 FBX。独立重建八个级别的位置、三角面、法线、UV、切线、副切线共 48 组数组一致。首版未通过 FBX 解析，逐档覆盖旧网格的尝试在写入前中断，原件散列均未改变。正式版在[独立内容工程](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/fresh_host.py)整组建立，处理显示边界后再设置屏幕尺寸。经过[写入保护](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/publish.py)核对新旧包及编辑器状态，随后在一个窗口内按物理盘替换并从正式工程重载。模型路径不变，重新导入改用 Game 下的 LodGroup FBX。旧版依赖记录还保留在历史回执中。

## 重建与恢复

佩挂包体的原顶点在相邻三角面间存在大量独立切线。重建以原控制点、角法线、UV 和镜像手性分区，屏蔽材料交界和各主要连通区的外形极值，锁住两个封合接口和接口附近 1.55 mm 的布料。近景保护边界。小件若因简化被整件吞掉便还原该连通区。四档都保留 1,030 面的缝合区。使用原角法线与 UV，按同一控制点、法线、UV、手性及材质聚合面角加权切线并正交化，配合 Blender 原生 FBX LodGroup 输出。沿用传统四档，适用于随背带移动及物理拾取。

- [正式分档 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Equipment/SlingRetopo-20270102/Game/) · [制作配方和分区读数](F:/FPSGAMEData/ArtProduction/SourceAssets/Equipment/SlingRetopo-20270102/Game/groups.json)
- [独立导出](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/rebuild.py) · [面角整理程序](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/author.py) · [约束简化程序](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/panels.mjs)
- [UE 入库](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/install.py) · [保存后回读](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/read_saved.py) · [实际包记录](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingRetopo-20270102/Official.json)
- [Y 盘分卷](Y:/备份/FPSGAME_SlingRetopo-20270102/) · [解压至空工作目录](../../Tools/AssetHygiene/SourceConsolidation/SlingRetopo/recover.py)

在 FPSGAME 根目录用 Python 3.11、NumPy、SciPy、Node 和 Blender 5.1 随附的 FBX 编解码模块执行下列命令。每次选用新的工作名。

```powershell
$batch = [Guid]::NewGuid().ToString("N")
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SlingRetopo/rebuild.py $batch
```

离线程序取用物品专属 WearableEditions/Models 内两份压缩源和本批指定的 meshoptimizer，先释放到 Work 中独立制作。保持生成文件名和模型顺序。现有 UE 入库只允许全新隔离宿主中的候选制作，正式切换只允许原基线的单次提交，禁止重放。早期 Prepared 及 PreparedNative 卷为中间历史输入，不作为生产源。后续换版先更新清单和消费者，再为新批次另走 V4.2 持票入库。恢复时只从 Approved 取用新包，Baseline 保留换版前的两份旧包，Inputs 保留母版和依赖。重放历史版本不能替代现役资产。

本轮未运行游戏、画面对比、主客机实测或 GPU 性能采样。