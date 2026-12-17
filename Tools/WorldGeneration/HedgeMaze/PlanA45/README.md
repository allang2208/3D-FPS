# V45 · T3 沉陷圣泉墙面叶片位移

[制作索引](../../../../Docs/Production/README.md) · [原墙体及端部尺寸](../PlanA44/README.md) · [参数与原件对应](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA45/settings.json) · [发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA45/published.json)

## 制作范围

- 沿用 [迷宫目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 的 spring_run44、spring_turn44、spring_portal44 三个键，分别指向新的 SM_HM_A45_Run、Elbow、Portal。原 44 版网格保留，复制到新目录后只换表面材质。所有 T3 都通过同一生成逻辑加载，包含一体门套两面和与之连接的首段短墙。普通门样件、其它房间、原墙冠、垂藤、藤门和碰撞不变。
- [底材来源](../acquire_and_calibrate_v3_assets.py) 为项目既有 Creeping Fig ompjC0 扫描。复用 T_HMV3_hedge_fig_rich_BC、N、ARH 和 V44 烘焙的 T_HM_A44_Yew_BC。ARH 的 R、G、B 分别存遮蔽、粗糙度和归一化位移高度。每米采样 0.42 次，V44 底色每幅包含两个重复单元。
- [offset.ush](offset.ush) 用同源高度的低频层生成沿法线的静态顶点位移。直墙收边、圆角两端、门套两侧、走廊接头、底部和顶端使用局部空间衰减。栅门通行范围和拱底不做顶点外扩。
- [relief.ush](relief.ush) 对近处叶片做分步视差和两次区间细分。只在主投影稳定的区域做高度搜索，掠射角和投影过渡处降低偏移。各通道共享命中点及原始纹理梯度。三轴投影改善原来沿 X+Y 采样在弯角和拱底的拉伸。雨天继续响应天气参数。

| 材质实例 | 叶簇顶点位移上限 | 近景视差深度参数 |
|---|---:|---:|
| MI_HM_A45_Run | 1.65 cm | 3.00 cm |
| MI_HM_A45_Elbow | 1.22 cm | 2.55 cm |
| MI_HM_A45_Portal | 0.93 cm | 2.35 cm |

视差深度控制纹理搜索范围。视差从 240 cm 起衰减，到 870 cm 结束。视差不移动几何，也不会额外改变碰撞。若想压低近处叶片的凸起感，先调 LeafDepthCm。需要改变大轮廓时再调 ClusterOffsetCm，勿超过原接缝设计范围。

## 接入和恢复

[stage.py](stage.py) 创建 Work/HedgeMazeCamp/A45Stage。[author.py](author.py) 在该 UE 5.8 独立宿主保存一份父材质、三个实例、三份网格。[bind.py](bind.py) 写入三项目录映射，[publish.py](publish.py) 仅发布清单内的包和目录。正式包位于 /Game/Dungeons/HedgeMaze/PlanA45 下的 Materials 与 Meshes，正式 Content 联接 F:/FPSGAMEData/Content。未调整 C++ 或地图。

回退时从 [改前目录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA45/Before/Content/ColdSteelData/hedgemaze_catalog.json) 合并还原这三项绑定，保留其它并行修改及新增资产。尚未新增 NAS 快照。本批未运行游戏、拍摄或测试帧耗。进入迷宫后，单机或房主可输入 `fps.HedgeMaze.TeleportRoom T3` 到达圣泉入口。
