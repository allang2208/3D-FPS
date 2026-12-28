# 秋林飞雉 · R5 水滴形顶杆

[静态母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/R5/AutumnPheasant.blend) · [带动作的母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Motion_R3/AutumnPheasant_Motion.blend) · [俯视对照](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R3/AP_Top.png) · [审片页](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R3/Review.html)

2026-12-28，按标注图只改 `17 • Opening thumb` 和 `17 • Thumb crest`。窄端圆滑接入机匣，拇指端收成宽圆水滴。金线沿隆起的曲面提前收尖。采用闭合曲面放样，取消原平切封口。三档展示网格沿用 `j_breakaction` 绑定。后方保险兼选管钮、护木、雕花、握点及动作未变。

模型从 [R4](../R4/README.md) 独立派生，金属图集只更新上述两块 UV 占区。动作版从 [Motion R2](../Motion_R2/README.md) 派生，仍为 32 段、3,241 帧、60 Hz。沿用方案 B 的战术冲刺和 A、B 两组近战。整枪和动作母版均已嵌入实际使用的贴图。GPU 审片在第 101 和 598 帧对照同一件顶杆的待机与折开外观。此次为外观修改，没有引擎接入或新增测试。

## 恢复入口

制作工具为 `Tools/Weapons/AutumnPheasant_20261227/R5`。工作文件在 `Work/AutumnPheasant_20261227/R5`。沿用 R4 和 Motion R2 的环境与原始包，保留 R4 的部件分组数据。先执行 `drop.py` 和 `metal.py`，再用 Blender 5.1 后台运行 `apply_drop.py`。用 `production.py prepare` 继承未变的图集和时间表，打开新版动作母版后台运行 `motion_frames.py`。最后执行 `production.py`、`production.py slow` 和 `top.py` 生成审片。运行 `bundle.py` 收集文件，`publish.ps1` 写入新版本。
