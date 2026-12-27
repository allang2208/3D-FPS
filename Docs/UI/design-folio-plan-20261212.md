# 装备与武器设计图册

## 当前版 · 20261216-FolioLesson

完成新手教程后，铁匠的「打铁修炼」和木匠的「木工修炼」共用一份角色奖励。先向任一人领料，获得一本占 2×2 的《装备与武器设计图册》。两条任务仍可分别完成，各自的教学图纸与材料独立。图册随身时可右键或双击翻阅。存入个人仓库后，学会的图纸继续记入角色档案。角色不能丢弃、销毁、出售图册或把它转入共享容器。

已开始或已完成修炼但没有图册的角色，可向对应师傅补领。若仍有旧版教学材料或图纸待补领，则同批发放。空间不足不提交整笔奖励。已有图册时沿用原件。详情见[教学发放与旧档处理](equipment-plans-20261212.md)。

## 卷五 · 20261216-Backpacks

卷五「背包」位于防具与附录之间。总目与分目使用背包印章，目录按主包扩容与独立夹层合计新增格数排序。依次为简易斜挎包、登山包、行军背包、重装远征背包、开拓者战术背包、远界智能远征背包、特勤重载远征背包。图号固定，页码随角色收录进度变化。未学习时仅保留分隔页。学满七款时分目自动分为两栏，详情返回对应一栏。F6 预览沿用原来的临时解锁。

左页沿用物品图标，叠加等高线、方位刻度与行旅手记。右页由物品表和裁缝配方生成，列出选材、固定用料和同一比例的两块收纳网格。游戏使用带动态页码与返回入口的按需加载图稿。离线图假设前卷只有锻钢样页。

[制作脚本和文案](../../Tools/Items/EquipmentBlueprint/Pages/Backpacks/) 中的 `print.cjs` 接收[原稿目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261216-Backpacks/)、[审图目录](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Backpacks/) 和 Edge 路径。引用 20261212-Engraved 纸底和手记字体。[总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Backpacks/Overview.jpg) · [离线翻阅](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Backpacks/BackpacksFolio.html) · [PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Backpacks/BackpacksFolio.pdf)。

[隔离发布入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/publish.ps1) 使用 `-Backpacks`。七张原稿为 3072×2304，正式包名为 `/Game/Items/EquipmentBlueprint/Pages/Backpacks/T_Workshop_*`。[导入回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Backpacks/import.json) · [配方与恢复说明](equipment-plans-20261212.md)。未进行游戏内测试，NAS 待备份。

## 工作防具 · 20261216-Work

卷四「防具 → 工作」仅收录户外工作套装。套装总览从头部到鞋靴依次列出五件，点击部位进入分件页，通过标签切换或返回总览。按工作服原型使用蓝色明线、裁缝尺和黄铜纽扣底纹。右侧列出面料与皮革的档位值、物防公式与工艺倍率，手套另有单件加成。页码随实际收录进度变化。四件暂缓制作的独立衣物无图页。

[文案、样式和底纹](../../Tools/Items/EquipmentBlueprint/Pages/Work/) · [共用排版](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/print.cjs) 参数依次为制作目录、审图目录、Edge 路径、`Work`。[原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261216-Work/) · [可点击翻阅](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Work/WorkFolio.html) · [PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Work/WorkFolio.pdf) · [六张拼图](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Work/Set_01.jpg)。

[隔离导入入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/publish.ps1) 使用 `-Work`，正式包名为 `/Game/Items/EquipmentBlueprint/Pages/Work/T_Workshop_*`。[6 张 UE 图版回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Work/import.json) · [工作配方与旧档兼容](equipment-plans-20261212.md)。未进行实机测试，NAS 待备份。

## 射手防具 · 20261216-Marksman

卷四「防具 → 射手」按野行射手、荒原盗贼顺序显示已学图纸。每套总览右侧可点击五个部位。单件页设部位页签及返回套装链接，按配方显示两行或三行选材表。共 12 张跨页，正式游戏按实际收录动态分配页码。两套配色取自橄榄绿与烟灰蜡麻，在工坊刻度圈外增加细叶纹。三件暂存装备不出现在图册。

[本篇文案、样式与纹样](../../Tools/Items/EquipmentBlueprint/Pages/Marksman/) · [通用排版](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/print.cjs) 参数依次为 3K 原稿目录、审图目录、Edge 路径、`Marksman`。[制作原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261216-Marksman/) · [可点击翻页](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Marksman/MarksmanFolio.html) · [PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Marksman/MarksmanFolio.pdf) · [两套总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Marksman/Overview.jpg)。

[隔离导入入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/publish.ps1) 使用 `-Marksman`，游戏包名为 `/Game/Items/EquipmentBlueprint/Pages/Marksman/T_Workshop_*`。[配方和学习规则](equipment-plans-20261212.md)。未实机测试，NAS 待备份。

[射手篇 12 张 UE 图版回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Marksman/import.json) · [FPSGAMEEditor 增量构建](../../Saved/BuildEditor/build-20261216-210319.log)。首次链接占用的模块已释放，重试显示目标为最新。

## 重甲防具 · 20261216-Heavy / 20261226-PriestessGuard

[密陵守卫总览及五件原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261226-PriestessGuard/Spreads/) · [20261226 装备收录回执](../../SourceAssets/Wardrobe20261226/README.md)

