# ASH-12 · Oden 第一人称动作 R1

[制作目录](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [审片页](F:/FPSGAMEData/ArtReviews/Weapons/ASH12_Oden_20261218/R1/Index.html) · [双机位对照](F:/FPSGAMEData/ArtReviews/Weapons/ASH12_Oden_20261218/R1/ASH12_Compare.mp4)

2026-12-18 离线审片。工作区为 D 盘 FPSGAME，制作脚本在本目录，临时文件在 `Work/ASH12_Oden_GMod_20261218`。本批未改 UE 资产、游戏动作表、音效、射击或换弹规则，未运行游戏。审片使用项目网格和贴图的离线渲染，保留原包镜头轨并为视模调节眼距。渲染材质、枪口闪光和镜头不代表 UE 实机表现。原包素材只用于本地制作，未对外分发。

## 直接重定向

从本机 Workshop 2528829149 读取 `mg_asierra12` 的 `v_asierra12.mdl`、`shared.lua` 与 `animations.lua`，声音同时读取 2459720887。源文件指纹、父子关系、序列混合输入、层窗口、事件和 Lua 别名见 [source.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/R1/Recipe/source.json)。源模型 223 骨、49 序列、67 条去重输入。源轨道保留于同目录 `native/`。未执行第三方 Lua。

沿用项目 R6 的局部姿态采样、双手骨骼映射、V9 展手绑定、肘腕和指节解算。以现有 ASH-12 的后瞄坐标为基准，使用项目 `2.42 cm` 的源单位换算。左手支撑，右手操作弹匣和拉柄。按枪身设定握点、拉柄和瞄准补偿，按弹匣外形调节手掌位置。拉柄直线行程适配现有槽长，使用源位移的 58%。独立记录两只弹匣和可见性，按离场点拆分复用的原生弹匣轨道。保留手臂、枪身、拉柄、枪机、扳机、弹匣卡榫、快慢机和相机控制轨，外观上可独动的零件取决于各原件实际分件。蔷薇线保留集成长枪口，透明树脂按离线材质近似。

| 版本 | 输入模型 | 完整视频 | 可编辑母版 |
|---|---|---|---|
| OT 原厂 | `SourceAssets/ASH12Surface20260919` 与 `ASH12ExtendedMagazine20260919` | [原厂](F:/FPSGAMEData/ArtReviews/Weapons/ASH12_Oden_20261218/R1/ASH12_OT.mp4) | [原厂 Blender](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/R1/Animation/OT/ASH12_OT_ActionLibrary.blend) |
| EX 蚀日 | `ASH12EclipseX_20261215/Signal`、`Solar` 与 R3 贴图 | [蚀日](F:/FPSGAMEData/ArtReviews/Weapons/ASH12_Oden_20261218/R1/ASH12_EX.mp4) | [蚀日 Blender](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/R1/Animation/EX/ASH12_EX_ActionLibrary.blend) |
| RL 蔷薇线 | `ASH12RoseLine_20261215/Slim_20261217`、R3 贴图与 `ASH12SignatureParts_20261217/Art` | [蔷薇线](F:/FPSGAMEData/ArtReviews/Weapons/ASH12_Oden_20261218/R1/ASH12_RL.mp4) | [蔷薇线 Blender](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/R1/Animation/RL/ASH12_RL_ActionLibrary.blend) |

## 动作口径

每套母版 52 段、7,208 个 60 Hz 采样。包括 10 段常用动作、8 段标准匣换弹、12 段移动、8 段快慢机与近战、6 段可选姿态和末发、8 段加长匣换弹。两种弹量分别提供普通、空仓、快速、快速空仓的腰射及瞄准分支。三种前握姿态展示原包附加层，未额外挂载前握把。原脚本末发与普通开火共用 fire，另保留 MDL 的 fire_last 供对照。源序列中的中性输入、过渡与叠加层不重复计为独立动作。

视频以原始轨道播放跨度展示完整收势，Lua 的 Length 另记于每套 `Library.json`。待机连播截取 4 秒，母版保留完整 25.67 秒。原速片按 60 fps 输出，侧面和双机位取每个 60 Hz 样本以 30 fps 静音半速播放。第一人称里后置弹匣会短暂出框，可切到双机位看同帧侧面。侧视对上臂截面做淡出。声音按原包动画事件、开火与落匣触发编排，未模拟游戏环境回声。音频事件见 `Animation/Audio/Events.json`。未进行 UE 实机、所有配件组合或全帧穿模验收。

## 重建与恢复

- 现有 V9 依赖沿用 `Work/DE50XViewStudy_R4_20261216/bind.npz`、`Work/DE50XReview_R51_20261217/`、`SourceAssets/BareSkinV9M4_20261017/Work/` 和 F 盘 `DesertEagleArt20261216/V9_Retarget_Base_A`。R6 脚本从项目既有 AKM 和 M4A1 管线分出，工作目录独立。
- 从工程根按顺序用 Python 3.11 运行 `ingest.py`，Blender 5.1 后台运行 `mesh.py`，再用 Python 运行 `materials.py`、`library.py`、`audio.py`。对 OT、EX、RL 依次运行 `channels.py OT`、Blender 后台 `--python master.py -- OT`、`--python exchange.py -- OT`，替换末尾版本参数。每套 `Exchange/` 含 52 份动作和 5 份分件 FBX。动作使用本批 V9 视模骨架，后续 UE 接入需要转至正式运行骨架和事件表。
- 运行 `film.py`、`compare.py`、`deliver.py`。新批次用 `ASH12_ODEN_TAKE` 指定版本。F 盘[审片目录](F:/FPSGAMEData/ArtReviews/Weapons/ASH12_Oden_20261218/R1/)、[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12_Oden_20261218/R1/)与[离线文件清单](F:/FPSGAMEData/ArtProduction/ASH12_Oden_20261218/R1/offline.json)为本次 R1 恢复入口。NAS 待备份。
