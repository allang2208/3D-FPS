# Pit Viper 2011 · 套筒后端与照门座 · 2026-12-18

[制作索引](../../Docs/Production/README.md) · [V2 母版](../PitViperV2_20261218/README.md) · [当前手部与混搭绑定](../PistolField_20261218/README.md)

原始套筒、照门座和准星在 V2 倒角前共用了一次焊接，贴合面的三角形方向受到了影响。以倒角前的三个壳体为准分开处理边界和外法线，沿现有顶点分割接缝长边，在照门两翼下增加随套筒运动的内衬。保留照门凹口、中心击锤通道及原有运动件，使用原单面材质模型。

- [正式上部材质与贴图](../../Content/Weapons/PitViper2011/SlideRear20261218/) 使用 V2 表面母材质和独立 4K 上部图集，重烘 Upper 法线、AO、材质与湿润遮罩。握把、控制件和下部材质不变。
- [单持及双枪](../../Content/Weapons/PitViper2011/Integrated20261002/) 和 [混搭左手](../../Content/Weapons/PitViper2011/Mixed20261218/) 保持四个正式网格路径。左侧单持仍共用 Single。保留单持 V9 手部形态键、混搭独立手模、原骨架和配件槽。原包动作和战术冲刺不重导入。
- 工程工作文件在 Work/ViperSlideRear_20261218，独立宿主在 F:/FPSGAMEData/ArtProduction/ViperSlideRear_20261218/Stage。依赖 Work 下的 PitViperV2_20261218、PistolFamily_20261217、PistolField_20261218、SinglePistolFit_20261218、Nightjar_Game_20261217 和 V2 的版本化 Blender 工程。
- 制作顺序为 separate.py、Blender 后台 seat.py 与 unwrap.py、fields.py Upper、bake.py Upper、Blender 后台 rigs.py。stage.ps1 备份原包并在 UE 独立宿主导入，when_idle.ps1 等待空闲后按清单写入正式目录，archive.py 保存版本。后续制作应用新批次。
- [恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperSlideRear_20261218/Files.json) 和 [落盘回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperSlideRear_20261218/published.json)。回退使用 Before/Content 下的四个旧网格，保留并行修改。恢复本版时按 Release/Content 的相对路径先放材质和贴图，再放四个网格。新版 UV 与原图集不可互换。未做实机或渲染验收。