卷四「防具 → 重甲」依次排列灰钢锁子甲、骑士重甲、苍穹秘典重铠、密陵守卫重铠、破阵近战腰带。常规目录只收录已学习图纸，套装占一个条目，总览可跳转头部、上身、下身、手套、鞋靴。各部位可以切页和返回总览。腰带有独立条目和跨页。采用盾形轮廓、铆钉和连环纹底图，单件页展示选材档位、强化曲线和独立加成。审图展示本批全部条目，游戏依收录情况动态排页。

[共用排版](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/print.cjs) 依次传入制作目录、审图目录、Edge 路径及 `Heavy`。[重甲文案和纹样](../../Tools/Items/EquipmentBlueprint/Pages/Heavy/) · [3K 原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261216-Heavy/) · [可点击离线版](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Heavy/HeavyFolio.html) · [审图 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Heavy/HeavyFolio.pdf) · [四组总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Heavy/Overview.jpg)。

[隔离导入入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/publish.ps1) 使用 `-Heavy`，输出到 `/Game/Items/EquipmentBlueprint/Pages/Heavy/T_Workshop_*`。[UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Heavy/import.json) · [编辑器模块构建](../../Saved/BuildEditor/build-20261216-203954.log) · [图纸与配方](equipment-plans-20261212.md)。未实机测试，NAS 待备份。

## 魔法防具 · 20261216-Magic

卷四「防具 → 魔法」按蓝色法师、观星秘学者、星曜大法师、星律导能腰带排序。三套分别学习后显示一个目录条目，点击总览中的五行可进入分件页，标签切换头部、上身、下身、手套和鞋靴。腰带有独立条目。沿用战术篇的翻页、高亮及返回。审图展示本批全收录状态，游戏按已学习图稿动态排页。旧档与选材详见[图纸说明](equipment-plans-20261212.md)。

[共用排版](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/print.cjs) 参数依次为制作源目录、审图目录、Edge 绝对路径、`Magic`。[星盘纹样、样式和手写文案](../../Tools/Items/EquipmentBlueprint/Pages/Magic/) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261216-Magic/) · [翻阅版](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Magic/MagicFolio.html) · [审图 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Magic/MagicFolio.pdf) · [总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Magic/Overview.jpg)。

[隔离导入](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/publish.ps1) 使用 `-Magic`，首发到 `/Game/Items/EquipmentBlueprint/Pages/Magic/T_Workshop_*`。[19 张 UE 图版回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Magic/import.json)。未实机测试，NAS 待备份。

## 战术防具 · 20261216-Tactical

卷四「防具 → 战术」依次列出 ST6 战术套装、现代战术套装、暗影重装战术套装和独立的战术弹匣腰带。目录只统计已收录的套装与独立图纸。每套总览右侧五行对应头部、上身、下身、手套、鞋靴，点击后可进入单件页。单件页左侧的部位标签可直接切换，底部「返回套装」回到对应总览。套装总览和腰带底部「返回分目」回到战术目录。

19 张跨页包括 3 张总览、15 张单件页、1 张腰带页。审图假定仅有初始锻钢样页和本批四份图纸，页码为 05–42。游戏按实际收录动态生成页码、链接及返回位置。使用原物品图集的上身和腰带图标，维持原有图集编号。[目录与点击区域](../../Source/FPSGAME/UI/DesignFolioDirectory.cpp) · [图册阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp) · [学习、旧档和配方](equipment-plans-20261212.md)。

- [版式脚本](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/print.cjs) 依次传入原稿路径、审图路径、本机 Edge 路径。读取物品表与战斗属性表，使用[版式样式](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/layout.css)和[手记文案](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/copy.json)。[离线审图脚本](../../Tools/Items/EquipmentBlueprint/Pages/Tactical/proofs.cjs) 输出可点击的单文件图册及三张分组总览。
- [3K 原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261216-Tactical/) · [离线翻阅](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Tactical/TacticalFolio.html) · [PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Tactical/TacticalFolio.pdf) · [套装和腰带总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261216-Tactical/Overview.jpg)。
- [首发工具](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/publish.ps1) 使用 `-Tactical`，包路径为 `/Game/Items/EquipmentBlueprint/Pages/Tactical/T_Workshop_*`。回退至 20261215-Staffs 的图册结构时需同时处理套装归并和历史卷轴。未实机测试，NAS 待备份。

[19 张 UE 图版保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261216-Tactical/import.json) · [FPSGAMEEditor 构建记录](../../Saved/BuildEditor/build-20261216-191735.log)。本次使用正式目录和原装备图标，未启动游戏。

## 法杖 · 20261215-Staffs

卷三「魔法武器」分目「法杖」的第 01 号图稿为学徒长杖。沿用 `craft_plan_woodwork_staff` 与第 11 号图集索引。领取、持有图纸都不会收录，右键使用并学会 `woodwork_staff` 后才显示目录和详情。已学习的角色直接看到新图页。审图使用 05–06 示例页码，游戏页码根据当前收藏生成。

