# T8 沉眠之庭 · 古树石榻 Blender R1

本轮只交付 Blender 主体、树冠和三张独立渲染。未改 UE 正式资产、模板池、生成器、地图或共享材质。此件为树篱迷宫石榻景观，未注册为可砍伐树。

## 资产与恢复

- [Blender 5.1 工程](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyRestR1/CanopyRest_R1.blend) 保留独立主体、四档树冠、三台相机及单独的 Studio 集合。默认渲染 LOD0。切换树冠时仅启用一个 Leaves 集合，同时切换视口和渲染可见性。Cycles 渲染材质含叶片镂空，实体视图不代表叶片边界。
- [源目录](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyRestR1/) 内 Original 为原始 GLB 的未改副本，Oak 存放工程树种 FBX、原纹理与离线枝叶数据，Maps 存放 R1 重排图集。[几何与相机记录](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyRestR1/CanopyRest_R1.json)。下载目录原文件不动。
- [正面](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Blender_R1/T8_01_Front.png) · [床尾](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Blender_R1/T8_02_Right_Foot.png) · [背面](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Blender_R1/T8_03_Back.png) · [三张原图](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Blender_R1/T8_CanopyRest_R1_Renders.zip)
- [工作批次与渲染日志](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyRestR1/) 只作复现参考。版本以源目录 CanopyRest_R1.blend 为准。

## 造型与用色

沿用参考图中两层石基总长 5.10 米的暂定比例，单位米，Z 向上，前面朝 -Y，落点为石基底面中心。原 GLB 单套 4K 基色、法线、金属粗糙贴图随主体保留。按位置连通性识别 UV 縫，保留最大连续主体，清除其余 1,622 个分离片段，包括悬浮叶屑和游离断枝。保留 Meshy 原件的双面垂毯，修正上表面串色、织物反光、树皮及末枝净空。主体由 173,701 降至 166,073 三角面。

花园取色使用同项目 [T5 R5](../WhisperGarden/Bloom/Overgrowth/LeafMatch/README.md) 实际墙藤的 149,440 个叶面采样点、V10 HangingIvy BO 以及 [PlanA49 的 Spray 色彩函数](../PlanA49/spray.ush)。A53 的墙叶引用该着色配方。按干燥条件取色与亮度分布，保留英国栎自身叶脉和细节。室内棚光与游戏天气、曝光、叶片透射会有差异，未进行 UE 实景颜色验收。

从 /Game/Megaplant_Library/Tree_English_Oak 的独立副本提取 Sub_Branches_G、I、J、K 与叶片 CA、NT，按其 3D 分布、叶形和 UV 重建。近景每叶 2 或 4 三角面，节点、背面与远端重新布枝。远景烘焙同一枝簇的三个方向。主体与树冠分离，叶片分布在制作期确定，并无逐叶运行对象。树冠四个层级均为 2 个材质槽。树干与石榻主体另用一个材质槽。

| 树冠 | 三角面 | 同主体合计，不累加其他档 |
| --- | ---: | ---: |
| LOD0 | 55,470 | 221,543 |
| LOD1 | 19,976 | 186,049 |
| LOD2 | 8,556 | 174,629 |
| LOD3 | 2,732 | 168,805 |

树冠保存 GardenTint 顶点色、叶面 UV 及 Wind 权重。权重供后续叶尖风动使用，本次静态渲染未驱动风。LOD 为独立源网格，游戏端距离切换、材质转译、Nanite、碰撞和耗时仍属于后续接入工作，不能由三角面数推算帧率。

## 制作入口

后台 Blender 5.1 用环境变量 T8SRC 指向源目录、T8WORK 指向本批次、T8OUT 指向输出目录。只重出图时使用 render.py，按文件中三台相机的分辨率渲染。重制另起版本目录，沿用 Original 与 Oak，donor.py 从真实枝簇和墙藤提取数据，随后在外部 Python 依次执行 oak.py、proxy.py（参数为源目录和批次目录），再在 Blender 后台运行 make.py。构图、清网、材质和树冠生成分别见 studio.py、surfaces.py、grow.py。extract.py 只供隔离宿主导出枝叶原件使用，不能在主工程执行。
