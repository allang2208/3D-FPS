# QBZ-191 碳纤维螺旋过热系统

2026-12-18 更新。黑曜后托已合并为带托腮板款，[旧 ID 兼容与归档](../QBZ191Skeleton_20261218/R1/README.md)。下文涉及双版本的段落为历史制作记录。

2026-12-16 · 保留 V5.1 模型与 `qbz191_obsidian_system` 解锁 ID。原「黑曜枪身系统」及设计图使用新显示名。配套弹匣由 [191 / 201 聚合物透明弹匣](../PolymerMagazine191201_20261216/README.md) 单独管理。

- [正式游戏条目](../../Content/ColdSteelData/gunsmith.json) 和 [设计图](../../Content/ColdSteelData/items.json) 的可重建定义在 [definition.json](../../Tools/QBZ191Obsidian_20261215/Overheat/definition.json)。常驻射速+15%、换弹速度+10%（两种换弹）、后坐力-45%、稳定性+20%。间隔及换弹时长用速度的倒数。

## 螺旋升温 · 2026-12-16

[运行时组件](../../Source/FPSGAME/Weapons/QBZ191HeatComponent.cpp) 按每把武器的实例 ID 记录热量，每发+5，最多 100。停火 3 秒后每秒散热 10 点。换弹期间暂停散热，结束时不补扣。换下的武器按原时间继续散热。切回时恢复这把武器剩余的热量。只在当前角色存续期间保留。

| 发射时热量 | 射速相对标准值 | 物理伤害 | 物理穿透 | 目标穿透 |
| --- | --- | --- | --- | --- |
| 0～49 | 115% | 无加成 | 无加成 | 无加成 |
| 50～74 | 115% | +10% | 无加成 | 无加成 |
| 75～99 | 105% | +20% | +50% | +1 |
| 100 | 85% | +35% | +50% | +1 |

- 各档射速已包含枪身常驻加成，其他来源独立计算。物理穿透加算，上限 100%。按本发升温后的档位结算，服务端用已接受的发射记录保留该发数值。玩家与机枪塔共用热量规则。50 点起渐红，100 点使用金红熔融特效。
- 本轮只启用螺旋升温，取消初版直接致残。没有印记、引爆或超载。
- [本轮回执和恢复源](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/Overheat/SpiralRise/) 中的 `catalog.json` 记录两份目录的写入，`BeforeSource/` 和 `BeforeRegistration/` 分别保留变更前的源码、定义和游戏目录。仅针对本功能差异恢复，避免覆盖并行改动。改装说明用 `register.py --catalog-only` 更新。游戏包和原有配件不变。
- [本轮 FPSGAMEEditor 构建回执](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/Overheat/SpiralRise/Editor.log) 记录 1207 个构建步骤，FPSGAME 和 ColdSteelNet 模块链接成功。按项目规则未启动游戏或进行联机、画面验收。本轮无新增 Y 盘备份。

## 初版过热外观和目录恢复记录
- [美术源](Overheat/) 含 4K 遮罩和两个着色器片段。[制作脚本](../../Tools/QBZ191Obsidian_20261215/Overheat/) 中 `bake_mask.py` 生成遮罩，`author.py` 在独立制作工程保存材质，`register.py` 写入正式目录。游戏包 `/Game/Weapons/QBZ191/Obsidian20261216/Heat` 下的 `T_QBZ191_HeatMask`、`M_SpiralHeat`、`M_MoltenCrown` 用于螺旋发红和末端熔金。保留原有表面材质。
- [初版 F 盘制作目录](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/Overheat/) 里，`registered.json` 对应发布文件，`saved.json` 对应包名，`BeforeRegistration/` 保留改名前的完整两份目录。多任务共用目录，回退时仅取上述 ID 的记录。
- 接入前 `gunsmith.json` 在 `ash12_roseline_system` 结束位置缺段。保留该条目及两侧现有内容，用 `Work/ASH12RoseLine_Passive_20261216/Before/Content/ColdSteelData/gunsmith.json` 补回 177170 字节。F 盘 `Before/` 是损坏现场，`recovery.json` 记录补段来源。[FPSGAMEEditor 构建成功](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/Overheat/Editor.log)，共享模块已链接，本批次 UBT 返回目标已是最新。未进行游戏或画面验收，本轮无新增 Y 盘备份。

## 「黑曜」V5.1 右后方外观修正

2026-12-16 · 历史外观记录

