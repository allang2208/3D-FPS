# 溺亡修女 · 水盾耐久与死亡衣料 R14

[工作索引](../../../../Docs/Production/README.md) · [存储规则 4.1](../../../../WORKFLOW.md#41-存储分配与文件操作边界) · [交付与恢复](../../../../SourceAssets/DrownedNun/Final_R16.md)

[run.ps1](run.ps1) 的 Build 阶段按工程互斥规则调用 FPSGAMEEditor。沿用 R13 的 M_DN_Ward、R12 的 M_DN_Flow 和 SK_DrownedNun，不重导这些包。新增水环由 [DrownedNunBurst.cpp](../../../../Source/FPSGAME/Monsters/DrownedNunBurst.cpp) 发起，水面顶点在 [DrownedNunWater.cpp](../../../../Source/FPSGAME/Monsters/DrownedNunWater.cpp) 内随前沿推进。

用户明确要求排查死亡时，Death 阶段运行 [death.py](death.py)。D3D12 命令行临时场景只加载修女和死亡动画，取最后一帧，对照骨骼蒙皮和布料沉降。后者经真实 FreezeAnimatedPose 快照、39 步布料更新和 FinishDeathDrape 收束。报告记录材质槽、模拟块数、混合权重与冻结状态。这个场景覆盖动画兜底路径和两种死亡路径共用的最终定姿逻辑，无法代表不同地形上的实时布娃娃过程。
