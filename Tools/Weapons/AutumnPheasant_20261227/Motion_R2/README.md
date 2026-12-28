# 秋林飞雉 · 第一人称动画 R2

[Blender 动作母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Motion_R2/AutumnPheasant_Motion.blend) · [逐帧审片](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R2/Review.html) · [战术冲刺前后对照](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R2/AP_Sprint_AB.mp4) · [上版与基础制作说明](../Motion_R1/README.md)

## 改动与时钟

2026-12-28。R4 枪身和 V10 手臂。60 Hz，共 3,241 帧，32 段独立动作。动作时间线、原速片和慢放片均使用 R2 编号。原版 R1 与 R4 枪械外观保留。

- 战术冲刺第 21～23 段位于 F2320～2536。起手 47 帧、循环 121 帧、退出 49 帧。沿用项目 [Super90 的方案 B](../../../Super90_MW22_20261222/build_super90_tracks.py) 原函数 `build_plan_b_super_sprint`，以本枪的握点和枪身横摆相位驱动左侧 27 根骨骼。保留 R1 右手、枪身、相机与普通冲刺。对照片左 R1、右 R2，第一遍原速，第二遍半速。
- 保留 A、B 各一对近战挥空和命中。移出 C 的两段动作及声音条目，收起与常规装备顺延至 31、32 段。
- [顶部示意图](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R2/AP_Top.png) 取自模型待机和空仓换弹，俯视，枪口向上，隐藏双手与弹壳。前方长杆由 `j_breakaction` 驱动，后方小钮由 `j_safety` 驱动。本轮只解释现有造型，不改变二者外观或方向。参考 [Browning Citori 725 原厂说明书](https://www.browning.com/support/owners-manuals/citori-725-shotgun.html) 图 3、4 与 Top Lever 部分。游戏件带有原创装饰，不能当作实物比例复原。
- 延续 R1 的握弹接触校正，局部仍有少量手指与弹体交叠，见 Grip.json。未导入 UE，未做游戏内测试。

## 恢复

依赖 R1 的源输入、临时轨道和项目手臂标定。工程脚本目录为 `Tools/Weapons/AutumnPheasant_20261227/Motion_R2`。中间件为 `Work/AutumnPheasant_20261227/Motion_R2`，通过本地 paths.py 将复用的 R1 模块输出定向到 R2。

1. Python 3.11 运行 `planb.py`，Blender 后台运行 `stage.py -- draft build`，再用 Python 运行 `stage.py mix`。PlanB.json 保存方案 B 源函数的版本与相位。
2. Blender 后台运行 `stage.py -- release build`。重新打开新母版后执行 `stage.py -- evaluate`、`art.py` 得到实际播放轨道和 Cycles 静帧。
3. Python 分别运行 `stage.py film`、`stage.py slow film`、`compare.py` 及 `controls.py` 输出审片素材。`deliver.py` 生成同目录可用的审片页面和完整包。首次发布用 `publish.ps1`，拒绝覆盖既存版本。