[修正后的 Blender 总装](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V5_1/Blend/QBZ191_Obsidian_V5_1.blend) · [三角度滑动对照](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V5_1/index.html) · [UE 保存回执](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V5_1/ue_result.json) · [本轮工具](../../Tools/QBZ191Obsidian_20261215/RearReview/)

V5 主体右后侧的斜杆来自美术配方的 accent 装饰，已烘进 OBS_01。俯视参考中有相似的斜向轮廓，右视原稿中该处只保留了面板和三道斜纹。按右视稿修正，移除一个独立网格岛，删去 142 个建模顶点和 280 个三角面。保留三道斜纹、橙色标记、原有 UV 和全部配件。重算该区域的环境遮蔽，消除旧暗印。V5.1 总装为 389,904 个三角面。

游戏继续使用 `/Game/Weapons/QBZ191/Obsidian20261216` 下的 SK_QBZ191_Obsidian_Manny、Textures/T_OBS_A_BaseColor、Textures/T_OBS_A_ORM。新 FBX 与 A 组贴图取自 V5_1。其余分件和游戏逻辑沿用上次接入。UE 保存时保留原骨架及材质槽顺序，重建 4 级 LOD。本次对照是 Blender 渲染，未进入游戏测试。

原始 V5 制作源保持不变，[修改前 UE 文件](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V5_1/UE_Before/)按当前游戏包的相对路径存放。本次未创建 Y 盘备份。制作工具依次为 rebake.py、resolve_ao.py、make_revision.py、inspect_rear.py 和 import_revision.py。工作缓存位于项目内 Work/QBZ191Obsidian_20261215/RearReview/。重建制作源需要 V5 原始烘焙缓存，直接编辑 V5.1 打包总装无需这些缓存。下方 V5 记录保留作为历史接入入口。

---

# QBZ-191「黑曜」｜UE5 游戏接入

2026-12-16 · 外观版本 V5 · FPSGAMEEditor

[制作源](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V5/Blend/QBZ191_Obsidian_V5.blend) · [导出文件与接入记录](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/UE_20261216/) · [制作工具](../../Tools/QBZ191Obsidian_20261215/UE_20261216/) · [UE 资产](../../Content/Weapons/QBZ191/Obsidian20261216/) · [改造目录](../../Content/ColdSteelData/gunsmith.json)

## 使用入口

在工匠改造台选 QBZ-191 → 枪身主体 → 黑曜枪身系统。普通工匠模式沿用设计图册规则，使用「改造设计图·QBZ-191·黑曜枪身系统」解锁。调试改装沿用既有权限。本轮只接入外观，不附加战斗数值或特殊技能，不直接改写已有角色存档。

| 槽位 | 选项 ID | 外观 |
|---|---|---|
| body | qbz191_obsidian_system | 黑曜枪身系统，包含加长前段和顶部组件 |
| muzzle | qbz191_obsidian_brake | 黑曜补偿器，原厂枪身与黑曜枪身分别取对应外观 |
| magazine | qbz191_obsidian_magazine | 黑曜烟色弹匣 |
| reargrip | qbz191_obsidian_grip | 黑曜后握把 |
| stock | qbz191_obsidian_stock | 黑曜后托 · 托腮板 |
| stock | qbz191_obsidian_stock_bare | 黑曜后托 · 无托腮板 |

选择枪身时仅补齐空槽，保留其他已选改造。配件可按原有槽位另选。托腮板保留独立建模和单件资产，界面采用两款后托切换。首次选择枪身时随同下单的本套配件不重复计费，后续走常规切换规则。设计图 ID 为 mod_plan_ue_qbz191_body_qbz191_obsidian_system。

## 正式入口和恢复

