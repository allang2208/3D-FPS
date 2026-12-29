# 蓝法袍第一人称袖口 R3

用控制台命令 `fps.Outfit.BlueMageCuff 3` 选择 R3，默认开启。数值 `2` 切回 R2，`1` 切回 R1，`0` 使用原袖口。切换时等待异步换装更新。R3 材质无法加载时，优先请求使用同一套内袖网格的 R2。旧版本仍使用各自原来的材质、控制信号与解算参数。

本地袖口控制参考公开的 [XPBD 论文](https://mmacklin.com/xpbd.pdf)，使用项目 C++ 与材质独立实现。没有导入外部演示的程序、模型或图案。R1 继续提供[共用材质制作入口](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR1/publish.py)。R2 把越过腕关节的内袖末七圈收回前臂轴长的 60.3% 至 78.9%，重建闭合端、环缝法线与前臂权重。M4 左腕参考姿势预留约 5.75 cm，Super90 约 3.85 cm。其他体型按实际腕部间隙确定，不直接复制这些尺寸。

## 制作源和正式位置

- [独立材质与着色器](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/)、[共享建图脚本](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR1/publish.py)。正式包名为 `/Game/Characters/ModularOutfit20260924/Wardrobe20261226/BlueMageCuffR3/M_BlueMageCuffR3_{Fabric,Cuff,Lining}`。贴图沿用项目蓝色斜纹、星纹银边和原来的针脚分区。
- 复用 [R2 的 23 套武器网格及三级 LOD](../../Content/Characters/ModularOutfit20260924/Wardrobe20261226/BlueMageCuffR2/Sleeves/)。保留收短的 Sewn_Twill 内袖及绑定。[网格恢复回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/BlueMageCuffR2/sewn.json)。不改世界角色、低头身体、手套、武器动画、物品表或存档。
- [换装与回退](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp)、[运动驱动](../../Source/FPSGAME/Characters/FPSOutfitSecondaryMotion.cpp)、[控制点求解](../../Source/FPSGAME/Characters/FPSBlueMageCuff.cpp)。只在此前已接入的蓝法袍第一人称武器袖型上启用新动态。

## R3 的运动与表面

- 保持每只手 5 圈、每圈 16 个控制点，步长 1/120 秒。近肘一圈固定，其他点增加沿前臂向近端收缩的自由度。袖口载荷来自掌指方向、前臂惯性与重力，纵向和环向相邻点共同影响下一步的收缩。收缩会改变径向求解中各约束的实际间距。
- 用前臂局部空间的腕部转动增量驱动扭转。切换装备和位移重置时同时建立当前与前一帧状态。环向参考方向基于骨骼局部轴。中段和袖边各输出平均收缩量与两个方向分量。手腕姿势原样保留。
- [顶点位移](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/cuff_motion.hlsl) 根据局部收缩、拉紧和两段的形变差组织不等宽、会在周向消退的斜褶，三段材质共用位移。沿腕部方向限制内压，保留原来的 2.5 cm 最大位移预算。折谷遮光与[布面斜率](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/fold_normal.hlsl)随形变更新，[纱线和银边反光](../../Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/weave.hlsl)随 UV 固定，远处按像素覆盖衰减。
- 这是局部近景衣物模型。没有引入全身自碰撞、破损或额外的碰撞体。R2 的同机位图片、录像和早期的性能记录不代表 R3 实际效果。本轮由用户检查，不另行采集或运行游戏。

## 蓝袍起跳平滑 JumpSmoothing01

仅用于本人第一人称蓝法袍 R3。默认 `fps.Outfit.BlueMageCuffJump 1`，在 R3 下输入 `fps.Outfit.BlueMageCuffJump 0` 即恢复调整前的惯性、限位、前帧坐标和显示采样。切换不用重新装备。原版、R1、R2、其余两件法袍与裙摆均沿用各自的处理。

- [惯性与前帧位置](../../Source/FPSGAME/Characters/FPSOutfitSecondaryMotion.cpp) 依据角色竖直速度逐渐启用，150 cm/s 以下的平稳移动仍用原始输入，达到 500 cm/s 后竖直惯性占比从 35% 降至 15%，单独平滑竖直速度。快速下降和落地过渡也会触发。只在接近 1.15 cm 限位且向外运动时减速，保留向内回弹、手部动作和水平方向输入。
- 腕点的前帧原点与 UE 5.8 材质的 `GetPreviousActorWorldPosition` 同步。将本帧角色原点变换至当前袖子局部空间，再用上帧袖子变换重建。保持网格、三层材质包、角色动画与抗锯齿设置不变。
- [固定步长与显示插值](../../Source/FPSGAME/Characters/FPSBlueMageCuff.cpp) 保持每秒 120 步。快速升降时，在压缩参数前按步内余量插值中段、包边与扭转。只平滑布料显示，最多回看一个求解步长（约 8.3 ms），不延迟手和枪。之前显示的结果仍用于下一帧速度计算。
- [Takeoff01 排查](BlueMageCuffR3-Takeoff.md) 的测量属于调整前。编辑器[诊断入口](../../Source/FPSGAME/Development/BlueCuffJumpProbe.inl) 保持 `*_alt` 为前帧原点，避免重复补偿。本次未运行诊断或游戏，视觉效果由用户检查。
- 构建记录包括[袖口运行代码编译及链接](../../Saved/BuildEditor/build-0639340673398781481-a59a14ebd786409092f8d5c2b0704801.log)、[诊断入口编译及链接](../../Saved/BuildEditor/build-0639340674100851157-7c112c6f117840d481ef8ef46611a553.log)和[阶段回执归档](SoftClothRelease.md)。前两项由共享队列完成，最后一项由 UBT 判定无需重复编译。未生成新资产或独立资产备份。

## 后台复作

在工程根按[共享队列入口](../../Tools/Build/README.md)执行。若重建环境缺少修正后的网格，先恢复 R2 的网格包。下列 R3 制作只写三个独立材质以及工程构建产物。

```powershell
$dir = New-Item -ItemType Directory -Force -Path ./Saved/BlueMageCuffR3
$script = (Get-Item ./Tools/GarmentLab/Wardrobe20261226/BlueMageCuffR3/publish.py).FullName
& ./Tools/Build/Invoke-UEPython.ps1 -ScriptPath $script -Options @('-AllowCommandletRendering','-d3d12','-NoAudio','-stdout','-FullStdOutLogOutput') -OutputPath (Join-Path $dir.FullName 'materials.log')
& ./Tools/Build/Build-Editor.ps1 -ReceiptPath (Join-Path $dir.FullName 'editor.json')
```

保存清单和构建回执位于 `Saved/BlueMageCuffR3/materials.json`、`Saved/BlueMageCuffR3/editor.json`。
