# Clearwater V2 · T3 沉陷圣泉与东溪

[制作索引](../../../Docs/Production/README.md) · [对照图](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/ClearwaterV2/20261217/index.html) · [发布记录](F:/FPSGAMEData/ArtProduction/ClearwaterV2/20261217/published.json) · [构建记录](../../../Saved/BuildEditor/build-20261217-212737.log)

## 两个样板

- 树篱迷宫 `fps.HedgeMaze.TeleportRoom T3`。沿用原方池、上层泉碗、四股水嘴、台阶与接触面。V41 的独立副本继续使用 Single Layer Water。由 [生成器](../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) 选择新版水面、石材、浮叶和水柱。四个出水口沿铜嘴切线出水，重力加速度 9.81 m/s²，水柱按速度收细。水冠、断丝、小水滴共用一件无碰撞网格，顶点着色器计算飞行。四个落点按各自方位设置相位，保留原生反射和较弱的灯光补偿。太阳焦散使用原有图集和水下接收深度。上层及下层水面分别注册，保持独立高度和碰撞轮廓。
- 丘陵正式地图 `L_ForestPathVillage` 在东门木桥附近取景。东溪、翠影湖共用流向网格，平原池塘也使用这一套动态材质绑定。只在森林水系入口选择 [溪流副本](author.py)。依据 RiverLake-R1 水文格网，湿湖面最高流速 33 cm/s，采样用顶点 B × 160，36–48 cm/s 混合，X −286 至 −270 m 在溪流侧退回旧效果。Y < 470 m 和静水保持旧分支。新水色沿深度变化，桥边碎波跟随流向，使用两组短周期平流降低长时间 UV 拉伸。没有改地形、原水面网格、其它地图水体母材质及湖岸阻挡。共用的材质副本在样板范围以外仍有分支开销。
- 默认启用上述两处，启动参数 `-CWLegacy` 回到原材质与流水模型。仅开发版显式采集才固定迷宫种子。其它主题房、村庄喷泉、矿洞和瀑布均未推广。

## 运行成本

按每个像素到相机的世界距离进行平滑换级。0–30 m 使用 21 项主波、细纹、近处飞溅与局部交互，30–80 m 过渡到 13 项，80–160 m 过渡到 7 项，160 m 外剩 3 项长波。各档在阈值之后用约 12% 距离过渡，保留独立岸线和原生击水。光照及材质沿用 [光学更新](../../../Source/FPSGAME/WorldGeneration/RiverNativeOptics.cpp)。

[接触波场](../../../Source/FPSGAME/Water/ClearwaterContactPatch.cpp) 与 [击水事件](../../../Source/FPSGAME/WorldGeneration/RiverPilotFXSubsystem.cpp) 复用限流与尾流。每个世界按需分配一个 128 × 128、间距 6 cm 的有限差分波场，30 Hz 更新，边缘消波。近距离新击水可重定中心。单次梯度上传 64 KiB，持续更新约 1.88 MiB/s，3.5 秒无扰动停止求解和上传。保留原有交互槽用于其它水面。未新增平面反射相机和全图模拟。

## 制作和回退

[stage.py](stage.py) 隔离正式 Content 和游戏存档，制作文件位于 [本次制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/ClearwaterV2/20261217/)。[sources.py](sources.py) 读取投入使用的原材质连接。[jets.py](jets.py) 生成 Blender 模型和 FBX，[author.py](author.py) 在隔离工程编译资源，[publish.py](publish.py) 只发布 /Game/Fluids/ClearwaterV2 的新增包。未动原始资产。回退可先用启动参数，永久回退仅逆向合并本次代码和 AlwaysCook 项，保留并行修改。[备份](F:/FPSGAMEData/ArtProduction/ClearwaterV2/20261217/Before/) 和 [引擎资源清单](F:/FPSGAMEData/ArtProduction/ClearwaterV2/20261217/packages.json)。NAS 尚未备份。

[采集](capture.ps1) 使用正式编译模块和隔离存档，D3D12 以 `-game -RenderOffscreen` 运行，采集时选择晴天。每机位按旧、新、新、旧的顺序各取 72 帧，排除切换预热、截屏和最后的交互触发。GPU 时间为整个游戏帧的延迟计时，无法拆分出水体渲染通道。原始截图保留天气、时间和火焰变化，没有离线调色。[compare.py](compare.py) 生成本地滑动对照页与[各机位统计](F:/FPSGAMEData/ArtReviews/ClearwaterV2/20261217/metrics.json)。

## 2026-12-17 实机记录

- 由正式 21:28:14 FPSGAMEEditor 模块的隔离副本进入游戏。选用种子 73109，1600 × 900，RTX 3080 Ti。圣泉 [Pair6](F:/FPSGAMEData/ArtReviews/ClearwaterV2/20261217/Pair6/Spring/review.txt) 和东溪 [Pair5](F:/FPSGAMEData/ArtReviews/ClearwaterV2/20261217/Pair5/Stream/review.txt) 各三机位。每个场景每版 432 帧。每处另有 2 次击水，波场中心 Z 分别为 −32.1 和 −653 cm。两个场景基准均未计入击水帧。
- 圣泉 GPU 整帧中位数 9.429 → 9.744 ms，P95 11.441 → 11.801 ms。东溪中位数 13.644 → 13.534 ms，P95 16.702 → 14.894 ms。东溪近岸中位数增加约 0.65 ms。此前东溪 [Pair4](F:/FPSGAMEData/ArtReviews/ClearwaterV2/20261217/Pair4/Stream/frames.csv) 远景新版 P95 56.85 ms，复测 14.91 ms。采样期间机器有并行工作，尖峰原因尚未确定。
- 入场后水面会延后绑定，Pair3 的溪流比较未等到动态材质就绪，弃用。额外折射导致圣泉暗部丢失底纹，最终沿用原浅水折射方式。最终落水网格为 19,884 三角形。未进行多人、全天气、远距离逐档跨界或打包验收。备份中不含 RiverPilotFXSubsystem.h 原件，回退这一处只移除 LocalPatch 及 ExcitePatch、StepPatch 声明。
