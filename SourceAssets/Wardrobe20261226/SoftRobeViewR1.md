# 三件法袍的第一人称袖口与蓝袍低头裙摆 · SoftRobeViewR1

蓝色法师长袍保留 [R3](BlueMageCuffR3.md)，星曜大法师法袍与观星秘学者长袍接入同一组前臂和腕部解算。裙摆先做蓝袍的 Jason 和 Kaitlin 本人视角。队友、第三人称、镜像、铠甲及其他衣服均沿用原表现。未修改物品或动作配置。

## 版本与回退

| 控制台命令 | 默认 | 设为 0 |
|---|---|---|
| `fps.Outfit.SoftRobeSleeves 1` | 星曜与观星的软袖 | 还原两件的原袖型、材质与摆动 |
| `fps.Outfit.BlueMageHem 1` | 蓝袍低头时随视野增加局部细褶 | 还原本人原裙摆，保留原模拟和腿靴包络 |
| `fps.Outfit.BlueMageCuff 3` | 蓝袍 R3 | 蓝袍原袖，1 和 2 仍可选择历史版 |
| `fps.Outfit.BlueMageCuffJump 1` | 蓝袍 R3 起跳平滑 | 切回蓝袍 R3 原有响应 |
| `fps.Outfit.SoftRobeCuffJump 1` | 星曜、观星的动态袖口起跳平滑 | 保留定制袖型，恢复平滑前的运动和历史坐标 |
| `fps.Outfit.OwnerHemJump 1` | 三件法袍和两件胸铠的本人软裙摆起跳平滑 | 恢复布料原速度比例，蓝袍细褶回到原有更新方式 |

沿用异步装备加载和已有外观到齐后再切换的逻辑。新增包与原包分开，加载失败时沿用旧路径。外观选择和起跳平滑分别控制，持枪、瞄准、手套与手臂动画不变。

## 起跳平滑 JumpSmoothing02

