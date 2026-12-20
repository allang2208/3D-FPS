# AKM 火长矛枪身系统 · R24 外观概念

2026-12-20。两套同机位 Blender 外观草案，供选型。现役游戏仍为 R23。未改动武器参数、动画、挂点、特效、UI 图标或 UE 资产。魔晶护盾不在本次设计内。

- [B 款主图和三个细节](F:/FPSGAMEData/ArtReviews/AKMIronSturgeon/R24_Concept_20261220/01_FireLance_B.png)
- [A、B 同尺度侧视图](F:/FPSGAMEData/ArtReviews/AKMIronSturgeon/R24_Concept_20261220/02_FireLance_AB.png)
- [B 款俯视、侧视与仰视](F:/FPSGAMEData/ArtReviews/AKMIronSturgeon/R24_Concept_20261220/03_FireLance_Views.png)
- [可编辑概念文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R24_Concept_20261220/FireLance_R24_Concept.blend) · [批次清单](F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R24_Concept_20261220/manifest.json)

A 款「赤脊」保留原来的起伏叠甲，增加红铜描边和六角石榴红晶。B 款「矛锋」以错开的酒红折面、暗槽和铜线从红晶向枪身前端收尖。两款均保留原有木托和弧形弹匣。方案名用于对照，游戏内名称不变。

## 制作与恢复

- 以 [R23 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R23_RailSeamPolish/AKM_RedRidge_R23_Master.blend) 和火长矛原厂木托制作源为依据。源文件保留，概念文件单独存放。Blender 默认显示 B 款，切换时在大纲中互换 A、B 集合的视图和渲染可见性，保留共用集合。
- 当前目录保存 concept.py、metal.py、orthos.py 和 board.py。Blender 5.1 后台载入 R23 后以 concept.py 生成概念工程和原始渲染，参数依次为工作、制作源、审查目录。board.py 排版三张图板。工作目录为 `Work/AKMIronSturgeon/R24_Concept_20261220`。图板的 HTML 和依赖图片在同一审查目录。
- 目前只确定了外观候选。碳纹、珐琅和红晶为 Blender 表现材质，折面与装饰件尚未完成游戏拓扑、贴图烘焙或动态避让处理。未启动 UE 或游戏。回到正式 R23 无需回退游戏包。
