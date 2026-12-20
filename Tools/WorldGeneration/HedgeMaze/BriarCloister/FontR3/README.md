# T2 哭泣荆棘回廊 · 八角石盆 R3

遵循[工程制作目录](../../../../../Docs/Production/README.md)和[入盘规则 4.1](../../../../../WORKFLOW.md#41-存储分配与文件操作边界)。

- 外置源目录 `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BriarFontR3/`。保留可编辑 BriarFontR3.blend、SM_BC3_Font.fbx 和 SM_BC3_Band.fbx。逻辑入口为 SourceAssets/HedgeMaze/。
- 独立制作宿主为 `F:/FPSGAMEData/ArtProduction/HedgeMaze/20261219-BriarFontR3/`。从宿主 Content/Dungeons/HedgeMaze/BriarFontR3/ 恢复同名正式包，其他依赖仅为制作时读取的副本。水面绑定来源见 water-binding.json，石盆和铜件的导入回执见 saved.json。
- 正式包为 `/Game/Dungeons/HedgeMaze/BriarFontR3`。目录键 bc1_font 与 bc1_band 使用 R3 的 SM_BC3_Font 与 SM_BC3_Band。回退仅恢复 Before/hedgemaze_catalog.json 的这两个键。原 R1 包和其他主题共用的材质保留。
- 以 BC_STAGE、BC_SOURCE、BC_RECIPE 分别指向制作宿主、外置源和本脚本目录。在工程根运行 Python stage.py。Blender 后台执行 font.py，末参数为外置源目录。UE 5.8 独立宿主使用传统 FBX 厘米导入与 D3D12 SM6 PythonScript commandlet 执行 import_ue.py。仅发布 R3 子目录。

## 石作与水体

石盆顶高 90 cm，最外径 280 cm。16 段压顶石采用实体接缝、圆角与缺口，八面各有两孔盲尖拱、内凹四叶纹和花心。底部嵌入地面，外壁用高低线脚分层。UV0 是石面纹理坐标，UV1 记录部位及棱边磨损，UV2 写入局部高度与采样遮蔽。采用迷宫 T3 石灰岩和苔藓纹理，磨损与水痕跟随石盆轮廓。T4 青铜纹理用于嵌线、铆钉和叶形饰件。浸水面以下以深浅两色石材镶拼，保留原八角 UCX 和整盆 HISM 碰撞分工。

`bc1_water` 继续使用 `/Game/Dungeons/HedgeMaze/BriarCloisterR1/SM_BC1_StillWater`。T2 是独立水面槽 0。原始 MI_HM_A32_ClearwaterFont 的制作来源见 [PlanA32/water.py](../../PlanA32/water.py)。默认游戏渲染路径由 [ClearwaterRain.cpp](../../../../../Source/FPSGAME/Water/ClearwaterRain.cpp) 选用 MI_CWR_Basin，由 [RiverPilotFXSubsystem.cpp](../../../../../Source/FPSGAME/WorldGeneration/RiverPilotFXSubsystem.cpp) 以实际实例注册。水位 Z84、盆底基面 Z76、交互轮廓半径 118 cm。-CWLegacy 或 -CWSamplesOnly 会跳过雨天替换。此版本未引入跨廊主拱、翡翠泪滴或落水触发器。
