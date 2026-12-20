# 手雷、步枪、左轮与 S12K 制作交接

2026-12-20。本次 Git 发布从远端 main 的 `2ca822a61` 分离本轮代码、配置、制作脚本及恢复资料。正式开发入口为 `D:/FPS3D/FPSGAME`。完整项目的 Content 联接到 `F:/FPSGAMEData/Content`，加载仍使用 `/Game/...`。作者输入从工程 SourceAssets 或 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons` 下的对应批次恢复。

## 交付范围

| 功能 | 现用版本和恢复依据 |
|---|---|
| 三款手雷 | [GripV17](../../../SourceAssets/Weapons/Throwables/README.md) 控制手持、步行、奔跑、拉销和投掷的右手轨迹，共用 10 段 Frag 动作。恢复见 `ArtProduction/Throwables/GripV17_20261218`。 |
| ASH-12 | [Oden](../../../Tools/ASH12_Oden_Game_20261218/README.md) 覆盖原厂、蚀日和蔷薇线，含前握、支撑臂避让、战术冲刺抬枪、普通与消音开火声。 |
| M16A2 和甩匣 | [动作及三种枪身](../../../Tools/M16A2_MW19_20261218/README.md)、[出匣时点](../../../Tools/M16A2_MW19_20261218/MagazineR2/README.md)。三连发组内 80 ms、组间 160 ms。M4A1、HK416、QBZ-191 的非空仓旧匣使用同类交接，保留各自弹匣和弹鼓路径。 |
| 715、RSh-12 和双持 | [首装和动作](../../../Tools/RevolverBasilisk_20261219/README.md)、[换枪交接](../../../Tools/WeaponDrawHandoff_20261219/README.md)、[握把检视](../../../Tools/RSH12InspectRelease_20261219/README.md)、[合轮和近战音效](../../../Tools/RevolverMotionAudio_20261219/README.md)、[落壳](../../../Tools/RevolverCaseDrop_20261219/README.md)、[双栏弹药](../../../Tools/DualAmmoHUD_20261219/README.md)。单持保留可见装填，双持合轮后再抬枪。 |
| S12K | [AKM 动作](../../../Tools/S12K_AKM_20261219/README.md)、[握持、枪身、上盖和声音](../../../Tools/S12K_GripR2_20261219/README.md)、[双侧短轨与五种握把](../../../Tools/Weapons/S12KDirectFit_20261220/README.md)。重建时区分动作 R2、枪身 Game09、Finish11 材质与 Finish13 上盖覆写。 |
| 联机和视距 | [当时的联网和性能记录](../../../Tools/Weapons/WeaponSessionCloseout_20261220/README.md)、[EOTH 和两款 ASH-12 传说的分级](../../../Tools/Weapons/S12K_ASH12_ViewLOD_20261220/README.md)、[仅 S12K 的 RD-01 和镜座](../../../Tools/Weapons/PanoramicRedDot_20261220/S12K_Game_R3/README.md)。分级和 RD-01 的发布晚于该网络记录。 |

## 还原完整项目

- [本机资产清单](packages.json)按路径保留本轮各次发布中最后一次登记的包。1,136 项的当前 SHA-256 与回执一致，203 项 Oden 安装回执未提供原散列，这些项记录现有文件散列。包括制作历史中保留的包，不能把全部数量当作运行时同时加载的资源。
- 游戏素材、Workshop 原件、动作密集采样和对应的摄像机采样表、音频、贴图、FBX、Blender 工程及 UE 二进制留在已获授权的本机。恢复 Oden 摄像机表使用本机输入和 [convert.py](../../../Tools/ASH12_Oden_Game_20261218/convert.py)。RD-01 的 R2 输入依赖 `ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2`，该镜的网格与专用材质须在所有端配套使用。
- 共享宿主有缺失或基线不同的部分，见[补丁顺序](Integration/order.json)。14 个批次共 82 份逐文件增量，涉及 23 个共享源码文件，包括游戏角色初始化、换枪、射击、音频、双持和动画代理。每项含相对路径、修改前后 SHA-256 和 unified diff。对照对应批次的本机 Before 副本，只有原散列匹配才重放该项，并比对输出散列。中间有其他批次更改时须取得该批次对应前置，不能把增量连续硬套在不同基线上。已有正式本机工作文件无需重放。公开仓库缺少完整宿主和素材，不能单独复现完整游戏。
- S12K 的 RD-01 有[独立发布回执](F:/FPSGAMEData/ArtProduction/PanoramicRedDot_20261220/S12K_Game_R3/published.json)。原镜体和座保留在同批次 Before，发布脚本支持按包回退。回退时保留新增但不再被原镜体引用的专用材质。

## 本批退役与验证边界

[归档摘要](retired-summary.json)对应[逐文件恢复清单](F:/FPSGAMEData/ArtProduction/WeaponThreadCloseout_20261220/retired.json)。正式游戏资产、重建源、仍被审片页引用的封面和回退副本保留。1,221 份检测媒体、旧方案、试听、独立联网测试目录副本与其他临时输出已归入 `trash/WeaponThreadCloseout_20261220`。查历史脚本或审片页中的旧链接时，可从清单中的原路径定位文件。恢复前核对归档散列和原位置，已被占用的路径不得覆盖。

此次收尾只核对交付、归档和发布。没有启动 UE、实机、多人联机或性能测试。此前测试与后续材质、模型和镜座改动的时点不同。未制作独立 EXE 或 NAS 快照。
