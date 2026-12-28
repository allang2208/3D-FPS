# 725 枪管与枪托图标 · Icons_R2

[成图](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Icons_R2/725_Icons_R2.png) · [独立图标场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Icons_R2/Source/725_IconStudio.blend) · [提取的透明框](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Icons_R2/Source/725_FrameOnly.png)

## 数值与术语

`ue_725 / stock / 725_stockless` 使用 `ads_percent = -0.25`。常驻词条为“开镜耗时 -25%”，增益色。移除旧版以速度倒数换算再独立相乘的逻辑，按改造系统标准与其余开镜耗时百分比相加。原厂基准为 ln(20) / 9 秒。仅装无托时约 250 ms，仅装短枪管约 216 ms，两者同装约 133 ms。实际开镜仍受装备倍率、最短动作时间和临时状态影响。原有腰射散布、后坐力、枪械稳定性等条目不变。

## 画面与运行键

[改造件术语](../../../../Docs/UI/modification-part-copy-standard-20261223.md) · [配件图标规范](../../../../skills/_shared/ue5-weapon-workflow/references/attachment-icons.md)

- 从 `SourceAssets/FirearmFramedIcons20260930/muzzle_brake_framed_v2.png` 的内环边缘提取外框和铆钉，单独保存透明框与空底板，排除原母图中的制退器。
- 从 R6 母版取枪管、准星及退壳结构和原厂枪托。短管沿用 Short_R1 的轮廓变换。玄羽和无托取自 Stock_R1 已发布的配件母版。仅图标独立场景使用中性材质，保留木纹、粗糙度和法线。水平正交侧视，枪管朝左、枪托接口在左，长短管同尺度。无托用实装握把和中性减号表达移除后托。
- 五张独立主体。枪管分类与原厂长枪管复用一张母图。每个键输出 1024² 透明图和 1254² 框图。枪托分类及五款通用后托复用已有共享资产。详细键名与来源见 `Source/mapping.json`，未改动其他枪的图标和 3D 材质。
- 正式目录为 `Content/ColdSteelData/AttachmentIcons20260913` 和其 `FramedFirearms` 子目录，实际在 `F:/FPSGAMEData/Content`。对应 UE Texture2D 采用 UI 纹理组、Editor Icon 压缩、sRGB 和 Never Stream。

## 恢复

工程内工作目录为 `Work/AutumnPheasant_20261227/Icons_R2`。从本目录执行 `ads.py` 后运行工程的改造文案校验，构建 FPSGAMEEditor。使用 Blender 5.1 后台运行 `icons_blender.py`，再运行 `frames.ps1`、`manifest.py`、`board.ps1`。由 `import.ps1` 向正式工程队列提交导入，保存后记录 `Source/deployed.json`。

`publish.ps1` 先归档本版图源，待构建与资产保存完成后使用 `-Receipts` 归档正式回执。恢复旧版图标时按基线清单提取对应 PNG 与 UE 包。回退表格仅恢复无托行及对应 C++ 规则，避免覆盖同时进行的其他枪械编辑。