接续[蓝袍 R3](BlueMageCuffR3.md#蓝袍起跳平滑-jumpsmoothing01)。恢复到该版时将 `fps.Outfit.SoftRobeCuffJump` 与 `fps.Outfit.OwnerHemJump` 设为 0，保留 `fps.Outfit.BlueMageCuffJump 1`。无需换装。原有材质、动画、网格与衣物配置资产均未覆盖，本批只修改代码和说明，没有独立资产备份。

| 玩家可见部位 | 处理内容 |
|---|---|
| 蓝色法师长袍、星曜大法师法袍、观星秘学者长袍的第一人称软袖 | 共用[竖直输入](../../Source/FPSGAME/Characters/FPSViewClothJump.h)、[渐进限位与前帧坐标](../../Source/FPSGAME/Characters/FPSOutfitSecondaryMotion.cpp)及[120 Hz 褶皱插值](../../Source/FPSGAME/Characters/FPSBlueMageCuff.cpp)。快速升降时，角色竖直惯性占比由 35% 降至 15%。保留各款原有布料参数和正常水平输入。 |
| 三件法袍、苍穹秘典法袍胸铠、密陵守卫胸铠的本人下摆 | [动画更新前](../../Source/FPSGAME/Characters/FPSOutfitRobeAnimInstance.cpp)仅从本人低头身体进入[裙摆控制](../../Source/FPSGAME/Characters/FPSOwnerHemJump.cpp)。按 LOD 0 的 RobeSkirt 与 RobeSkirtLining 渲染区找到所绑定的 Chaos 布料实例。按各件原速度比例、模拟空间和竖直方向分量做衰减，最大衰减时沿竖直轴保留原输入的 15/35。保留原角速度设置，独立垂带和金属甲片不参与。无匹配绑定或控制接口时保留原模拟。 |
| 蓝袍已有的低头细褶 | [本人材质驱动](../../Source/FPSGAME/Characters/FPSOwnerRobeDrape.cpp) 改为 120 Hz 固定步长，按显示时刻插值，上一帧材质记录使用上一帧实际显示值。停用、重新可见及瞬移时重建历史。 |

120 Hz 用于袖口解算、裙摆的竖直惯性控制和已有细褶。整裙 Chaos 保持原配置，沿用实时腿靴包络及开叉甲裙原有碰撞。其他四件下摆保留本款原材质。仅由骨骼带动的普通袖、短袖、战术袖、手套、队友和第三人称外观不增加这套处理。沿用原换装和预载路径，没有额外资源请求。未运行游戏、预览或性能测试。

[阶段回执归档](SoftClothRelease.md) · [共享队列构建日志](../../Saved/BuildEditor/build-0639340720464558652-4fd9149c84424f279850d089730f0d60.log)。FPSGAMEEditor Win64 Development 已完成编译和模块链接。

## 换体型时的资源预加载

[装备组件](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp) 在收集目标体型资源和实际穿戴时共用 `RequestedRobeCuff` 与 `ResolveRobeSleeve`。只替换当前上衣的本地视模路径。按可见或明确预载的武器、动作及外部手臂来源收集，跳过旧体型的低头副本和临时回退件。蓝袍 R1 仍需要原袖型，R2 和 R3 用修正版网格，星曜及观星按各自款式取网格。相同材质在批内只加一次。本人蓝袍裙摆使用同一启用条件与材料路径，世界身体和队友不取本人新增资源。

[外观加载](../../Source/FPSGAME/Characters/FPSPlayerBodyAppearance.cpp) 将可选袖型和材质并入身体的异步请求，不加入身体必需资源清单。换装完成前按当前装备及开关重新选择，缺失的增强资源沿用原有异步回退。旧动画、原材质和历史版本均保留。只减少主动请求的重复路径，网格自身的材质依赖仍由 UE 管理。构建回执在 `Saved/SoftRobeViewR1/Preload/editor.json`，未实测换体型耗时或显存。

## 制作与正式资产

- [制作脚本](../../Tools/GarmentLab/Wardrobe20261226/SoftRobeViewR1/) 和 [正式资产](../../Content/Characters/ModularOutfit20260924/Wardrobe20261226/SoftRobeViewR1/)。包根为 `/Game/Characters/ModularOutfit20260924/Wardrobe20261226/SoftRobeViewR1`。各款 23 套独立网格，命名为 `Sleeves/SK_SoftRobe_{AM,OS}_{Rig}`，各自重建近、中、远三档。男女共用武器袖型。六份袖材质为 `M_SoftRobe_{AM,OS}_{Fabric,Cuff,Lining}`，本人裙摆为 `M_SoftRobe_Blue_OwnerSkirt`。
- [内层裁片](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/SleeveR1/Retopo/) 与 [各骨架袖筒母版](F:/FPSGAMEData/ArtProduction/MageRobe1PSleeves20261209/Authored/)。逐臂投影刺绣带近肘侧边界，在内侧分别为绒面和厚毛呢留出回折距离，重分配加缝内层末段和权重。保留外袖、卷边、手套余量及骨架。参考姿势 M4 左腕，内层末端从越过腕骨 2.13 cm 改为星曜内收 6.22 cm、观星内收 6.57 cm。详见[星曜制作回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/SoftRobeViewR1/AM_sewn.json)和[观星制作回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/SoftRobeViewR1/OS_sewn.json)。
- 共用 [R2 网格制作](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR2/sew.py)、[内袖回折](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR2/tailor.py)、[袖材质图](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR1/publish.py) 和 [R3 织物着色器](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/)。星曜保留绒面、金线刺绣、原调色和内衬图集。观星沿用第一人称现有靛蓝毛呢与星纹绣边，限制滚动与扭转，手套皮革不变。两款都保留自己的金属遮罩与 UV 比例。
- [款式参数与解算](../../Source/FPSGAME/Characters/FPSBlueMageCuff.cpp)、[动作驱动](../../Source/FPSGAME/Characters/FPSOutfitSecondaryMotion.cpp)、[本地换装](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp)。星曜使用较柔的约束和稍慢的回位，观星使用较强的回位和阻尼。原蓝袍保留各版本路径，非目标衣服不创建新解算。

## 本人裙摆

后续 [KaitlinHem01](KaitlinHem01.md) 将女性本人的蓝袍更新为 Cover46，沿用以下材质与细褶驱动。原 Contact27/Hip02 作为恢复版本。

Jason 的 `DrapeR2` 与 Kaitlin 的 `Contact27/Hip02` 两个本人蓝袍网格原来都引用 `M_BlueMage_Skirt_Jason`。[原始裙面材质图](../../Tools/BlueMageRobe/materials.py) 的刺绣比例与双面配色保留在单独的本人材质中。按实际小腿长度计算尺度。只在本人蓝袍的 RobeSkirt 渲染槽创建动态实例，模拟代理保持原状。

[本人驱动](../../Source/FPSGAME/Characters/FPSOwnerRobeDrape.cpp) 读取现有 [64 点裙面包络](../../Source/FPSGAME/Characters/FPSOutfitStairVisibility.cpp) 中的当帧偏移及左右膝运动，结合转向、急停和着地的局部响应，向当前帧和前帧写入材质信号。新增部分按低头程度与视场角渐变，平视、隐藏或动作切换时停止或重置。[局部斜褶](../../Tools/GarmentLab/Wardrobe20261226/SoftRobeViewR1/owner_skirt.hlsl) 限制在可动面，位移仅向外，最大 0.59 cm，临近腰线与翻边时衰减，上下楼梯时减少下段幅度。沿用原 Chaos 模拟与腿靴内收，不再增加整裙模拟。

## 后台复作

在工程根用下列独立入口。制作回执在 `Saved/SoftRobeViewR1` 与上述外置制作目录。

```powershell
$tools = './Tools/GarmentLab/Wardrobe20261226/SoftRobeViewR1'
$dir = New-Item -ItemType Directory -Force -Path ./Saved/SoftRobeViewR1
& ./Tools/Build/Invoke-UEPython.ps1 -ScriptPath "$tools/sew.py" -Options @('-AllowCommandletRendering','-d3d12','-stdout','-FullStdOutLogOutput') -OutputPath (Join-Path $dir.FullName 'sew.log')
& ./Tools/Build/Invoke-UEPython.ps1 -ScriptPath "$tools/publish.py" -Options @('-AllowCommandletRendering','-d3d12','-stdout','-FullStdOutLogOutput') -OutputPath (Join-Path $dir.FullName 'materials.log')
& ./Tools/Build/Build-Editor.ps1 -ReceiptPath (Join-Path $dir.FullName 'editor.json')
```

未启动游戏、拍摄或进行性能与动作验收。既往蓝袍单部位测试不代表此次新增材质和裙摆的开销。