- [文案](../../Tools/Items/EquipmentBlueprint/Pages/Staffs/pages.json) · [版式](../../Tools/Items/EquipmentBlueprint/Pages/Staffs/spread.cjs) · [样式](../../Tools/Items/EquipmentBlueprint/Pages/Staffs/pages.css) · [阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp)。公式和插图来自 [staffs.json](../../Content/ColdSteelData/staffs.json)。木芯与加工只影响本件魔攻，物理挥击不套用工艺加成。
- [3K 源件](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Staffs/) · [高清跨页](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Staffs/01_apprentice_staff.jpg) · [审图 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Staffs/StaffFolio.pdf)。[共用工具](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) 的 `print.cjs` 和 `review.cjs` 传入制作源、审图目录、Edge 路径及 `--staffs`。
- 隔离宿主通过 `publish.ps1 -Staffs` 首次发布 `/Game/Items/EquipmentBlueprint/Pages/Staffs/T_Workshop_ue_apprentice_staff`。[UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Staffs/import.json)。如单独回退至 20261215-Shields，撤回阅读器 Staffs 版组以恢复通用详情，保留学习记录及原图纸。未实机测试，NAS 待备份。

## 盾牌 · 20261215-Shields

卷一「盾」图稿 01 为木质小圆盾。沿用 `craft_plan_woodwork_wooden_buckler` 以及原图集第 14 号索引，已学习角色沿用原记录。未学时不显示图稿。审图页码 05–06 假定只收录默认样页和本图稿，正式页码由阅读器根据角色收录动态生成。

- [文案](../../Tools/Items/EquipmentBlueprint/Pages/Shields/pages.json) · [盾牌排版](../../Tools/Items/EquipmentBlueprint/Pages/Shields/spread.cjs) · [样式](../../Tools/Items/EquipmentBlueprint/Pages/Shields/pages.css) · [图册阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp)。右页从正式表读取材料、两组选材保底、物理及魔法防御成长和原装特性。两项防御均先向下取整，计入工艺倍率后再向下取整。
- [3K 原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Shields/) · [跨页](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Shields/01_wooden_buckler.jpg) · [PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Shields/ShieldFolio.pdf)。[共用工具](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) 的 `print.cjs` 和 `review.cjs` 传入制作源、审图目录、Edge 路径及 `--shields`。
- 首发 `publish.ps1 -Shields` 已在隔离宿主保存至 `/Game/Items/EquipmentBlueprint/Pages/Shields/T_Workshop_ue_wooden_buckler`。[资源回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Shields/import.json)。如单独回退至 20261215-OneHanded，移除盾牌版组即可恢复通用详情页，不删除图纸和学习记录。未实机测试，NAS 待备份。

## 单手武器 · 20261215-OneHanded

卷一「单手武器」的图号为 01 尼泊尔弯刀、02 碳钢战斧、03 晶牙匕首。每款学习后才显示对应条目、跨页和锻造方案，图号不随学习顺序变化。合订稿按只持有锻钢样页与这三款图纸的情况示例展示 05–10 页。游戏内页码按实际收录生成。

- [图稿与文案](../../Tools/Items/EquipmentBlueprint/Pages/OneHanded/pages.json) · [锻造图稿共用排版](../../Tools/Items/EquipmentBlueprint/Pages/TwoHanded/spread.cjs) · [图册阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp) · [锻造目录](../../Source/FPSGAME/UI/ColdSteelForgingWidget.cpp)。单手武器使用独立的三列透明索引，不占用双手武器或原有 120 格图集。
- [3K 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-OneHanded/) · [总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-OneHanded/Overview.jpg) · [三幅合订 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-OneHanded/OneHandedFolio.pdf)。[共用入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) 的 `print.cjs` 与 `review.cjs` 依次接收制作源、审图目录、Edge 路径及 `--one-handed`。首发使用 `publish.ps1 -OneHanded`。
- 正式目录 `/Game/Items/EquipmentBlueprint/Pages/OneHanded/` 含三张 `T_Workshop_ue_*` 和 `T_Workshop_OneHandedIcons`。[UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-OneHanded/import.json)。回退至 20261215-TwoHanded 时仅撤回单手版组、独立索引与对应配方变更，保留玩家学习记录。未实机测试，NAS 待备份。

## 双手武器 · 20261215-TwoHanded

卷一「双手武器」共十幅。图号依次为 01 锻钢双手剑、02 魔晶双手剑、03 高地双手剑、04 苍蓝星辉·双手符文剑、05 玄螭镇岳、06 唐刀、07 斩马刀、08 锻钢战锤、09 符文战锤、10 雷神之锤。锻钢双手剑保留开卷样页，未学习时仍须学习才能制作。其余九张按角色学习记录逐项加入，排序与学习先后无关。全收录预览从 03 页到 22 页，游戏内页码按收录动态生成。

- [图稿与文案](../../Tools/Items/EquipmentBlueprint/Pages/TwoHanded/pages.json) · [排版](../../Tools/Items/EquipmentBlueprint/Pages/TwoHanded/spread.cjs) · [样式](../../Tools/Items/EquipmentBlueprint/Pages/TwoHanded/pages.css) · [卷册阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp)。右页使用正式配方、材质档位、原装属性和带强化等级的伤害公式，特性不含改造词条。
- [3K 原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-TwoHanded/) · [总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-TwoHanded/Overview.jpg) · [十张合订 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-TwoHanded/TwoHandedFolio.pdf)。[共用入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) 的 `print.cjs` 与 `review.cjs` 依次接收制作源、审图目录、Edge 路径和 `--two-handed`。
- 通过 `publish.ps1 -TwoHanded` 在隔离宿主保存并首次发布至 `/Game/Items/EquipmentBlueprint/Pages/TwoHanded/`。十幅 `T_Workshop_ue_*` 和一张透明目录图 `T_Workshop_TwoHandedIcons` 使用独立目录。索引图按图号分五列两行，不替换原 120 格图集。[UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-TwoHanded/import.json)。回退至 20261215-BowCrit 时恢复两张样页的旧图版引用与原目录读取，保留玩家学习记录。未实机测试，NAS 待备份。