- 游戏包目录为 `/Game/Weapons/QBZ191/Obsidian20261216`，总装使用 SK_QBZ191_Obsidian_Manny，沿用原版骨架。1 个骨骼模型、10 个静态模型分别使用 4 级 LOD。5 个材质读取 17 张 4K 运行时贴图，玻璃外观使用 UE 半透明着色。制作端单通道、GL 法线和高度图继续保留在 V5 源目录。
- [QBZ191Obsidian](../../Source/FPSGAME/Weapons/QBZ191Obsidian.cpp) 管理外观替换与还原。枪匠选项、设计图与服装映射分别登记在 gunsmith.json、items.json、modular_outfits.json。裸手与服装使用本次骨骼导入返回的手臂材质槽。Config/DefaultGame.ini 登记打包目录。
- [导入回执](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/UE_20261216/saved.json)列出保存的包及槽位。[目录记录](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/UE_20261216/catalog.json)保存改装项、设计图与服装槽位。CatalogBefore 目录保留本轮修改前的三份 JSON，恢复时只合并相应行，保留并行开发内容。
- 导出和导入入口依次为 export_v5.py、import_v5.py、register.py、icons.py、frame.py、import_icons.py。图标使用改造栏灰阶金属框，物品栏保留彩色目录图。工作缓存位于 Work/QBZ191ObsidianUE_20261216/。不覆盖 V5 或更早的制作版本。
- 本轮未启动游戏、未执行实机测试，未创建独立游戏包或 Y 盘归档。

---

# QBZ-191「黑曜」｜游戏外观 V5

2026-12-16 · Blender 5.1.2 · 材质复刻

[打开 V5 总装](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V5/Blend/QBZ191_Obsidian_V5.blend) · [原稿与同光对照](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V5/index.html) · [右视图](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V5/Right.png) · [托腮板](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V5/RearFinish.png) · [银灰切面](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V5/Inlay.png)

V5 延续 V4 的 15 个网格、8 份独立分件、4 套 UV 和原有游戏骨架。主文件采用右侧相机和 Cycles 棚灯视图。既有版本、UE 项目资产及游戏逻辑保持原样。

[生产目录](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V5/) 内 Blend、Parts、PBR、Inputs 和 assembly.json 同版存放。总装已内嵌使用的 17 张图。4 套 PBR 共有 37 张 4096 × 4096 PNG，原有 AO 与 16 位微表面高度图沿用 V4。反射的宏观弧度包含在法线贴图中，重新从高度图生成法线会丢失此项调整。

| 贴图 | Blender 用途 |
|---|---|
| BaseColor | sRGB 基色，照明反射由材质和场景计算 |
| ORM | Non-Color，R 为 AO，G 为粗糙度，B 为金属度 |
| Finish | Non-Color，R 为清漆权重，G 为清漆粗糙度，B 为各向异性强度，切线取 UV0_Atlas |
| NormalGL、NormalDX | Blender 使用 GL，另存反转绿色通道的 DX 版本 |
| C 组 Opacity | 烟色聚合物覆盖率，与清漆反射独立控制 |

托腮板由碳纤维底层和光滑清漆层组成。枪身亮切面与暗面、小窗、螺旋金属、橙色装饰和握把分别设置高光。普通材质预览会采用本机环境贴图，和场景渲染有差别。握把防滑区保持较高粗糙度。

[审查目录](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V5/) 的 View1、View2、View3 为参考图。V4-Right 为上次原始渲染。V4-Matched 与 Right 采用相同棚灯、镜头、分辨率及网格，只有材质不同。Blender-*.png 来自 Blender 视口。highlights.json 记录右视图指定区域的灰阶统计，说明亮度分布，不作为还原百分比。pbr.json 记录通道检查与粗糙度等分区统计，comparison.json 和 reopen.json 记录网格对照、读取总装和分件的结果。

## V5 恢复入口

直接打开打包总装或同版 [分件](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V5/Parts/)。需要重烘焙时，[本版制作脚本](../../Tools/QBZ191Obsidian_20261215/V5/) 使用 V5/Inputs 快照、V4/PBR 底图和父目录离线烘焙工具。工作目录为 Work/QBZ191Obsidian_20261215/V5/。04a_rays.py 生成表面采样，04b_finish.py 计算 UV 切线、粗糙度、清漆和纹理，05_studio.py 构建 Blender 场景。final 会写指定版本的正式目录。V4 及更早版本恢复指引见下文。

---

# QBZ-191「黑曜」｜游戏外观 V4

2026-12-16 · Blender 5.1.2 · FPSGAME

[打开 V4 总装](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V4/Blend/QBZ191_Obsidian_V4.blend) · [原稿、V3、V4 对照](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V4/index.html) · [Blender 护木视口](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V4/Blender-Detail.png) · [Blender 握把与弹匣视口](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V4/Blender-Palm.png)

依据[本轮标注](Reference/V4_markup.png)定位改动，并用无遮挡的[原始右视图](Reference/View1.png)描绘剪影。外观造型仅供游戏展示，未更改 Content、UE 装备表和游戏行为。

