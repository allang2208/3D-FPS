# M4A1 能量加速 · R5 外观游戏版 R6

2026-12-19，沿用 [R5 美术母版](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/M4_Energy_Finish_R5.blend)，正式替换 SK_M4_EnergyAccelerator_HK416（本机资料）。新材质和纹理在 /Game/Weapons/M4/EnergyAccelerator_20261213/Game_R6（本机资料）。保留旧主包路径、武器 ID、骨架、插座、原有手臂、弹匣、枪托、握把和电弧。第一人称、第三人称及枪匠继续使用同一个能量枪身。未改变玩法、充能数值或存档格式。

[游戏 LOD0 Blender 工程](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyGame_R6/M4_Energy_R5_Game.blend) · [低模导出](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyGame_R6/Export/) · [贴图](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyGame_R6/Textures/) · [编辑用独立通道](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyGame_R6/SourceChannels/) · [UE 保存记录](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/rig.json) · [发布回执](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/published.json)

## 低模及贴图

- Blender 的 10 集合为低模，01、05–08 为隐藏的 R5 高模层。光学代理仅展示近似待机外观。原有 R5 隐藏层和枪托等继续引用项目原始相对路径，移动工程时保留目录关系。
- [实体重拓扑](geometry.py) 由 R4 倒角前轮廓以及 R5 的竖灯面板派生，取最终 R5 的分件表面、定制法线和贴图投射。对圆周、厚度、轮廓和细小刻纹分别处理。菱形滚花、螺钉内槽、刻度和多处小铜线以局部投射烘到低模。保留轮廓边、轨齿、开口、铜环、竖灯和聚能组件。
- [UV 排布](layout.py) 展开回转面并将小岛嵌入空洞，优先给近景机匣、握持区域与上导轨分配密度。4K 排布外边预留 4 px。按光栅化有效像素计算，[机匣 Action](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyGame_R6/Action_layout.json) 为 13,720,091 像素，约 81.78%，[护木及发射端 Front](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyGame_R6/Front_layout.json) 为 13,524,640 像素，约 80.61%。布局 JSON 的 coverage 为三角形连续面积，不含像素取整。
- [Mikk 切线](mikk.py) 与 [几何及材质转印](transfer.py) 共用三角化数据。两套实体贴图各用 sRGB BC、线性 ORM（遮蔽、粗糙度、金属度）和 DirectX 法线，UE 不再次翻绿。制作源另存正 Y 法线、分通道、材质分区及 16 位高度，后者中灰表示零位，范围为上下各 2 mm。无需运行时位移。
- [UE 材质](author_ue.py) 使用两个默认光照的实体表面和两个独立的不透明光学表面。保留接口 EnergySurge、ChargeAlpha、SemiAutoReady、HoldCharge 和核心 AdsDim。核心以曲面、渐变与着色器近似原多层玻璃，竖灯保留 4K 原图，游戏最大纹理尺寸为 512。R5 的放电电弧沿用原游戏槽 9。没有新增透明排序层。
- [战术挂点](../../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 仅改变 Energy 行。由 R5 沿用的 Blender 三个定位参考转换到 WPN_root，反转 Y 后使用原有统一变换路径。原厂、霜穹和其他武器的行不动。Single R1 的旧凸台间隙不适用于新版。

## UE 骨骼网格

[导出](export.py) 使用 [原枪坐标](F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/Contracts/m4_exact_contracts.json)。[隔离制作](stage.py) 拷贝原包和引用依赖，使用 [无界面 UE 5.8](host.ps1) 在独立副本生成材质与骨骼网格。写入生产工程（本机资料） 先发布材质依赖，再原子替换原枪包，旧包和切换备份均保留。

以下为本次替换的四个材质槽。LOD0 为写入的三角面数，LOD1–3 为 [UE 减面日志](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/rig.log) 中各段计数，不含其他组件或原电弧。LOD 切换沿用原专属 DA_M4Energy_LODSettings，首档保留精细模型，屏幕尺寸阈值依次为 1、0.18、0.08、0.03。

| 层级 | 机匣 3 | 护木及前端 11 | 核心 8 | 竖灯 10 | 合计 |
|---|---:|---:|---:|---:|---:|
| LOD0 | 25700 | 21975 | 3248 | 192 | 51115 |
| LOD1 | 12966 | 14419 | 1218 | 80 | 28683 |
| LOD2 | 7428 | 7791 | 728 | 80 | 16027 |
| LOD3 | 3584 | 3429 | 534 | 80 | 7627 |

原网格相同四槽为 155848 个三角面。其余 8808 个原枪及电弧三角面、37086 个手臂三角面由原骨骼网格继承。保留 12 个材质槽。UE 减面器报告约 0.14% 的边属于两个以上三角面，原包构建时同类提示约为 0.07%。生成完成，远景轮廓、持枪遮挡、充能和帧率未实机验收。使用 NullRHI 和 NoShaderCompile 进行资产制作，未据此认定 D3D12 着色器已通过。Zen 服务出现短暂超时后恢复。

## 版本恢复

- [原包与变更前代码](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/Before/) · [本次代码快照](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/TacticalDeviceComponent.cpp) · [编辑器目标构建](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/build-editor-175358.log) · [材质保存记录](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/surfaces.json) · [隔离工程](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Game_R6/Stage/)。
- 恢复旧版时先对照发布回执的包哈希，保留后续改动。骨骼网格和 TacticalDeviceComponent.cpp 中 Energy 一行配套恢复，避免用整份代码快照覆盖并行编辑。原 R5 美术源和独立配件始终保留。NAS 待备份。
- 工程工作目录 `Work/M4TacticalSeat_20261219/EnergyGame_R6`。制作步骤 geometry → layout → mikk → transfer → export → proxy，编辑通道另运行 transfer channels。UE 步骤 stage → host surface → host rig → publish。生产已发布，重制应使用新批次，不覆盖回执。后台 FPSGAMEEditor 目标构建成功，未运行 UE 客户端、游戏测试或多人验收。