## 弓系修订 · 20261215-BowCrit

三张弓类跨页统一为「暴击伤害+100%」「仅弱点暴击」，移除旧要害伤害说明，保留各自的原装特性与无声射击。原图号、图纸、配方和学习条件不变。见[直击规则与旧档处理](../Combat/direct-firearm-critical-20261215.md)。

- [修订原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-BowCrit/) · [合订 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-BowCrit/BowFolio.pdf) · [图版合览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-BowCrit/Overview.jpg)。
- [共用排版入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/print.cjs) 及 `review.cjs` 仍使用 `--bows`。[修订发布入口](../../Tools/Items/EquipmentBlueprint/Pages/Snipers/publish_crit.ps1) 加 `-Bows`，从隔离宿主仅更新原有三张图版。[UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-BowCrit/import.json) · [20261215-Bows 原包备份](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-BowCrit/PreviousContent/)。未实机测试，NAS 待备份。

## 弓类首版 · 20261215-Bows

卷二「弓」固定为 01 猎手长弓、02 高地长弓、03 边境复合弓。沿用原图纸与图标，按角色学习记录逐款加入，未学不占页。审图示例页码 05–10，正式页码按角色收录情况生成。右页按木工配方读取固定消耗和选材，分别展示木芯或金属锭的材质保底、加工加成、强化公式与原装特性。

- [图稿顺序与介绍](../../Tools/Items/EquipmentBlueprint/Pages/Bows/pages.json) · [阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp) · [3K 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Bows/) · [图版合览](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Bows/Overview.jpg) · [合订 PDF](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Bows/BowFolio.pdf)。
- [共用工具](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) 的 `print.cjs` 与 `review.cjs` 参数依次为制作源、审图目录、Edge 路径和 `--bows`。首发使用 `publish.ps1 -Bows`，正式包为 `/Game/Items/EquipmentBlueprint/Pages/Bows/T_Workshop_bow_{dark,woodsteel,frontier_compound}`。[保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Bows/import.json) · [编辑器构建](../../Saved/BuildEditor/build-20261215-220500.log)。图册单独退回 20261215-Pistols 时移除阅读器的 Bows 版组，保留原图纸及学习记录。未实机测试，NAS 待备份。

## 手枪 · 20261215-Pistols / 20261226-Complete

[06 独立跨页](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Folio/06_desert_eagle.jpg) · [印刷源和独立图纸图标](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261226-Complete/)

卷二「手枪」依装配台顺序收录 01 M1911、02 G18、03 Pit Viper 2011、04 Dan-Wesson 715、05 RSH-12、06 沙漠之鹰。04、05 标为左轮手枪，其他标为手枪。每款对应独立图纸，学习后才收录并按图号排序。未学习的图纸不占页。目录按英文标题长度调节字号，保留型号末尾的数字。

- [图稿顺序和文案](../../Tools/Items/EquipmentBlueprint/Pages/Pistols/pages.json) · [阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp) · [3K 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Pistols/) · [五幅总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Pistols/Overview.jpg) · [合订 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Pistols/PistolFolio.pdf)。审图示例页码 05–14，游戏内页码随收录情况变化。
- [共用排版工具](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) 的 `print.cjs` 和 `review.cjs` 依次接收制作源、审图目录、Edge 路径和 `--pistols`。首发使用 `publish.ps1 -Pistols`，输出至 `/Game/Items/EquipmentBlueprint/Pages/Pistols/T_Workshop_ue_{m1911,g18,pit_viper2011,dan_wesson715,rsh12}`。[UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Pistols/import.json) · [编辑器构建](../../Saved/BuildEditor/build-20261215-214538.log)。回退到 20261215-Shotguns 时移除阅读器中的 Pistols 版组，保留图纸和学习记录。未实机测试，NAS 待备份。

## 散弹枪 · 20261215-Shotguns

卷二「散弹枪」按 01 M4 Super90、02 M870 Tactical、03 Saiga 12K 排列。沿用原图纸 ID 和缩略图格位，按角色已学记录收录，未学条目不占页。学习顺序不改变图号。每份图稿左页为原图和基础介绍，右页为三栏用料、计入强化等级的整发伤害公式、原装属性和特性。

- [图稿顺序和文案](../../Tools/Items/EquipmentBlueprint/Pages/Shotguns/pages.json) · [图册阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp) · [3K 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Shotguns/) · [三幅总览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Shotguns/Overview.jpg) · [合订 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Shotguns/ShotgunFolio.pdf)。审图页码 05–10 按锻钢样页及本组三幅图稿展示，正式页码随角色收录动态变化。
- 使用 [共用排版工具](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) 的 `print.cjs` 和 `review.cjs`，依次传入制作源、审图目录、Edge 路径和 `--shotguns`。首发使用 `publish.ps1 -Shotguns`，输出至 `/Game/Items/EquipmentBlueprint/Pages/Shotguns/T_Workshop_ue_{super90,m870,saiga12k}`。[UE 保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Shotguns/import.json) · [编辑器构建](../../Saved/BuildEditor/build-20261215-213940.log)。恢复到上一版时单独移除阅读器的 Shotguns 版组，保留学习记录和图标。未实机测试，NAS 待备份。

