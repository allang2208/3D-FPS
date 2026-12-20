# RL-01 · 按键与紧固件 R3

2026-12-19。延续 R2 的枪型映射、安装坐标和材质通道（本机资料）。仅更新 Blender 制作源、4K 图集和导出件，未改 UE 资产、效果或数据。

- [分件母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Model_R3/RL01_Master.blend) 默认显示 PBR 分件，另有 M4 三档合并网格和 R3 高模。
- [逐枪装配](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Model_R3/RL01_Fitted.blend) · [28 套三档 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Model_R3/FBX/) · [4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Model_R3/Textures/) · [装配清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Model_R3/RL01_manifest.json)。
- 保留 R2 原件。R3 的 UV 已重排，使用同目录 `Textures/`，不要把 R2 贴图与 R3 网格混用。

## 形体变更

2026-12-19 追加 [4K 成品棚拍与细节特写](F:/FPSGAMEData/ArtReviews/Weapons/RedLaser_20261219/Model_R3_4K/)。[摄影脚本](render_model.py) 读取已保存的 `RL01_Master.blend` 的 M4 第一槽 PBR 分件集合，机位为 `05_Pad 06_Tail 07_Saddle 08_Case 01_Front`。整体沿用 R2 前侧机位，四组近景增加斜向条灯。大图在本批根目录，预览在 `Inline/`，材质与机位信息在 [frames.json](F:/FPSGAMEData/ArtReviews/Weapons/RedLaser_20261219/Model_R3_4K/frames.json)，工作日志为 `Work/RedLaser_20261219/Render_R3/cycles.log`。本次未回写模型或贴图。

| 位置 | 长枪原尺寸下的做法 |
|---|---|
| 顶部压键 | 两组各三条凸筋，高 0.76 mm，宽 1.055 mm。两端收圆，边缘向顶部收窄，避让电源标记 |
| 尾部按键 | 9 条凸筋，高 0.66 mm，宽 0.995 mm。按键胶面内收 0.28 mm，凸筋最外端与 R1 概念高模相同 |
| 螺钉 | 外壳两侧 6、光学前罩 4、顶部 4、尾盖 4、夹座 4。22 处沿壳体真实切孔，螺钉顶面低于宿主平面约 0.17–0.49 mm，六瓣槽再下沉约 0.40–1.11 mm |

紧凑版沿用 0.70 倍。防滑筋采用独立橡胶区域，MaterialID 为 18，仍共用同一套 4K 材质。移除原按键防滑纹、螺钉的平面转印源，按新几何重烘法线、AO 与其余贴图。实体高度已写入网格，避免叠加相同高度的位移。按键和紧固件使用独立的截面简化，保留三档的凸筋与内凹槽。主体三档为 42,742 / 18,392 / 8,668 三角面，另计各自底座。

## 制作与恢复

[重建入口](build_model.ps1) 默认生成 R3，重建旧配方传 `-Revision R2`。重建使用同级 `Concept_R1`、原适配件与 R2 共用脚本。[凸筋与沉孔构造](detail_r3.py) · [展开](atlas.py) · [烘焙](transfer.py) · [材质](finish.py) · [分级截面](detail_lods.py) · [装配与输出](deliver.py)。本批按步骤后台制作，工作目录 `Work/RedLaser_20261219/Model_R3/`，可编辑成品已包含高模。NAS 待备份。已按要求补充成品渲染，未做装枪或游戏测试。
