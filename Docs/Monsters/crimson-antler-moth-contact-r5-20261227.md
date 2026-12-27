# 赤角飞蛾 · R5 落地与复飞

**正式采用（2026-12-27）**　[当前 13 条动作与版本清单](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/approved.json) 以用户认可的 R5 为准。击倒、倒地挣扎、起身及死亡已按原包名替换。四条正式资产与预览读取的 UE 包散列一致，其他九条沿用 R4。[怪物预加载](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) 和 [动画状态机](../../Source/FPSGAME/Monsters/CrimsonAntlerMothAnimInstance.cpp) 直接使用这些包，新会话加载时生效。后续仅重导这四条时使用 [导入工具](../../Tools/Monsters/CrimsonAntlerMoth/step7_import_flight_response.ps1) 的 `-ContactR5` 模式。R4 旧批次用于恢复，不能用旧母版覆盖正式制作源。

[审片与临时文件归档](combat-release-20261227.md)

本轮更新 `/Game/Monsters/CrimsonAntlerMoth/Animations/AS_CrimsonAntlerMoth_*` 的四个动画包，保留原 36 骨、蒙皮、模型及 [R4 的运行时状态机](crimson-antler-moth-flight-r4-20261227.md)。60 Hz、动作时长和控制时间不变。未修改 C++ 或伤害判定。

| 动作 | 时长 | 受力与惯性 |
|---|---:|---|
| Knockdown | 1.20 秒 | 侧翼先触地，胸腹顺势侧滚，远侧翅膀延后回落。 |
| DownedLoop | 1.60 秒 | 两次交替撑翼、腿节依次蹬伸、腹部卷动，胸部随承重方向偏转。默认 1.8 秒倒地时间之后接复飞。 |
| KnockdownRecover | 1.40 秒 | 第一次扑翼回落，重新压地，借第二次翼拍抬胸离地。 |
| Death | 2.00 秒 | 翼缘先制动，再让重心绕支点翻落，另一侧翼膜卸力。足端与触角依次停下。 |

## 检查结果

[正式导入回执](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/installed.json) · [动作采样与接地数据](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/Preview/motion.json) · [成片帧数和散列](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/Preview/encoded.json)

- 在新 UE 进程回读压缩动画，配合正式母版的蒙皮逐帧检查。死亡第 32 到 36 帧之间，承重侧翼末节骨骼的水平位移从 21.82 cm 减至 6.59 cm。该侧翼骨下降约 2.21 cm，另一侧下降约 25.62 cm。倒地循环中左右翼末节骨骼的垂直跨度约 33.7 与 26.4 cm。
- 首次检查发现关节局部拉伸和帧间翼尖穿地。关节限幅后，逐帧非零网格边最大长度比 1.886 以下，无超过两倍的边。校正外翼后以每秒 240 次插值采样，四条动画在平地基准下的最小间隙约 0.79 mm，未检出负间隙。击倒末帧与倒地起始帧、倒地循环首尾及复飞起始帧之间的最大顶点差小于 0.5 mm。
- 预览使用同机位、原始贴图和 UE 骨骼姿势离线绘制。相机和胶囊没有额外平移。状态过渡采用游戏中的混合时长。包含地面补刀衔接，未在 PIE、斜坡、网络延迟或额外击飞速度下实测。原速片 60 fps，近景、侧面和对比片逐帧以 30 fps 播放，对应半速。

## 制作与恢复

- [Blender 制作脚本](../../Tools/Monsters/CrimsonAntlerMoth/step8_contact_response_blender.py) 和 [关节边清单](../../Tools/Monsters/CrimsonAntlerMoth/flight_r5_edges.json) 从 [R4 备份清单](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/Before/manifest.json) 所在目录读取保留母版。局部四元数滤波、蒙皮支撑面、关节长度约束和外翼帧间余量在导出前完成。
- [母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/Master/Moth_RiggedAnim.blend) · [四条 FBX 所在位置](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/FBX_UE5_CM/) · [正式源文件记录](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/sources.json)。重做时从批次 Author 目录核对并提升对应制作源，调用 [导入入口](../../Tools/Monsters/CrimsonAntlerMoth/step7_import_flight_response.ps1) 的 `-ContactR5` 模式。工程 Content 联接到 F:/FPSGAMEData/Content。回退时按 Before 的散列同时恢复原母版、四条 FBX 及四个动画包，保留其他工作。NAS 待备份。
- [审片工具](../../Tools/Monsters/CrimsonAntlerMoth/FlightReview/) 使用 MOTH_REVIEW_WORK、MOTH_REVIEW_OUT、FPSGAME_MOTH_FLIGHT_BATCH 分别指定工程 Work/CrimsonAntlerMothPreviewR5、成片目录和 [制作批次](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/)，MOTH_REVIEW_SUB=1 启用四分之一帧采样。旧版对照读取 Before/ue-r4.json。[中间文件清单](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227/retired.jsonl) 记录 1,611 个临时文件，已按所在磁盘移入 D 盘工程及 F 盘 FPSGAMEData 的 trash/CrimsonAntlerMothPreviewR5-20261227，未永久删除。