| 对象 | 本轮制作 | 单独场景 |
|---|---|---|
| 护木 | 重画上层开口、下沿连续凹边与三处留空，增加折面、橙色环带及螺旋金属高光 | [02 SHROUD](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V4/Parts/OBS_02_SHROUD.blend) |
| 弹匣 | 双边曲线控制弧面，透明层、纵横压筋、底部条纹、收边和内部金色装饰分层建模 | [04 MAG](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V4/Parts/OBS_04_MAG.blend) |
| 后握把 | 多圈过渡曲面、嵌片、交错凸点、软质包边及底部橙色凹线 | [05 GRIP](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V4/Parts/OBS_05_GRIP.blend) |

[生产目录](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V4/)含总装、8 份独立 Blender 场景、[33 张 4K 贴图](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V4/PBR/)、输入快照和 assembly.json。总装内嵌着色实际使用的 13 张图。A、D 沿用 V3，B、C 重新排版并烘焙。上版与本版独立存放，原有其他改造件的源资产保持不变。

| 图集 | 三角面 | UV 岛 | 面积利用率 |
|---|---:|---:|---:|
| A | 67,404 | 1,008 | 85.31% |
| B | 218,728 | 696 | 80.62% |
| C | 76,444 | 1,205 | 85.31% |
| D | 27,608 | 325 | 84.37% |
| 合计 | 390,184 | 3,234 | 83.91% |

[预览目录](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V4/)中 Blender-*.png 为实际视口截图，Study*.png 为近景渲染。滑动对照使用相同的右视图裁切区域。轮廓对照会受灯光与抗锯齿影响，不宜作为整体还原度评分。材质微纹、反光和不清晰的细小铭文为美术重建。QA.json、reopen.json、static_fit.json 分别记录网格与 UV、回读和 Blender 静态样例的接触情况。没有执行游戏内换装或动作测试。

[右视局部剪影记录](V4_silhouettes.json)按原稿的 1344 × 756 画布，在同一区域取四组外轮廓交并比中位数。弹匣从 94.55% 到 96.52%，后握把从 97.18% 到 98.11%，护木从 97.56% 到 98.25%。外轮廓统计填平内部孔位，内侧造型请看实图。整体俯视外轮廓交并比由 V3 的约 91.6% 变为约 91.3%。

## V4 恢复入口

- 直接编辑打包好的 V4 总装。精确恢复本轮中间输入可使用 V4/Inputs 和 V4/PBR。上版入口为 [V3 总装](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V3/Blend/QBZ191_Obsidian_V3.blend)。
- 新版[工具目录](../../Tools/QBZ191Obsidian_20261215/V4/)沿用父目录的 surface.py、tight_uv.py 和离线烘焙工具。工作缓存为 Work/QBZ191Obsidian_20261215/V4/。底稿、分件坐标和通道说明沿用下方 V3 记录。
- 若从头重新生成，02_form.py 读取保留的 V3/Inputs/uv.pkl，按原图像素空间重建。03_pack.py 读取 V3 审查目录的 uv_stats.json，03b_artfit.py 对末端剪影做最后的平滑调整。依赖 SciPy。04a_rays.py 和 04b_finish.py 使用图集索引 1、2。工作目录需有父版离线工具生成的 occlusion.dll，并保留 A、D 组贴图。05_studio.py 生成场景。final 会写入指定版本，下轮新制作应切换到独立版本目录。

---

# QBZ-191「黑曜」｜游戏外观 V3

2026-12-16 · Blender 5.1.2 · OBSIDIAN 为本次制作暂名。按用户交付的三张图制作，独立于「苍龙七宿」。本轮只交付游戏外观模型、PBR 和预览，未修改游戏资产或运行逻辑。

[打开总装](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V3/Blend/QBZ191_Obsidian_V3.blend) · [三视图滑动对照](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V3/index.html) · [Blender 视口](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V3/Blender-Hero.png) · [分件图](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V3/Split.png)

## 资产结构

[生产目录](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V3/)内的 Blend 为默认编辑入口。Parts 目录内每份文件包含一个分件场景和这份分件用到的贴图。总装保留项目静置骨架和场景坐标，分件场景采用各自的局部坐标。游戏资源映射见 [assembly.json](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V3/assembly.json)。

