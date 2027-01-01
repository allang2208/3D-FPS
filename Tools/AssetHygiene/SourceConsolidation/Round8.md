# 第八轮制作源收束 · 2026-12-31

[制作索引](../../../Docs/Production/README.md) · [Y 盘独立备份](Y:/备份/FPSGAME_Consolidation-20261231_1235/) · [F 盘核对记录](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1235/) · [逐项汇总](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1235/completed.json)

本批 `Consolidation-20261231-1235` 只整合下列 18 个目录中的重复内嵌图像。可编辑场景仍使用原文件名。按实盘分别复用 `SourceAssets/ProductionMasters_20261228/Textures`，各自保留网格、姿势、材质槽、图像色彩空间、相机和动作分支。未改游戏资产、数值、存档、AKM/A762 系列或其他武器母版。没有启动 UE 或运行游戏。

| 集合入口 | 实盘 | 更新 / 原有场景 | 图像引用 | 复用已有 / 新增原图 | 制作源净减 GiB |
|---|---|---:|---:|---:|---:|
| [地牢](../../../SourceAssets/ProductionMasters_20261228/Editions/FacilityRoomsCollection_20261231.json) | D | 38 / 48 | 1,178 | 49 / 33 | 3.100 |
| [刀剑](../../../SourceAssets/ProductionMasters_20261228/Editions/BladePartsCollection_20261231.json) | D | 47 / 47 | 651 | 37 / 72 | 2.419 |
| [三只首领](../../../SourceAssets/ProductionMasters_20261228/Editions/SlagFurnaceHeQueCollection_20261231.json) | D | 45 / 51 | 172 | 0 / 14 | 1.487 |
| [学徒法杖](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/ApprenticeStaffCollection_20261231.json) | F | 27 / 31 | 111 | 0 / 15 | 0.726 |

原始范围包括小工程和原有备份。157 份改动工程的 2,112 处图像引用共用 220 张原图。原场景分配 14,834,536,448 字节，新场景、新图片、恢复配方和索引分配 6,533,509,120 字节。逐文件净减 8,301,027,328 字节。计入本批工具、说明和回执后，D、F 工作盘合计净减约 7.72 GiB。工作副本另计，不把本轮临时文件或同盘隔离当作净收益。

## 版本与边界

- **地牢**　员工生活区 11、生态区 6、焚化大厅 9、房间内装 2、大气场景 3、首领厅 3、隔离病房 4。保留生态 V6 清单和 V7 场景、书柜接缝、咖啡机、病房门窗和各版容器。员工区的 `catalog.json` 与 `modules.json` 继续供车站、医院、货仓读取。地牢内装随取 33 张既有外链图。10 份没有切换，其中 TilePolish 历史场景和病床、输液架、医疗推车底稿共 4 份外链未能在同一独立输入集中解析，原位保留。详见 [地牢清单](F:/FPSGAMEData/ArtProduction/StorageLayout/Consolidation-20261231-1235/Dungeon/proof.json)。
- **刀剑**　唐刀 21、玄螭镇岳 14、共用剑首图标 6、共用剑柄 6。斩马刀读取的刀身、BladeV3 长度参考、不同武器的握柄端面与剑首图标部署文件保持各自路径。唐刀 SurfaceV2 两份工程共 6 个绝对引用改为相对引用，原有三张外链纹理按原内容随取。保留原作者修订和装备图标。
- **首领**　百目炉渣、焚骸、合阙各 15 份。保留百目炉渣供 M07 与焚骸使用的动作参考、供 M10 使用的烟雾着色器、三只首领的骨架及受击、连招、死亡等差异。已有硬链接、6 份独立小工程和不同版本的尸体输入保留。
- **法杖**　旧制作链 23、12 月升级版 1、图标 1、杖首改造 2。保留元素、水晶、握姿、符文、杖首、独立图标相机和原 D 盘联接。`QuartzTransparencyRestoreV29/Before` 下两份恢复场景、V33 水晶和 StormCore V5 留原位。八个现用外链文件随集合取出。

独立同内容文件中，具备独立写回需求的导出图、历史参考、前后对比图和二进制修正数据保留各自实体。第二批地牢场景、腰带、G18/X13 与其余候选不在本轮范围。

## 使用与恢复

1. 日常取用从工程根执行以下示例。目的目录必须全新。每个集合使用表中 JSON 的文件名去掉扩展名，整套取出后按 `groups` 和 `primary` 选分支。集合不传 `--group`。需要改动共享图像时，在工作副本中另存图片并重新指定纹理。

   ```powershell
   $tools = 'Tools/AssetHygiene/SourceConsolidation'
   python -B "$tools/checkout.py" FacilityRoomsCollection_20261231 Work/Rooms-R8
   python -B "$tools/checkout.py" ApprenticeStaffCollection_20261231 Work/Staff-R8 --source-root F:/FPSGAMEData/ArtProduction/SourceAssets
   python -B "$tools/restore_collection.py" FacilityRoomsCollection_20261231 --root Work/Rooms-R8/SourceAssets --out Work/Rooms-R8-Packed
   ```

2. 原始包与新母版分别在 Y 盘的 `Dungeon`、`Blades`、`Bosses`、`Staff` 四个目录。每组的 `Originals.zip` 存放原版完整目录，`Inputs.zip` 存放配套工具、供体与正式基线快照，`Master.zip` 存放能独立取用的新集合、依赖、配方与证据。各包的 manifest 和 verified 文件分别记录成员散列、文件身份、数据流与回读结果。需要原始压缩包字节时从 Originals 按成员名恢复，另取 `__streams__` 对应记录。先在新位置解出并核对，保留硬链接分组和后来修改的正式文件。
3. 用 `restore_collection.py` 重建的是原始解压数据流。唐刀两份原工程中的绝对引用也会复原，迁机优先取可编辑版。本轮在独立目录比较时，对这两份已核对原始数据流的参考副本按 `rebase` 登记重定位外链，未改原图。其余场景直接从独立副本重建并打开。
4. 每份替换工程在 Blender 5.1 禁用自动脚本下独立打开可编辑版、重建版、正式落盘后再次取出的副本，比较图像解码、层级、网格规模、骨骼静止矩阵、动作轨道与关键帧、材质节点、相机和场景时钟。游戏导入、打包与画面效果不在此次验证范围。20 份未替换场景不计入通过数。

[本批处理工具](Round8/) 留作方法和清单依据，包含本批固定边界。后续变更应重新盘点，勿重跑历史切换命令。
