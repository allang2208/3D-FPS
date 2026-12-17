# V53 隐藏石门收口与树篱分级

[制作索引](../../../../Docs/Production/README.md) · [发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA53/published.json) · [分级参数](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA53/settings.json) · [地图回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA53/map.json)

## 生成范围

- `fps.HedgeMaze.TeleportHiddenPassage` 对应隐藏地牢入口。原墙使用下方 640 cm 包围件与上方两块 320 cm 贴面。现在由 [生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 在两侧外线共用同一套门局部坐标，按隐藏门变换放置一件全高包围墙。未加载新包时保留原目录的分段回退。
- [模型](build.py) 在相邻树篱 X = −15.7 cm 处齐平，外端各有 7 cm 暗搭接。两侧向后收进石材，门楣上方过渡至原墙面，面板端点固定位移。石框内净宽 260 cm、净高 330 cm，墙内侧开口 268 × 334 cm。沿用原来的三块碰撞体，另合并上层两个墙芯为一个盒子。保留门扇、眼球交互和通道。
- 上沿、两侧斜面和过梁按种子添加现有叶簇、冠叶和垂藤。限制垂藤长度，保留门头轮廓。没有单独的 Tick、动态阴影叶层或新纹理。

## 叶片距离

[分级配方](ranges.py) 使用默认竖直视角 75° 和各模型包围盒半径换算 UE 屏幕阈值。四级网格目标为 40、52、64 m，三级为 40、64 m。缩放、视角和实例组包围范围会影响实际触发点。主墙普通法线与底色 40–52 m 过渡，原近距离高度采样范围不变。

| 部位 | 处理 |
|---|---|
| 墙面实体叶簇 | 66–74 m 逐渐缩入不透明墙面，80 m 剔除 |
| 短藤与长藤 | 78 m、92 m 剔除，贴墙遮蔽提前 9.5 m 逐渐淡出 |
| 攀枝与墙冠 | 80 m、112 m 剔除 |

投影阈值来自各自的网格副本。延长高精度覆盖会增加可见三角形数，保留 HISM 分组、手工 LOD 和末端距离剔除。无全局画质修改。固定入口由 [level.py](level.py) 修改原组件的网格、材质及剔除距离，保留原实例位置和遮蔽数据。场景中原有地面落叶和草圃距离保持原值。

## 生产与恢复

[stage.py](stage.py) 准备隔离工程，[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA53/) 保存 HM53_SentinelReturn.blend、FBX 和 kit.json。[author.py](author.py) 创建 1 个新门墙、37 个分级网格副本和 4 个材质。[bind.py](bind.py) 和 [publish.py](publish.py) 将独立包发布到 /Game/Dungeons/HedgeMaze/PlanA53，更新 [目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) 和 /Game/GameMaps/Design/L_HedgeMaze_Subject。V52 资产保留。

[V52 原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA53/Before/) 仅用于恢复本次地图、目录和生成器改动，保留并行修改。编译时另在同一目录下按原路径备份了 ChainWatcherMonster.cpp，去掉了五个方法逐字相同的第二份定义，保留一份实现。此项独立于墙体回退，不应恢复重复定义。NAS 待备份。

[编辑器构建记录](../../../../Saved/BuildEditor/build-20261217-204502.log)。未执行游戏、截图、性能采集或联机验收。另附 [T3 水面方案](T3-Spring.md)，未改水体。
