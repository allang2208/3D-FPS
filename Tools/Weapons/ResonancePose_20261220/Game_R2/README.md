# 人体工学握把四指抓握 · Game R2

2026-12-20 更名。原“共振二代前握把”在 16 款枪械上统一显示为“人体工学握把”，10 处旧三指说明改为四指。正式数据为 [gunsmith.json](../../../../Content/ColdSteelData/gunsmith.json)。物品 ID、属性及原模型包名保持不变。[更名回执与恢复目录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/ErgonomicName_20261220/published.json) 同目录保留原配置和 name.patch，回退时逐项合并，避免覆盖并行修改。

2026-12-20 · FPSGAME · 第一人称。延续 [ASH-12 与 M4A1 四指样板](../FourFinger_R2/README.md)，沿用 `underbarrel=angled_foregrip`、原枪挂点和原始物品定义。仅在已装配对应握把的主视角骨架启用，双持和左手被独立动作接管时让出控制。不重写游戏换弹计时、弹药、存档和网络逻辑。

## 覆盖范围

16 款原厂、14 组传说改造，共 30 个枪身。每个枪身独立记录挂点坐标、待机和瞄准基准。安装面一致的配置共用网格，指骨轨迹一致时共用动作数据。表中编号是局部手指轨迹，动作时序另随片段采样。

| 枪款 | 枪身 | 网格编号 | 轨迹 | 接触源 |
|---|---|---|---|---|
| M4A1 | 原厂 | m4a1_0 | 0 | [m4a1_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m4a1_0_ContactR2.blend) |
| M4A1 | 霜穹秘仪枪身系统 | m4a1_0 | 0 | [m4a1_1](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m4a1_1_ContactR2.blend) |
| M4A1 | 能量加速系统 | m4a1_0 | 0 | [m4a1_2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m4a1_2_ContactR2.blend) |
| AKM | 原厂 | akm_0 | 1 | [akm_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/akm_0_ContactR2.blend) |
| AKM | 火长矛枪身系统 | akm_0 | 2 | [akm_1](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/akm_1_ContactR2.blend) |
| AKM | 魔晶护盾系统 | akm_0 | 1 | [akm_2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/akm_2_ContactR2.blend) |
| QBZ-191 | 原厂 | qbz191_0 | 3 | [qbz191_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/qbz191_0_ContactR2.blend) |
| QBZ-191 | 碳纤维螺旋过热系统 | qbz191_0 | 3 | [qbz191_1](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/qbz191_1_ContactR2.blend) |
| QBZ-191 | 散热鳞甲枪机系统 | qbz191_0 | 3 | [qbz191_2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/qbz191_2_ContactR2.blend) |
| RSh-12 | 原厂 | rsh12_0 | 4 | [rsh12_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/rsh12_0_ContactR2.blend) |
| ASH-12 | 原厂 | ash12_0 | 5 | [ash12_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/ash12_0_ContactR2.blend) |
| ASH-12 | 蚀日 · ECLIPSE-X | ash12_1 | 5 | [ash12_1](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/ash12_1_ContactR2.blend) |
| ASH-12 | 蔷薇线 · ROSELINE | ash12_2 | 5 | [ash12_2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/ash12_2_ContactR2.blend) |
| M16A2 | 原厂 | m16a2_0 | 6 | [m16a2_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m16a2_0_ContactR2.blend) |
| M16A2 | 晨曦裁决 · 圣契枪身系统 | m16a2_0 | 6 | [m16a2_1](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m16a2_1_ContactR2.blend) |
| M16A2 | 星陨仪轨 · 精密星图枪身系统 | m16a2_0 | 6 | [m16a2_2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m16a2_2_ContactR2.blend) |
| A762 | 原厂 | a762_0 | 7 | [a762_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/a762_0_ContactR2.blend) |
| A762 | 电磁加速导轨枪机系统 | a762_0 | 7 | [a762_1](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/a762_1_ContactR2.blend) |
| A762 | 魔力紫水晶能量系统 | a762_0 | 7 | [a762_2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/a762_2_ContactR2.blend) |
| SVD | 原厂 | svd_0 | 8 | [svd_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/svd_0_ContactR2.blend) |
| M249 | 原厂 | m249_0 | 9 | [m249_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m249_0_ContactR2.blend) |
| PKM | 原厂 | pkm_lowpoly_0 | 10 | [pkm_lowpoly_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/pkm_lowpoly_0_ContactR2.blend) |
| LMG201 | 原厂 | lmg201_0 | 1 | [lmg201_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/lmg201_0_ContactR2.blend) |
| HK416 | 原厂 | hk416_0 | 11 | [hk416_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/hk416_0_ContactR2.blend) |
| HK416 | 寂静猎手消音一体化系统 | hk416_0 | 11 | [hk416_1](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/hk416_1_ContactR2.blend) |
| HK416 | 液压重锤重工系统 | hk416_0 | 11 | [hk416_2](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/hk416_2_ContactR2.blend) |
| Super 90 | 原厂 | super90_0 | 12 | [super90_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/super90_0_ContactR2.blend) |
| M870 | 原厂 | m870_0 | 12 | [m870_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/m870_0_ContactR2.blend) |
| SVCh | 原厂 | svd_0 | 13 | [svch_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/svch_0_ContactR2.blend) |
| Saiga-12K | 原厂 | saiga12k_0 | 14 | [saiga12k_0](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender/saiga12k_0_ContactR2.blend) |

