# 沙漠之鹰 · 霰弹手炮系统

[制作与清退记录](../../../Docs/Publication/DesertEagleFerroCloseout_20261228/README.md) · [网格终稿](Game_R6/README.md) · [赤脊握把](Game_R4/README.md) · [手炮模式](Game_R5/README.md) · [重锤](Game_R8/README.md) · [联机收尾](Game_R9/README.md)

本目录保留当前配方、导入入口和专项复核脚本。批次号标识来源。终稿为 Game_R6/F 的三份网格、Game_R2 的三件静态附件、Game_R4 的握片与材质、Game_R8 的重锤声音。Game_R1 和 Model_R6 中保留的是材质、图标、CAD 与参数输入。

制作根为 `FPS_ART_DATA/ArtProduction/SourceAssets/Weapons/DesertEagleFerro_20261227`，默认 `F:/FPSGAMEData`。正式游戏目录为 `/Game/Weapons/DesertEagle/FerroMKIV_20261228`。本机工程的 Content 联接至 `F:/FPSGAMEData/Content`。

通过正式工程的 [构建队列](../../Build/README.md) 运行 UE Python。素材重建使用独立批次，保留已发布版本。整批恢复时，先恢复基础 PBR 和图标，再恢复静态附件、握片、骨骼网格和声音。枪身、握把、传说图纸、衣袖配置以当前 ColdSteelData 对应条目为准。术语和说明以当前改造表为准，旧阶段注册脚本已退役。
