# 三路汇聚中庭 · 残环方尖碑游戏接入 R3

[制作入口](../../../../../Docs/Production/README.md) · [工程分盘](../../../../../WORKFLOW.md#41-存储分配与文件操作边界) · [R2 模型](../PatinaR2/README.md)

## 场景

[HedgeMazeDungeonGenerator.cpp](../../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 在 HM_HubConv 放置新碑。房间沿用 8 × 8 格、每格 320 cm，正面朝 -X。资产路径由 [hedgemaze_catalog.json](../../../../../Content/ColdSteelData/hedgemaze_catalog.json) 的 hc3_ 前缀条目指定。只改汇聚房，旧 stone_obelisk 保留给其他房间与缺件降级。

- 主体比例 1.0。垂锤位置 Z470 cm。石作使用十个凸碰撞分区，分别匹配底座、窗下实心石作、两侧窗框和锥顶。垂锤、铜环、黑纱与铜线不额外阻挡行走。HISM_HC_Spire 采用 137 cm 落叶半径。中心传送点向入口方向偏 305 cm。
- 铜环半径约 4 m。两侧固定门位沿 +X、-X 中心轴的西侧 640 cm 处汇入，左右镜像。西边的中路按实际门位选择五个偏移中的一个，东边通往首领房。铺装无碰撞，脚底仍为原有地砖。
- 双火盆中心 X876 cm，Y ±332 cm。侧墙符文碑、灯具、门柱及通道沿用原有资产。东面增加定制石拱、上悬铁齿和黑金垂旗。高处铁齿为门面装饰，不改变战斗闸门的判定、解锁及任务流程。

## 黑纱

[HedgeConfluenceSilk.h](../../../../../Source/FPSGAME/Dungeons/HedgeConfluenceSilk.h) 在本地世界按 1/60 秒固定步长对四条独立黑纱进行位置约束求解。每条使用两侧各八个采样点，顶行固定，求解纵向、横向、剪切和抗弯约束。按天气风场、局部遮风、气流和重力计算位移，限制向碑身与光环的穿入。渲染侧按 UV2 的行列插值驱动 R2 褶面。没有修改黑纱原 UV0、UV1 的材质布局，原始母版不回写。

- 两侧各一个客户端动态材质，单次最多补四步。近处正常更新，21 m 外降低提交频率，41 m 外或长时间不可见时暂停。无专服布料求解、无逐帧网络复制、无玩家推撞。入口垂旗属于独立装饰。重抽种子和退出时，随生成器回收丝带组件与计时器。
- [HedgeCourtSilkRest.inl](../../../../../Source/FPSGAME/Dungeons/HedgeCourtSilkRest.inl) 是 export.py 从 R2 实际悬点与网格边缘输出的厘米坐标。更改布带拓扑必须同步更新导出脚本、绑定数据与位移材质。

## 位置与恢复

- [D 盘制作入口](../../../../../SourceAssets/HedgeMaze/README.md) 对应 [R2 原始母版及纹理](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ConfluenceObeliskR2/) 和 [R3 游戏导出](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ConfluenceCourtR3/)。Blender 5.1 后台读取 R2 母版并执行 export.py，末参数为 R3 导出目录。court.py 以空场景生成门框、双线与铜环并保存 ThresholdAndInlay.blend。
- [制作批次](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-ConfluenceCourtR3/) 以 Bronze 为发布宿主。正式包仅取 Bronze/Content/Dungeons/HedgeMaze/ConfluenceObeliskR2/ 下的 34 项，实际资产清单见 published.json 和 Bronze/saved.json。其他宿主是早期导入。复用 T4 的 M_TB_AgedBronze、T7 的 M_BW2_CourtStone 和项目天气参数，不能将依赖副本发回其他房间。
- 在工程根设置 HC_STAGE 为独立批次宿主、HC_R2 为 R2 源、HC_ASSETS 为 R3 游戏导出、HC_RECIPE 为本目录。系统 Python 执行 stage.py，UE5.8 的 D3D12 SM6 PythonScript commandlet 执行 import_ue.py。以传统 FBX、厘米单位导入。导出副本处理极小三角形，石碑和垂锤使用高精度切线基与完整精度 UV。publish.py 依次传批次根与宿主子目录名。以 FPSGAMEEditor Win64 Development 构建。
- 回退仅按 Before/ 的快照摘回本次生成器差异和目录中 11 个 hc3_ 键及 HISM_HC_Spire 落叶条目，保留其他并行改动。旧模型与目录键保留。NAS 待备份。本轮未运行游戏、拍摄或测试。


## 游戏取景

[实机图集](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/HubConv_ObeliskCourt_V1/UE_R3/Day/index.html) · [取景记录](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/HubConv_ObeliskCourt_V1/UE_R3/Day/run.txt)。种子 73109，游戏内约 13:24，1920×1080。capture.py 沿用 T2 相机与 PlanA50 取景宿主，定位实际生成的 SM_HC_Obelisk。Review/Final 中 Content 和 Plugins 是联接。仅在副本使用相机，不增删场景物件。三张黑纱图片是同机位的不同时刻。