## 接触和动作

- 每个安装位置记录 8 个接触关键姿势。食指到小指穿入握把孔，拇指绕外侧。离开时先松指，手移出下框，再过渡到原动作。回来时反向通过关键姿势。根据手掌中性方向确定前臂轴线，肩肘分担转角，两根小臂扭转骨渐进承接手掌旋转。保持手臂骨段长度。
- 20 组动作源中，313 个非待机片段按原动画时间记录离手区间，片段包含换弹、检视、冲刺和部分其他动作。右手操作且左手仍托枪的段落保留抓握。RSh-12 的逐发装填和独立冲刺使用原腕部位移辅助判定。M870 以 `WPN_bolt` 为参考，随泵动护木移动。LMG201 的握把下框及接触位置单独下调 12 mm。
- [C++ 入口](../../../../Source/FPSGAME/Weapons/FPSOutfitArmClearance.cpp) 在第一人称主骨架姿势混合后、跟随部件更新前应用 [腕部和手指解算](../../../../Source/FPSGAME/Weapons/ResonanceGripR2.inl)。[装配入口](../../../../Source/FPSGAME/Weapons/M4HandstopVisual.cpp) 保留原来的安装变换。另接入持有资源预加载、图标资源列表和缓存版本。
- [Blender 可编辑源](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Source/Blender) 含手套蒙皮、手指骨架、握把和局部枪身参考。第 1 到 24 帧为松开，第 27 到 50 帧为回握，仅用于局部接触制作。游戏使用 [动作窗口](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/motion_windows.json) 和当前原动画的混合权重。
- [接触记录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/sweep.json) 中的三项依次为手与握把、手与局部枪身、不同手指的相交面统计，区分裸手和手套。[霰弹枪末次调整](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/selected.json) 覆盖相应行。范围只含制作关键姿势，不涵盖连续帧、掌部自交、所有衣袖、实机或联机表现。

## 资产、制作与恢复

- 正式包位于 `/Game/Weapons/ResonanceGrip20260913/FourFingerR2`，对应 [F 盘正式目录](F:/FPSGAMEData/Content/Weapons/ResonanceGrip20260913/FourFingerR2)。17 份握把，每份 4 级 LOD，复用原 UV 与材质。旧资产保持原位。QBZ-191、RSh-12、M16A2 和 M870 从原始 UV 接缝与硬边重新计算切线，梯度退化处使用原始切线向新表面投影。M16A2 上有 293544 个顶点采用后备切线，原切线无法投影时选取正交向量。实际高光未实机确认。重建前的隔离版本位于 `Before/TangentPass`。
- [制作目录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2) 下 `Source` 保存静态网格顶点、各枪姿势与 Blender 源，`Input` 保存制作输入和 `Work` 内的骨架姿势、局部网格与轨迹快照，`Stage` 为独立 UE 资产工程。关键文件包括 `mesh_jobs.json`、`mounts.json`、`routes.json` 和 `motion_windows.json`。D 盘临时工作目录为 `Work/ResonancePose_20261220/Game_R2`。
- [发布回执](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/published.json) 逐包列出原网格、实际路径、文件大小、LOD 数与 SHA-256。若需要恢复包，从 `Stage/Content` 取同名文件，按回执核对版本并保留现有文件。
- [代码恢复目录](F:/FPSGAMEData/ArtProduction/ResonancePose_20261220/Game_R2/Release) 含 `Code`、`sources.json`、`Resonance.patch`、脚本与制作日志。恢复时对照 `Before` 和补丁，仅合并本任务差异，保留并行修改。回退时先撤回对应接入代码并编译 FPSGAMEEditor，原握把包无需重导入。
- 交付未启动交互编辑器、PIE 或游戏。第一人称动作连续性、不同视场与服装、运行时切换及联机表现由用户实机确认。
