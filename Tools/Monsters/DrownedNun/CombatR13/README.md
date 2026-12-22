# 溺亡修女 · Combat R13

[制作索引](../../../../Docs/Production/README.md) · [工程存储规则 4.1](../../../../WORKFLOW.md#41-存储分配与文件操作边界) · [恢复说明](../../../../SourceAssets/DrownedNun/Final_R16.md)

本批沿用 R12 的布料、十个动作、DNW2 水形和水声。新增水盾材质由 [ward.py](ward.py) 与 [ward.ush](ward.ush) 生成，材质包为 `/Game/Monsters/DrownedNun/Materials/M_DN_Ward`。程序使用引擎 Sphere，水纹在单位球坐标中计算。不要给可见球打开 Visibility 或 Pawn 阻挡。

- 初次新增包用 [stage.ps1](stage.ps1)。在 F 盘本批 Author 中独立制作，取得项目批次锁后只允许新增该包。若正式包已经存在，脚本会停止，不允许覆盖。
- 后续确实要修改水盾材质时，在保护正式编辑器现场后使用 [run.ps1](run.ps1) 的 Ward 阶段，直接保存修女专用包。
- 变更角色、攻击或武器路径后，使用同一脚本的 Build 阶段构建 FPSGAMEEditor。涉及反射字段的改动须常规编译。不会启动游戏或 PIE。
-

运行时水盾以服务器激活时间为准。WardAge 使用开盾后秒数。Ripple0 到 Ripple3 的 RGB 是命中位置相对于水盾中心的单位球坐标，A 是相对于开盾的命中时刻。材质的有效时间和 [DrownedNunTuning.h](../../../../Source/FPSGAME/Monsters/DrownedNunTuning.h) 中的 WardLife 一致。调整持续时间时同步修改消散段。
