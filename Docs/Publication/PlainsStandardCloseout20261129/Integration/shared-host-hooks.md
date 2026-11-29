# 共享宿主集成挂接说明（`PlainsStandardCloseout20261129`）

遵循 `WORKFLOW.md §7–§8`，以下两份多会话并行共享文件在本地工作副本已完整接入并通过 `FPSGAMEEditor` 编译；因其中混有其他未合入 `origin/main` 的并行功能改动，本批发布按最小增量原则在独立说明中登记挂接点，不夹带无关会话代码：

## 1. `Source/FPSGAME/FPSGAME.Build.cs`（联机内容兼容性哈希）

在 `ConfigureHillsContentIdentity()` 中，将以下目录纳入联机内容哈希输入，保证主客端旷野地形、木桥碰撞、四主题 PCG 与 R6 Megaplants 依赖闭包版本一致：
- `Content/ForestPathStudy/VillageRegion/{RiverLake,RiverBridge,Plains,Themes}`
- `Content/Megaplant_Library/{Tree_English_Oak,Tree_Silver_Birch,Tree_Goat_Willow,Shrub_Beach_Rose}`（对应 `r6-megaplant-deps.json` 的 `93` 份依赖闭包）

## 2. `Source/FPSGAME/UI/ColdSteelWorldMapData.cpp`（M 键世界地图联动）

在本机工作副本中已接入以下 3 处草原/河湖/木桥地图展示钩子：
1. **动态地图范围**：`Bounds = ForestRegion.IsValid() ? ForestRegion->GetWorldBounds() : ForestVillageMap::Bounds()`（覆盖 `1024×2048 m` 东扩旷野）。
2. **三处地标标注**：
   - `HasRiverLake()` → `东溪木桥` `(5850, 57500)`
   - `HasPlains()` → `青原旷野` `GetPlainsLabelXYCm()`
   - `HasPlainsPonds()` → `镜影草池` `GetPlainsPondLabelXYCm()`
3. **草原开阔度着色通道**：采样 `ForestPlainsOpen`（`Reg->PlainsOpenWeight(X, Y)`），使 M 键地图无缝呈现有机森林-旷野边界与过桥草坪漏斗。

> 其余改动较小且无跨会话冲突的共享文件（`Config/DefaultEngine.ini`、`TemperateHillsStreaming.cpp`、`TemperateHillsWorld.h`、`ForestVillage.cpp`、`ForestVillageGrassCover.cpp`、`ForestVillageRegion.h`、`Docs/Production/README.md`）均已通过精确 hunk 重放干净合入本批提交，未夹带任何并行模块。