| 4K 图集 | Blender 分件库 | 三角面合计 | UV 岛 | 面积利用率 |
|---|---|---:|---:|---:|
| A | 01 BODY 主体、08 SIGHTS 顶部外观 | 67,404 | 1,008 | 85.31% |
| B | 02 SHROUD 加长一体式前段、03 CROWN 补偿器外观 | 172,772 | 722 | 85.75% |
| C | 04 MAG 烟色弹匣、05 GRIP 后握把 | 33,840 | 483 | 80.24% |
| D | 06 STOCK 后托、07 CHEEK 托腮板 | 27,608 | 325 | 84.37% |

[PBR 目录](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V3/PBR/)中，四套图集各自提供 BaseColor、NormalGL、NormalDX、Roughness、Metallic、AO、16 位 Height 和 ORM。C 另有 Opacity，共 33 张 4096 × 4096 的 PNG。ORM 的红、绿、蓝通道依次为 AO、粗糙度和金属度。BaseColor 用 sRGB，其余为数据贴图。总装将实际着色用到的 13 张图内嵌，Blender 使用 GL 法线。保留独立通道、DX 法线和高度图供后续制作使用。

## 参考与预览范围

- [原稿 1](Reference/View1.png)、[原稿 2](Reference/View2.png)、[原稿 3](Reference/View3.png) 依次为右侧、斜俯、左侧。原稿中的模糊铭文改用自绘 OBSIDIAN 系列标识。三视图棚灯和斜视特写分别布光。
- 项目底稿为 [QBZ191_RearGripSections_Editable.blend](../PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend)。其他游戏外观参考来自 [QBZ191Attachments20260913](../QBZ191Attachments20260913/) 和 [HK416QBZ191Furniture20261001](../HK416QBZ191Furniture20261001/QBZ191/)。
- 总装内 REF、SNAP 集合默认隐藏。灰色物件是原项目的静态外观样例。18 个样例按单件检查模型表面接触，其中两款宽版外观预览使用额外的 WideTrim 装饰。预览修正仅保存在本总装及清单内，未改原项目配件。三张混搭图展示选定组合，不覆盖全部组合、运行时换装或动画。
- [审查目录](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/QBZ191Obsidian_20261215/V3/)中的 Blender-*.png 为真实视口截图，Left、Right、Top 等为 Cycles 渲染。QA.json 记录网格与 UV，reopen.json 记录重新打开文件的数据，static_fit.json 记录静态接触。silhouettes.json 为原稿尺寸下 4 组边缘阈值测得的投影外轮廓交并比，不反映内部细节或材质一致性。

## 恢复记录

优先直接打开 V3 的打包总装。前两轮文件 [V2](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V2/Blend/QBZ191_Obsidian_V2.blend) 和 [V1](F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215/V1/Blend/QBZ191_Obsidian_V1.blend) 单独保留。工作缓存位于项目内 Work/QBZ191Obsidian_20261215/，清空缓存后仍可打开打包文件。

[制作工具](../../Tools/QBZ191Obsidian_20261215/)按以下顺序组织。以现有文件继续创作无需重新烘焙。正式导出参数 final 会写入指定版本，再创作时先在新版本目录工作。

1. 从同版 Inputs 复制 native.blend、addons.blend、base_pose.json、mounts.json 和 uv.pkl 到工作缓存，可恢复已排版的网格与样例。另需项目原有的 QBZ191Attachments20260913/geometry_inputs.json。项目参考发生变化时，可通过 Blender 的 base_scene.py 和 fit_variants.py 更新参考副本。
2. 重新制作网格与 UV 时，Python 3.11 依次使用 02_form.py、03_pack.py 和 03b_seat_inlays.py，依赖 NumPy、Shapely、trimesh、Numba、OpenCV 等。
3. 重新烘焙时，BuildOcclusion.ps1 在工作缓存构建离线 AO 工具。04a_rays.py 使用项目 UE 5.8 附带的 Embree，04b_finish.py 生成材质通道。已有贴图可直接使用同版 PBR。
4. Blender 后台脚本 05_studio.py 读取缓存，check 模式使用工作缓存内 PBR 并输出草稿。final 模式使用正式 PBR，写入总装、分件与清单。Left、Right、Top、Hero、Split、Body、Carbon、End、Mag、Stock、FactoryMix、Alternate、AltGrip 为可选画面。
5. 本轮按用户要求使用 06_report.py、contact_check.py、07_open_check.py、08_viewport.py、09_outline.py、10_mix_check.py 生成记录和视口图。compare.html 是审查页面模板。
