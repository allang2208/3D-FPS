# 树篱迷宫 · 方案 A 庭园基础层 V19

2026-12-15　[制作索引](../../../../Docs/Production/README.md)　[源库说明](../../../../SourceAssets/HedgeMaze/README.md)　[方案甲原图](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-ArtDirection-v1/A-SplitCourt.png)

本次沿用 V18.1 的房间与 V5.3 的隐藏通道。地面部分以现有 3.2 m 格和 9.6 m 树墙为基准。只调整主迷宫地表花园的场景外观，保留旧墙芯、门洞、铁栅行程、土床、首房摆件和原有区域边界。方案乙及其余主题房的专属建筑未在本批制作。

## 资产

| 层 | 做法与入口 |
|---|---|
| 叶片 | 两款墙片保留 V18 的黄杨底层与枝梗，在剪口外增加弯曲叶簇。冠部增加独立嫩梢和局部悬藤。新网格在 `/Game/Dungeons/HedgeMaze/PlanA19/Meshes`，用 UV1 标记整组枝叶，按实例选择疏密。 |
| 藤门 | V11 的木拱和原门柱保留。覆叶网格增加垂藤及门头轮廓。按分流庭院坐标限定左回钩、中双股、右扇枝，其他房间只使用常规覆叶。 |
| 石板 | 在 `M_HM_V6_FlagstoneRelief` 的四组 POM 采样之后加入边缘磨耗、雨湿、浅色环带和三路分带。房间中心及格宽由生成器传给材质参数 `HM19_SplitOrigin`。侧门仍位于第 6 格的南北边，正门在东边。 |
| 地缘 | 路缘局部 +X 朝石板。加卷曲落叶，保留原 V13 路缘的简化碰撞。初入回廊用实际 V6 石面投射生成无碰撞落叶。未改变土床、高度场和导航宽度。 |
| 建筑与照明 | `M_HM_V8_GothicStoneV32` 结合新苔岩扫描、接缝积湿和雨痕。原 `M_HM_V7_BoxwoodMantle` 统一冠层与墙脚色阶。共用 `/Game/Weather/Materials/MPC_FPS_Weather` 的 `WeatherWetness`。门灯取消体积散射，缩至 9.3 m 半径，分流钵增加一盏无影冷色补光，沿用距离休眠。 |
| 地图 | [迷宫目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 的 5 个键接入随机区。[生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 不改变布局随机流。静态 `/Game/GameMaps/Design/L_HedgeMaze_Subject` 保存 492 块墙片、83 个墙顶、3 处藤门覆叶的重新绑定和一层 `HM_A19_EntryDrift`。 |

## 原件与重建

制作源根为 [PlanA19](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA19/)。映射见 [sources.json](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA19/sources.json)。本批从 Fab 下载 Quixel Megascans 的 [Assorted Dried Leaves](https://www.fab.com/listings/4480baf1-31dd-4f70-b3be-f955c54af19e)、[Hanging Vine](https://www.fab.com/listings/1f72cba2-ec6e-40b6-a4ea-94b1aa010833) 和 [Mossy Rock](https://www.fab.com/listings/3c0071db-1a9f-4fca-9022-6a2270348404)。原图保存在本地，派生颜色、法线强度、粗糙度和植被透光在材质中处理。黄杨贴图与 V11 树皮沿用工程已有源。

1. 运行 `source.py` 取免费原件，`prepare.py` 生成图集岛和亮度资料。Blender 5.1 后台运行 `build_kit.py` 与 `entry_litter.py`。本批的网格源为 `Meshes/*.fbx`，另需保留之前各版 FBX、黄杨和藤门材质。
2. 在 UE 5.8 依次运行 `import_scans.py`、`materials.py`、`meshes.py`。首步保留旧材质图，后两步在接线完成后编译材质并导入网格。保留 `original_*.json`，本批重建使用其中的原始材质代码。大批网格保存分开执行，避免与编辑器正在修改的包冲突。
3. 按 [mesh_import.json](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA19/mesh_import.json) 配置同名目录字段。在 `FPSGAMEEditor` 构建完成且交互编辑器未占用项目时，通过无界面 Python commandlet 运行 `entry.py`。该步只处理指定地图，发现地图已在其他批次被修改会暂停写入。重做入口落叶 FBX 时需把新版单独重导到对应网格。
4. [保存回执和版本前副本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA19/) 包含 `texture_import.json`、`materials.json`、`mesh_import.json`、`entry.json`。源根 `PlanA19` 内保留此次取回的三份原始压缩包与制作数据。原件不单独公开发布。

## 恢复边界

[Before](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA19/Before/) 保存本次更改前的三份材质（`Dungeons/HedgeMaze/Materials/`，相对 Content）、地图与目录（`Content/…`）、生成器（`Source/…`）。回退时按槽位和代码片段合并，若有后续并行修改，保留新版差异。新建包均在 PlanA19 命名空间。主神空间喷泉原包、丘陵地图与其他地牢未写入。NAS 待备份。

历史记录见 [FPSGAMEEditor 构建日志](../../../../Saved/BuildEditor/build-20261215-104212.log)。只执行了制作、导入保存与必要构建。游戏、多人、实景视觉和性能均未验收。
