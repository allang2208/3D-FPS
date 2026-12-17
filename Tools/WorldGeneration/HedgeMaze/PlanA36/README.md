# T6 黑曜日晷中庭 · Blender 建模与布置提案

2026-12-16　[项目入口](../../../../Docs/Production/README.md) · [渲染与入口对照](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36/index.html) · [原概念](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36/00_Concept.png) · [制作与文件回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36/delivery.json)

## 交付

- [单体模型](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA36/HM36_ObsidianSundial.blend) 包含灯光棚、完整透视、铜环与石座近景、三个正交机位。计入地面时圈共 12 个部件，修改器求值后为 203,612 个三角面。6 张表面贴图已打包。
- [单体 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA36/HM36_ObsidianSundial.fbx) 仅导出日晷及地面时圈。米制，底部中心为原点，保留可独立绑定的材质槽。FBX 没有封装 Cycles 节点的完整表现。
- [庭院场景](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA36/HM36_Court.blend) 包含复用植被、藤门、石砖、火盆和 Blender 体积火焰，已打包 18 张贴图。[旧轴线研究版](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA36/HM36_AxisStudy.blend) 保留原轴线布局。检查时从两处入口之间的视线方向观察，场景空间参考 T6 的 8 × 8 格、3.2 米格长、9.6 米墙高与 1.6 米墙厚。
- 正式 UE 地图、模型包、[生成配置](../../../../Content/ColdSteelData/hedgemaze_catalog.json)和[生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp)未改动。当前仍是 V35 正式版。PlanA36 是独立 Blender 批次，未做 UE 导入、碰撞、日照驱动或玩法验证。NAS 待备份。

## 造型与布局

黑色四棱碑顶高 5.50 米，切面带少量矿脉。中心半径 1.898 米的铜环向一侧倾斜 32°，24 块弧板有四叶通孔、两组 I 至 XII 时标和 360 道实体刻度。承托架、轴向拉杆和柱身连接片独立塑形。八角石座每面 3 个下凹拱花，共 24 处。地面残缺刻圈单独成件。当前刻度用于美术表达，未按纬度或游戏时钟校时。

[原入口视角](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36/08_AxisBefore.png) 可见近端火盆遮挡石座。[对角布置](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36/07_Threshold.png) 使用同一入口相机，保持 4.2 米半径，将两只火盆所在直线绕中心转 −29°。Blender 平面位置约为 (−3.673, 2.036) 与 (3.673, −2.036) 米。两轮同时调整了局部灯光、藤门侧植被和细节，适合比较视线与遮挡。[俯视图](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36/06_Plan.png) 为说明门位，临时隐藏两条门顶树篱和开口上方部分叶簇。实际拍摄场景保存了门顶。

## 美术资产与复用

[输入文件全表](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36/HM36_Court-sources.json) 包含 34 个现有 FBX 和 18 个表面文件，多数是不同株形、叶堆和藤蔓变体。没有采购或下载新素材。

| 用途 | 现有库来源 | 本次处理 |
| --- | --- | --- |
| 铜环、支撑、铭钉 | LeatherQuiverBelt20261025 的 AgedBrass、OxidizedBrass，HillsVillageHighWall20261120 的 OilAgedBrass | 新建刻度、滚边、叶形通孔与铆钉，混合旧铜、磨亮边与铜绿 |
| 玄黑碑身 | Blender 程序材质 | 在局部三维空间生成矿脉和抛光层，避免转角断纹 |
| 石作 | V33 提取的 T_StoneSurface_00A 及迷宫石门柱底色 | 新台阶、三叶浮雕与潮气分层 |
| 铺装 | V6 Flagstone Chipped、Moss、Height4、法线 | 同坐标采样湿润、粗糙度和表面凹凸，未引入第二套砖缝 |
| 门与植被 | V11 藤门、V10 常春藤、V3 树篱、V22 叶簇、V29 地被 | 按本房间边界布置，背景植被采用现有分级几何 |
| 落叶和火盆 | V19 扫描叶片、V27 压实层、V28 叶堆、V35 Closeup 铁艺火盆 | 保留原模型，Blender 重新绑定着色，渲染使用体积火焰代替运行时特效 |

## 制作与检查

[主入口](build.py) 供 Blender 5.1 后台运行。传入 `-- model` 生成单体与 FBX，`-- final` 生成庭院及渲染图。设置 `T6_ORIGINAL_AXIS=1` 可切回轴线布置。几何由 [carve.py](carve.py)、[sundial.py](sundial.py)、[bearings.py](bearings.py) 生成，[materials.py](materials.py) 与 [court.py](court.py) 定义材质和场景，[render.py](render.py) 负责镜头、打包和导出。[inventory.py](inventory.py) 读取旧资产的原点、尺寸与 UV。[readback.py](readback.py) 重开交付的两个母版，[复查记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36/blender-readback.json) 显示日晷主体与刻圈的非流形边、面积极小的面和缺失贴图均为 0。没有检查全部庭院背景件的拓扑或在 UE 中读回 FBX。[gallery.py](gallery.py) 生成审片页。