## 狙击枪修订 · 20261215-SniperCrit

三幅图版的原装特性改为 SVD 暴击伤害+100%、SVCh 暴击伤害+100%、M24 暴击伤害+150%。旧固有要害加成已移除。图号、学习条件、伤害公式、用料和图集编号不变。详见[直击规则、数值和旧存档处理](../Combat/direct-firearm-critical-20261215.md)。

[修订版 PDF](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-SniperCrit/SniperFolio.pdf) · [新原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-SniperCrit/) · [独立制作宿主回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-SniperCrit/host.json)。

## 狙击枪首版 · 20261215-Snipers

卷二狙击枪分目固定图号为 01 SVD、02 SVCh、03 M24。按角色已使用的制作图纸过滤，已学旧角色无需重学。只持有卷轴没有阅读权限。编号固定，实际页码随已学图稿连续排列，未学图稿不显示、不占页。三张跨页使用卷二同款角饰和三栏用料，特性只读物品原装数据。

- [合订 PDF](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Snipers/SniperFolio.pdf) · [总览](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Snipers/Overview.jpg) · [SVD](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Snipers/01_svd.jpg) · [SVCh](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Snipers/02_svch.jpg) · [M24](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Snipers/03_m24.jpg)。示例页码 05–10 模拟初始样页加这三份图稿。
- [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Snipers/) · [图号与作者脚本](../../Tools/Items/EquipmentBlueprint/Pages/Snipers/) · [图纸与配方](equipment-plans-20261212.md)。先准备数据，再运行 [Rifles 的共用排版脚本](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) `print.cjs` 和 `review.cjs`，传入源目录、审图目录、Edge 路径及 `--snipers`。两页图稿统一使用项目透明图标，伤害公式包含强化等级 L。
- `board.cjs` 以源目录和 Edge 路径为参数创建拼图纹样与 12×10 缩略图集，`pieces.py` 使用 Blender 5.1 后台生成[独立工坊拼图](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Snipers/FolioPuzzle.blend)。M24 占第 120 格，原有 119 个索引不变，只有学会 M24 后才使用新版图集。后续扩充时需同步扩展缩略图容量和阅读器取样布局。
- `publish.ps1` 运行隔离宿主并只向 `/Game/Items/EquipmentBlueprint/Pages/Snipers/` 新增 14 个包。[保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Snipers/import.json)。恢复到上一版时配套恢复阅读器与分组代码及该批数据，不覆盖其他目录。未实机测试，NAS 待备份。

## 自动步枪与机枪 · 20261215-MetalOnly

卷二自动步枪和机枪共十张跨页根据[新制作配方](equipment-plans-20261212.md)重新排版。用料按金属锭、装配组件盒和精密机件组三栏显示，金属锭六选一。M249 显示 24 锭。图号、学习门槛、翻页链接及 UE 资产名沿用旧版。

- [自动步枪原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Rifles-NoWood/) · [机枪原稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-MachineGuns-NoWood/) · [自动步枪合览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-Rifles-NoWood/Overview.jpg) · [机枪合览](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-MachineGuns-NoWood/Overview.jpg) · [带书签的十页合订版](F:/FPSGAMEData/ArtReviews/EquipmentBlueprint/20261215-MetalOnly/Volume-II.pdf)。
- [排版脚本](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/print.cjs) 和同目录 `review.cjs` 沿用三路径参数，增加 `--volume-two`，机枪再加 `--machine-guns`。[合订脚本](../../Tools/Items/EquipmentBlueprint/Pages/collect_proofs.py) 以本书审图根目录为参数。示例页码 05–24 按初始样页加本批十份图稿计算，实际页码由阅读器分配。
- 已有包使用[增量导入入口](../../Tools/Items/EquipmentBlueprint/Pages/update_cost_pages.ps1)，在同一挂载点更新内容，写入前将旧图版保留到批次的 [PreviousContent](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-MetalOnly/PreviousContent/)。[正式工程命令行回执](../../Work/EquipmentBlueprint/MetalOnly/import-20261215-192819-933.log) 记录 10 张保存成功，见[正式资源清单](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-MetalOnly/import.json)。原始首发脚本仅用于空目标目录，加 `-StageNoWood` 时只制作隔离副本。未做实机测试，NAS 待备份。

## 上一版 · 20261215-MachineGuns

卷二「机枪」分目按图号 01 M249 轻机枪、02 PKM、03 201轻机枪排版。每张图稿占一组左右页。背包持有图纸不会直接收录。按角色已学记录和物品表中的配方 ID 核对后才请求该页。已学过的旧角色再次打开图册即可看到相应图版。未学的页不出现、不占页码。此分目与自动步枪各自排序，实际页码由全册收录情况决定。

