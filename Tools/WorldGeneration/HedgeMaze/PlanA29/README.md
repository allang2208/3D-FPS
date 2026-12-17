# 树篱迷宫 V29 · 林下草圃与枯叶调色

2026-12-15　[制作索引](../../../../Docs/Production/README.md) · [V28 基线](../PlanA28/README.md) · [同机位对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA29/index.html)

## 从截图到布置

原场景在一圈石沿内使用独立泥床和榛树，较大的灌木之间缺少接近地面的植被。保留 V24 泥床、树篱、原榛树主株和 V28 积叶轮廓。降低额外小榛树出现概率，从 43% 调到 18%，腾出的低层空间用于贴地草本。

- [草圃生成](../../../../Source/FPSGAME/Dungeons/HedgeMazeUnderstory.h)由 [地牢生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 在地表和路沿就绪后调用。所有随机种子共用此路径，抽样流独立于地牢布局。地表小草采用 7×7 抖动候选，较高植株采用独立 4×4 候选。跨块连续的斑块控制种类、株高和空地，按泥床实际三角面插值落根。石沿前低后高，靠近门口避让，墓园石棺旁只放低草。
- [模型源](build.py) 由弯曲叶片、连接枝梗和可变株型组成。八款分别为低矮丛草、莎草、酢浆草状地被、宽叶草本、两款蕨类、带穗草和少量白花。第二轮给五种组合补低矮走茎，收敛蕨叶亮度。沿用原有 V10 扫描叶片的表面信息和 V22 单叶轮廓数据。没有修改丘陵共享植物和全局调色。固定前庭使用四个独立分块，地形投射共 272 簇，避让凳脚、石钵和方尖碑。
- [材质](herb.ush) 依据根部、叶尖、叶龄和天气区分层次，风动限制在草尖。动态部分为 8 个无碰撞、无动态投影的 HISM 池，分层剔除范围 23.5–37.5 米，所有新组合均有 3 档模型。专服跳过纯装饰，未增加逐株 Actor、Tick 或射线检测。新增植物会增加几何和着色成本，未测 GPU 帧时间。

## 落叶校色

[项目色阶标准](../../../../Docs/Art/prop-color-contrast-standard.md)没有独立的枯叶分类，本批按有机摆件处理，采用工程入口与标准正文交集的线性亮度中位数 0.08–0.24，并保留枯叶的干燥材质响应。V28 已通过专用材质对单叶和压实层做过二次调色。原始扫描亮度、叶龄着色、顶点遮蔽和湿度连续相乘，最终暗部偏重。本轮直接调整迷宫叶材质的线性输出，不改曝光和玩家后处理。

[采样](leaf_input.py) 按原网格三角面积抽取叶面 158370 点、压实层 105544 点。用 [原输出计算](leaf_math.py) 与 [新曲线](grade.py) 估算源贴图、UV 及材质参数在干湿两端的响应，采用 2.2 转换和 Rec.709 亮度。[数值明细](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29/leaf_levels.json) 为离线材质估算，未包含 GPU 纹理压缩、视差位移、灯光、相机曝光或屏幕色调映射。

| 指标 | V28 干燥 | V29 干燥 | V29 湿润 |
| --- | ---: | ---: | ---: |
| 线性亮度 P50 | 0.0480 | 0.0908 | 0.0870 |
| 线性亮度 P95 | 0.1001 | 0.1475 | 0.1428 |
| sRGB 明度 P98 | 0.4515 | 0.5021 | 0.4944 |
| 饱和度 P50 | 0.4435 | 0.3763 | 0.3763 |
| 粗糙度跨度 | 0.3540 | 0.4753 | 0.4685 |

## 制作与恢复

- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA29/) 包含 Understory.blend、Meshes、beds.json、kit.json 和 LeafSamples.npy。[正式入口](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 对应 D:/FPS3D/FPSGAME/Content/，实际位置 F:/FPSGAMEData/Content/。新增 /Game/Dungeons/HedgeMaze/PlanA29/ 的 12 个网格及 1 个材质。原 /Game/Dungeons/HedgeMaze/PlanA28/Materials/M_HM_A28_DryLeaf 保留路径和全部绑定。固定前庭保存到 /Game/GameMaps/Design/L_HedgeMaze_Subject。
- [独立制作宿主](stage.py)使用 Work/HedgeMazeCamp/A29Stage，单独复制地图、配置和待调叶材质。Blender 5.1 运行 build.py 与 leaf_input.py，外部 Python 运行 grade.py，UE 5.8 后台运行 author.py 和 level.py。stage_catalog.py 合并地被资产路径。增量 [FPSGAMEEditor 构建](../../../../Saved/BuildEditor/build-20261215-193608.log)后同步宿主模块。warm.py 在独立副本按相同灯光和机位离屏检查。日光种子 32861 对比 17 组，含模拟手持暖光。黄昏种子 73109 另检查 9 个视角。未实测联机、游戏内动态天气及帧率。
- [批次](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29/)含 Before、网格、LOD、材质量测、地图和发布回执。按原件差异恢复 V28 地图、目录、叶材质和生成器，撤下本轮的 HedgeMazeUnderstory.h 接入并重编译，保留后来改动和原资产。NAS 待备份。
