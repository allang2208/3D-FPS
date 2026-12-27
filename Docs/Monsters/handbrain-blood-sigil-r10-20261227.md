# 手脑 · 千手禁锢 R10

在 [R9 双手锁喉](handbrain-grip-r9-live-20261226.md) 上替换预警与选点，命中后沿用双手收束、移动限制和解除逻辑。此前 R9 的双印记录、测试数和资产散列仅描述当时版本。

## 施法

- 起手抬头并展开冠手。动作到 0.50 秒时红手已经伸展，服务端取一次脚下落点，立即复制。0.50 秒预警从实际落圈时刻起算，遇长帧重新对齐施法和动作时钟。内环收至中心后只判定一次，取消第二次追印。
- [提前量](../../Source/FPSGAME/Monsters/MonsterSpellAim.cpp) 使用 PredictTargetPosition 的水平速度、原生预测系数和防穿墙扫掠。预测时长 0.50 秒，位移上限 90 cm。静止时落在脚下，移动时脚下仍在圈内。预测位置超出射程、地面中断、超出高差限制或受遮挡，回退至有效脚下落点。
- [判定](../../Source/FPSGAME/Monsters/HandBrainSpecial.cpp) 使用锁定圆心与 150 cm 水平半径。合拢时按身体中心复查距离、层高、地面、视线和恐惧保护。移到圈外即可规避。圈内其他有效目标也会受击。保留 4 至 14 米施法距离、14 秒冷却、魔攻 × 1.2、0.8 秒基础禁锢、净化与免控。近战砸击与左右横抡不再显示红圈。保留拳风、撑地反馈和嚎叫的紫色波纹。
- [镜头](../../Source/FPSGAME/Monsters/HandBrainFirstPerson.cpp) 将 R9 的入画段对齐新预警，命中前恢复原动作时钟。走出时从当前手姿过渡到脱离，命中时仍只生成两只近景手。专用服务器不生成法阵网格和近景效果。服务器的半秒窗口不等于每台客机在丢包或高延迟下都能看到完整半秒。

## 制作与恢复

- 参考 [矿洞魔晶构装体](../../Source/FPSGAME/Monsters/MagicCrystalConstructAttacks.cpp) 的贴地网格和 [共生心脏](../../Source/FPSGAME/Monsters/SymbioticHeartCombatKit.cpp) 的锁点法阵。共用 [ArcaneCirclesV3](../../Tools/Skills/generate_arcane_circle_textures_v3.py) 绘制函数与 [FrostSurfaceMesh](../../Source/FPSGAME/Skills/FPSFrostSurfaceMesh.cpp) 墙体裁切。新图案采用 12 角星盘、32 枚固定种子重排与变体符文、反向旋转内外环、独立收束计时线。材质按施法时间选取符文相位，外圈不随进度缩放。
- [制作工具](../../Tools/HandBrain/R10/) 的 author.py 生成 2K 线性遮罩 `SourceAssets/HandBrain20260910/SigilR10/T_HB10_BloodSigil_2K.png`。BloodSigil.ush 提供材质代码，install.ps1 调用 UE 后台导入和保存。正式蓝图 `/Game/Monsters/HandBrain/BP_HandBrain` 的 PalmMaterial 引用 `/Game/Monsters/HandBrain/SigilR10/M_HB10_BloodSigil`，贴图为同目录 T_HB10_BloodSigil_2K。工程 Content 联接到 F:/FPSGAMEData/Content。原 R3 掌印和 R9 效果集仍保留，矿洞资产未改。
- [落盘回执](F:/FPSGAMEData/ArtProduction/HandBrain/SigilR10_20261227/install.json) · [本次改动前 R9 备份](F:/FPSGAMEData/ArtProduction/HandBrain/SigilR10_20261227/Before/manifest.json)。回退时按清单核对并恢复原蓝图和相关手脑代码段，然后重建 FPSGAMEEditor。保留同文件中其他任务的改动。R10 的 NAS 版本待备份。
- [隔离构建记录](F:/FPSGAMEData/ArtProduction/HandBrain/SigilR10_20261227/isolated-build.json) 记录 6 个编译单元和临时模块。共享 UBT 批次在 AuthoredDungeonGenerator.h 报错时仍占用构建锁，当时暂未替换正式 Binaries。此批未运行游戏与联机测试。[早期入画版本编译副本及临时导入文件](F:/FPSGAMEData/ArtProduction/HandBrain/SigilR10_20261227/retired.json) 已按原路径和散列归档到工程 `trash/HandBrain-SigilR10-20261227`。
- 2026-12-27 随 [飞蛾 R4](crimson-antler-moth-flight-r4-20261227.md) 合并完成正式编译和链接，手脑 6 个编译单元均已进入新模块。[正式链接与散列](F:/FPSGAMEData/ArtProduction/HandBrain/SigilR10_20261227/linked.json) · [隔离副本退役](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227/retired-link.jsonl)。未启动游戏。