- [基础介绍与图号](../../Tools/Items/EquipmentBlueprint/Pages/MachineGuns/pages.json) 和[阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp)中的 `Editions` 顺序对应。沿用自动步枪跨页及原有背包图标。特性从游戏目录取值，制作用料从装配表读取，M249 的三个材料栏旁注明六种可选金属。见[游戏材料调整](equipment-plans-20261212.md)。
- [3K 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-MachineGuns/) · [合览](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-MachineGuns/Overview.jpg) · [三页审图 PDF](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-MachineGuns/MachineGunFolio.pdf)。使用 [Rifles 下的共用脚本](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/) `print.cjs` 和 `review.cjs`，依次传入制作源、审图目录、Edge 路径及 `--machine-guns`。05–10 页为只收录初始锻钢样页与三幅机枪图稿时的示意。
- 运行 `publish.ps1 -MachineGuns` 使用隔离宿主首发到 `/Game/Items/EquipmentBlueprint/Pages/MachineGuns/T_Workshop_ue_*`，不覆盖其他分目。[保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-MachineGuns/import.json)。回退图版时只移除阅读器 `Editions` 的机枪映射，保留角色学习记录与自动步枪图版。未做游戏测试，NAS 待备份。

## 自动步枪 · 20261215-Rifles

卷二的自动步枪按固定图号排列，依次为 01 M4A1、02 AKM、03 QBZ-191、04 M16A2、05 HK416、06 A762、07 ASH-12。保留原有制作图纸。每次打开时，[阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp) 从角色实际收录的图纸 ID 解析成品，并经 `EquipmentPlans::Knows` 判定后排序、分栏和请求纹理。没有学习的条目不进入分目，也不占用图稿页码。图纸只在背包里时不解锁，已学的旧角色不必重复使用。

- [图号、介绍与特性](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/pages.json) 和 [排版入口](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/print.cjs) 复用 Engraved 羊皮纸、角饰、霞鹜文楷与游戏内透明图标。左页为原图和基础介绍，右页列出单次用料、含强化等级的公式、原装数值与特性。制作和数值表更新后需重排相应图版，图号与阅读器的 `Editions` 中的自动步枪组 顺序一致。
- [制作源和 3072×2304 无页码图版](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261215-Rifles/) · [审图 PDF](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Rifles/RifleFolio.pdf) · [整套预览](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261215-Rifles/Overview.jpg)。使用装有 Playwright 的 Node 运行 `print.cjs`、`review.cjs`，依次传入制作源目录、审图目录和 Edge 路径。审图页码 05–18 仅模拟锻钢样页加七幅图稿，游戏中由角色收录情况决定实际页码与返回分目位置。
- [首发脚本](../../Tools/Items/EquipmentBlueprint/Pages/Rifles/publish.ps1) 在 F 盘隔离宿主导入，仅新增 `/Game/Items/EquipmentBlueprint/Pages/Rifles/T_Workshop_ue_*` 七个资产。[保存回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261215-Rifles/import.json)。原书壳、其他图版和角色存档沿用。回退时恢复 Sections 的阅读器和头文件，配方按[制作记录](equipment-plans-20261212.md)单独处理。未实机测试，NAS 待备份。

## 分类索引 · 20261215-Sections

| 卷目 | 分目 | 分隔页章徽 |
|---|---|---|
| 卷一 · 近战武器 | 双手武器、单手武器、盾 | 朱褐交刃 |
| 卷二 · 远程武器 | 自动步枪、狙击枪、手枪、散弹枪、机枪、弓 | 靛青刻度盘 |
| 卷三 · 魔法武器 | 法杖 | 紫墨星晶 |
| 卷四 · 防具 | 战术、魔法、重甲、射手、工作 | 松绿盾徽 |

总目点击卷名进入该卷首个分目，点击类别名直接跳到相应分隔页。左页显示章徽、各类别的收录数量与当前选中项，底部可换卷或回总目。右页每栏最多五份图稿，支持上一栏与下一栏。空分目仍可进入，显示「暂未收录」。详情页的「返回分目」回到该图稿所在的栏。已收录的其他配方、改造设计、背包、马具等保留在独立附录，附录无内容时隐藏。

[分类与页序](../../Source/FPSGAME/UI/DesignFolioDirectory.cpp) 在打开图册时按角色的收录记录生成，优先使用成品类型、双手标记及套装 ID。法杖优先于近战判断，弓单列，重装战术套装归战术，苍穹秘典重铠归重甲。组内保留原收录顺序，双剑样页优先。[分卷纹章](../../Source/FPSGAME/UI/DesignFolioOrnaments.cpp) 由 Slate 在印制书页时绘制。[书页链接](../../Source/FPSGAME/Building/CookingManualView.h) 和 [阅读器](../../Source/FPSGAME/UI/ColdSteelCookingBookPreview.cpp) 共用双页坐标计算悬停框及跳转位置。

本版仅调整 D 盘源码、排版及导航，沿用 F 盘图版、图标集与书封，不新增物品或图纸，不改学习、掉落、配方和存档。恢复上一版时配套恢复 BookEsc 的 DesignFolioReader、CookingManualView、CookingManualComponent 与 ColdSteelCookingBookPreview / ColdSteelCookingBookWidget 接口。[FPSGAMEEditor 构建](../../Saved/BuildEditor/build-20261215-105730.log) 已链接，未运行游戏，NAS 待备份。

灰白绳制作图纸、工作台解锁和矿洞首通奖励见[装备制作图纸](equipment-plans-20261212.md)。原配方与改造设计的自动收录保留，`craft_plan_*` 只在成功使用后收录。

- 从背包或夹层「翻阅图册」进入，保留仓库、商店与容器原有的优先操作。进入时收起浮窗、取消背包快捷拖动。合上后优先恢复背包焦点。图册不调用厨台操作，不改变图纸学习与配方状态。
- 先按 Esc 合上书籍，松开再按 Esc 才能关闭背包。原有的其他合书方式保留。
- 首页、目录为第 01–02 页。锻钢双手剑占第 03–04 页，作为唯一的初始样页，制作需另学图纸。学会魔晶双手剑后，其图页排在第 05–06 页，其他图页顺延。记录保存在角色档案，换书或交出原件不会清空记录。
- 图册和《主厨手记》共用 [3D 书本阅读器](../../Source/FPSGAME/UI/ColdSteelCookingBookPreview.cpp)、1480×1100 等比自适应框、背景虚化和取景。撤掉书外底栏及原先为它预留的高度，保留页内指引和页码。书页按 2048×1536 排版，以 3072×2304 绘制。
- 分隔页为插页，不占用图稿页号。右页图稿行起点 y=322，每行 172。名称、图标、摘要和页码共享点击区，按下与松开在同一目标才跳转。打开或翻页结束后按当前鼠标位置更新金色呼吸框。
- 每份图稿独占一组左右页。左页按原始透明轮廓竖直等比显示物品图标和基础介绍。右页展示双手剑类型、用料、含强化等级的伤害公式、基础攻击间隔、基础攻击距离与固有特性。详情和新收录页不显示装备等级或背包占格，物品格数与实际等级保持原值。帧角使用铜金八芒星、深蓝齿圈、比例尺和圆规。后续收录的物品按目录字段绘制，保留摘要、堆叠上限和已有特性说明，不虚构属性。
- 左上丝带回卷首，右上丝带跳末页。点击或按住拖动左右纸页、滚轮、左右方向键、A / D 均可翻页。右键、Esc、B 或点击书外合上。保留图册原有的 Page Up / Page Down、Home / End 和 Tab 合上操作。
- 普通设计图仍只记录，不额外授予制作或改造权限。制作图纸须右键使用，成功扣除一卷并开放对应工作台的配方。
- [收录规则](../../Source/FPSGAME/UI/DesignFolioCollection.h) 使用 `items.json` 类别 `recipe`、`blueprint` 或类型末尾为「配方」「配方书」「设计图」「图纸」的条目。新类型也可通过 `design_folio_entry` 明确加入。背包、装备、夹层和个人主仓库会触发收录，世界物件及他人储物容器不触发。角色存档追加 `DesignFolioEntries`，只记定义 ID，合并进度取并集。已有玩家当前持有的物品可在加载时补录。旧档没有保留的历史消耗无法追溯。

## 书籍关闭顺序 · 20261212-BookEsc

| 阅读入口 | 首次按 Esc | 再次按 Esc |
|---|---|---|
| 背包或夹层打开《设计图册》《主厨手记》 | 只合上书，焦点回到背包 | 按原有面板顺序关闭背包 |
| 厨台打开《主厨手记》 | 合书回厨台 | 继续厨台原有的返回操作 |
| 炼金台打开配方手册 | 放下手册，回查看前的管理或操作界面 | 继续炼金台原有的返回操作 |

[控制器](../../Source/FPSGAME/FPSGAMEPlayerController.cpp) 按本地玩家记录当前阅读器。Slate 预处理、控制器输入和 [HUD 快捷键](../../Source/FPSGAME/UI/ColdSteelHUDWidget.cpp) 优先将关闭键交给书籍，拦截长按重复和背包切换操作。[图册与手记](../../Source/FPSGAME/UI/ColdSteelCookingBookPreview.cpp) 保留右键、点击书外、B 合书，图册保留 Tab 合书。关闭时取消拖页并释放鼠标捕获。[右键菜单](../../Source/FPSGAME/UI/ColdSteelInventoryPopup.cpp) 先收起再交出焦点。[炼金手册](../../Source/FPSGAME/UI/ColdSteelAlchemyWidget.cpp) 沿用原有的放下手册和读书收火操作。

本版仅修改 D 盘源码。书封、书页和存档沿用 OpenCase，恢复时需配套使用控制器、HUD 和各阅读器的输入处理代码。构建时一并调整 12 个图纸相关编译单元的头文件顺序，各自声明文件先于 `EquipmentPlans.h`，未改变配方逻辑。[阅读器与控制器编译](../../Saved/BuildEditor/build-20261212-162407.log) · [最终 DLL 链接](../../Saved/BuildEditor/build-20261212-163317.log) · [最新构建](../../Saved/BuildEditor/build-20261212-163344.log)。未实机测试，NAS 待备份。

## 展开书封与恢复 · 20261212-OpenCase

[设计图册](../../Source/FPSGAME/UI/DesignFolioReader.cpp) 通过 `FPrintedManual::OpenBinding` 指定 `/Game/Items/EquipmentBlueprint/Reader/SM_EquipmentDraft_Open`。加载与装配共用同一份网格路径，书签、卷页和页内纹样不变。未指定专用书封的手记继续使用原书壳。[建模与发布入口](../../SourceAssets/EquipmentBlueprint/README.md) 保留分件源稿、FBX 和首发回执。

## 上一版阅读器与恢复 · 20261212-Reader3D

每次打开由 [图册阅读层](../../Source/FPSGAME/UI/DesignFolioReader.cpp) 读取当前收录，按 [印刷图版接口](../../Source/FPSGAME/Building/CookingManualView.h) 提供目录和详情。[翻页组件](../../Source/FPSGAME/Building/CookingManualComponent.cpp) 在初始化前接收首张书页，按本书清单异步加载图版，沿用书签反馈、卷页和纸声。图册不加载菜谱插图，主厨手记仍由原菜谱控件排版。

本次为 D 盘工程源码迭代。打开时复用 `/Game/Building/CookingManual20261208` 书壳和书签，闭合模型与物品图标不变。工程 `Content` 联接到 `F:/FPSGAMEData/Content`，图册页面沿用 `/Game/Items/EquipmentBlueprint/Pages/{Learning,Silhouettes,Engraved}`。恢复时配套使用 [Learning 目录和图集](equipment-plans-20261212.md)、下方双剑图版、续页、阅读器及翻页组件的对应版本。未启动游戏，NAS 待备份。

## 历史图版与恢复 · 20261212-Silhouettes

- [目录](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261212-Silhouettes/Index.png) · [锻钢双手剑](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261212-Silhouettes/Steel.png) · [魔晶双手剑](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261212-Silhouettes/Crystal.png)。插图直接使用[锻钢原图](../../Content/ColdSteelData/Icons/ue_forged_steel_greatsword.png)和[魔晶原图](../../Content/ColdSteelData/Icons/ue_frost_crystal_sword.png)的 Alpha 轮廓。优先取 `ue_icon`，无该字段时按物品 ID 取同名 PNG。两处装备类型均用 `weaponTypeTag`。
- [排版入口](../../Tools/Items/EquipmentBlueprint/Pages/Engraved/spread.cjs) 从 [游戏伤害表](../../Content/ColdSteelData/combat-weapon-formulas.json) 读 `base`、`enhanceFlat`、`attrs[].base` 与 `attrs[].perEnhance`，与 [基础计算](../../Source/FPSGAME/Combat/CoreCombatFormula.h) 的求和顺序一致。L 为强化等级。按基础项、第一属性、第二属性分行展示，合计一次取整。图稿只说明原装公式，不加入改造、附魔及个体锻造品质等最终修正。原装无特效时不列可选改造。属性数据变更时重新排版和导入。
- 使用 Node 与 Playwright 运行 `spread.cjs <制作源目录> <审图目录> <Edge路径>`。本批制作源目录为 [20261212-Silhouettes](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-Silhouettes/)，[审图目录](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261212-Silhouettes/) 保留 3K 原稿与显示用 JPG。使用同目录 [import.ps1](../../Tools/Items/EquipmentBlueprint/Pages/Engraved/import.ps1) 在 UE 互斥下发布 `/Game/Items/EquipmentBlueprint/Pages/Silhouettes/T_Workshop_{Index,Steel,Crystal}`。新收录续页和图标集仍取自 Engraved 目录。原稿、纸底及三个旧包保留。[本批导入回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-Silhouettes/import.json)。未做游戏测试，NAS 待备份。

## 上一版 · 20261212-Engraved

[UE 资产回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-Engraved/import.json) 记录五个新版 UI 包。阅读器在 [14:22 编译](../../Saved/BuildEditor/build-20261212-142229.log) 后遇到并行模块链接阻塞，随后 [工程链接成功](../../Saved/BuildEditor/dungeon-event-closeout-20261212-r4.log)。[本批最终构建](../../Saved/BuildEditor/build-20261212-142618.log) 返回目标已是最新（0 个动作），未运行游戏或翻页测试。

- [目录和两个样页](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261212-Engraved/) 使用 [同一排版脚本的上一版](../../Tools/Items/EquipmentBlueprint/Pages/Engraved/)。`spread.cjs` 读取 [物品表](../../Content/ColdSteelData/items.json)、[有效锻造配方](../../Content/ColdSteelData/forging-recipes.json)、[原装属性公式](../../Content/ColdSteelData/combat-weapon-formulas.json) 和 [特性目录](../../Content/ColdSteelData/melee-gunsmith.json)。不读取旧档返料。该版将攻击基值与属性加成分开，距离和间隔为原始参数。两把剑的静态图稿随目录变更需要重新排版、导入。
- [封面与双剑彩绘](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-Pages/Art/) 为历史输入，当前仅沿用扉页图。[纸底和生成提示词](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-Engraved/Art/) 使用 imagegen 从[原无字纸张](F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/RawIllustrations/parchment.jpg)去除食谱花纹；`ornaments.cjs` 负责独立绘制图册边框。未改写食谱资产或布局逻辑。
- 历史批次的制作源目录为 [20261212-Engraved](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-Engraved/)。[后台导入脚本](../../Tools/Items/EquipmentBlueprint/Pages/Engraved/import.ps1) 使用 UE 批次互斥。正式挂载点为 `/Game/Items/EquipmentBlueprint/Pages/Engraved/`。Index、Steel、Crystal 是三组 3072×2304 图稿，Supplement 与 Marks 供续页排版。工程 Content 联接到 F 盘 Content。
- 旧版 20261212-Pages 的 [目录](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261212-Pages/01_Title_Contents.png)、[合排双剑页](F:/FPSGAMEData/trash/EquipmentFolio20261216/files/ArtReviews/EquipmentBlueprint/20261212-Pages/02_Steel_Crystal.png)、[导入回执](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/20261212-Pages/import.json) 和旧 UE 包保留。回退需配对恢复旧版阅读器的页码、目录命中逻辑及材质引用。未做游戏运行测试，NAS 待备份。
