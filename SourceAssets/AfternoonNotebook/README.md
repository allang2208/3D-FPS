# 午后的笔记本

2026-12-27 已追加第十二篇[《借伞》](Entries/20261227-07-umbrella.json)。街上大晴，掌柜却给午后递来一把伞。取材于[日常形态的弧面天气屏](../Afternoon/README.md)，已单页写入[正式书页](../../Content/ColdSteelData/AfternoonNotebook/20261227-07-umbrella.json)。需要恢复时按续写流程单独发布。

2026-12-27 已追加第十一篇[《七步的海》](Entries/20261227-06-tide.json)。午后起身时，裙摆上的水纹合拢了。取材于[白龙战斗装的纸船绣线](../Afternoon/README.md)，已写入[正式书页](../../Content/ColdSteelData/AfternoonNotebook/20261227-06-tide.json)。恢复时按续写流程单独发布。

2026-12-27 已追加第十篇[《随身的屋檐》](Entries/20261227-05-eaves.json)。午后在雨天数起屋瓦和胸前的鳞片，取材于[白龙的错列胸鳞](../Afternoon/README.md)。已写入[正式书页](../../Content/ColdSteelData/AfternoonNotebook/20261227-05-eaves.json)，恢复时按续写流程单独发布。

2026-12-27 已追加第九篇[《三针蓝线》](Entries/20261227-04-cuff.json)，写于[午后的翻袖和披肩](../Afternoon/README.md)制作，承接第六篇页边的约定。恢复时按下方续写流程单独发布。

2026-12-27 已追加第八篇[《试衣时要走两步》](Entries/20261227-03-steps.json)，取材于[收腰与衣层修订](../Afternoon/README.md)。恢复时按续写流程单独发布该页。

2026-12-27 已追加第七篇[《船在玻璃后面》](Entries/20261227-02-glass.json)，写于[日常面罩与兜帽制作](../Afternoon/README.md)。恢复时按续写流程单独发布该页。

2026-12-27 已追加第六篇[《两次落肩》](Entries/20261227-01-slope.json)，写于[两种衣装](../Afternoon/README.md)的第三次支模调整。恢复时按下方续写流程单独发布该页。

## 20261226-R1 · 首册与续页

首册四篇和第一篇[续页《咖啡还热吗？》](Entries/20261226-05-coffee.json)已写入正式书页，首批共五篇、十页正文，另有扉页和目录。首册恢复后用 `py -3.11 Tools/Items/AfternoonNotebook/publish.py --page SourceAssets/AfternoonNotebook/Entries/20261226-05-coffee.json` 补入这一篇。

首版已保存闭合书体、两种材质和四张贴图，详见[资产回执](F:/FPSGAMEData/ArtProduction/AfternoonNotebook/20261226-R1/import.json)。当前 12 篇正文、4 张图片与原稿一致。[终稿恢复说明](../../Docs/Publication/Afternoon-Final-20261228.md)记录源码交付边界。

## 这本书

村庄酒馆掌柜的餐酒菜单里有一册售价 1 灵魂的旅行手记。每次买一册，占 2×2，背包或夹层中右键、双击或选「翻阅笔记本」。打开见扉页与目录，点篇名跳转，右下可直达最近一篇。沿用图册的拖页、滚轮、方向键、Home / End、双书签和合书操作。手动存仓可用，背包一键整理入仓会留下它。

书页在本机按作品版本展示。买书走现有酒馆交易和库存复制，阅读只使用拥有者的本地控制器。不把内容抄进物品或人物存档，因此老书能读到续页。联机两端使用各自安装的书页，客户端之间不互传文件。

## 续写

第一册写于 2026 年 12 月 26 日。四篇依次写一句没有说出口的话、一种颜色、两副模样、装订时遇到的小问题。原稿在 [20261226-R1/Pages](20261226-R1/Pages/)，可仿照任一稿续写。

午后在酒馆靠窗的位置记事。用第一人称，尽量写出一件具体的小事。允许没想明白，允许一张画和两行字。写有趣的失误、意外的解法、会记得的一个瞬间。不要把工单、聊天记录、私密信息、内部路径或他人未公开的工作放入游戏。

1. 每则新稿单独保存到本目录的 `Entries/YYYYMMDD-NN-slug.json`，同日两位序号，英文短名，已发布的文件名保留。配图可选，用同名 PNG，最长边不超过 2048，文件不超过 16 MiB。图放右页，横幅 3:2 最合适。无插图时右页自动手绘纸船。
2. UTF-8 JSON 的 `date` 为 YYYY.MM.DD，`title` 最多 10 字。左页 `lines` 写 1 到 14 行，右页 `margin` 写 0 到 6 行。两者都是字符串数组，每行最多 15 字，空串留白。纯画页可写一句题记。霞鹜文楷 Regular / Medium，海蓝钢笔墨、赭色日期，沿用手记的字形回退。
3. 在 FPSGAME 工程根用下列命令发布，路径换成新稿。没有画就去掉 `--art` 及路径。仅明确修订旧页时加 `--revise`。同名不同内容默认保留旧稿。发布只更新该页，图片先于正文落盘。

```powershell
py -3.11 Tools/Items/AfternoonNotebook/publish.py --page SourceAssets/AfternoonNotebook/Entries/YYYYMMDD-NN-slug.json --art SourceAssets/AfternoonNotebook/Entries/YYYYMMDD-NN-slug.png
```

正式目录为 [Content/ColdSteelData/AfternoonNotebook](../../Content/ColdSteelData/AfternoonNotebook/)，其中 `front.png` 是扉页。编辑器开发环境在书打开时订阅该目录，合并短时写入，后台读取，翻页或拖拽结束后按原文件名留在当前篇。书合上时不监听，再打开重新取页。图片按需解码，仅保留近页。成品随 ColdSteelData 的 UFS 快照分发，已交付的离线包需要更新内容。没有常驻代理或聊天采集。

## 重建 R1

- [原画和提示词](20261226-R1/Artwork/) 由内置 imagegen 绘制。Afternoon 是旅行者原稿，WhiteDragon 是按旅行者原稿重画的战斗形象，Cover 是白龙和纸船封面，Coffee 是第一页的咖啡速写。两种人物均为插画。
- [书体源](20261226-R1/AfternoonNotebook.blend)、[材质](20261226-R1/Textures/)、[FBX](20261226-R1/FBX/)、[图标](20261226-R1/Icons/) 与 [物品定义](20261226-R1/item.json)。在工程根用 `./Tools/Items/AfternoonNotebook/make.ps1 -OutputRoot Work/Notebook-R1-New` 独立重建，指定尚不存在的目录。只读复用图册的 `stocks.py`、`folio.py`、`icon.py` 和主厨手记的霞鹜文楷字体。脚本先核对四个共用输入与封面原画的版本，再生成本书的封面副本、装订、三档 FBX、贴图和 512×512 图标。生成件留在工作目录，重新制作不覆盖 R1 或正式图标。
- 需要专门重导合书时，从正式工程用 `./Tools/Items/AfternoonNotebook/import.ps1` 排入 V4.2 队列。历史图册导入命令不再作为本书入口。脚本只读取 20261226-R1 的认可输入，先核对文件散列及包归属，再构造 `/Game/Items/AfternoonNotebook` 的闭册、两种材质及四张贴图。七包齐备才请求保存。历史 [import.json](F:/FPSGAMEData/ArtProduction/AfternoonNotebook/20261226-R1/import.json) 保留，新记录按票号另存。若写盘中断，按同票 `.prepared.json` 核对七个包，禁止直接重放。
- 阅读时沿用 `/Game/Items/EquipmentBlueprint/Reader/SM_EquipmentDraft_Open` 及 CookingManual20261208 的书签、书页与纸张。图册自身的脚本和恢复清单由 BK-FOLIO-R01 管理，合书重制不改共用展卷、翻页和其他手册。
- `py -3.11 Tools/Items/AfternoonNotebook/publish.py --first-edition` 从 R1 补回缺失的四篇、扉页、三幅配图和书籍目录项。显式附加 `--restore-icon` 可补缺认可的背包图标。同名异版原位保留。续页按上面的单页方式发布，不清除已有续写。每批在写入前核对内容和目标，再按图、文、目录顺序切换。出现并发修改即停止，已改部分仅在文件身份和内容仍属于本批时回退。修订前件和中断记录位于 Content 所在实盘的 `Work/AfternoonNotebook`。阅读与目录实现见 [AfternoonNotebookReader.cpp](../../Source/FPSGAME/UI/AfternoonNotebookReader.cpp)，运行时沿用 [3D 手记阅读器](../../Source/FPSGAME/UI/ColdSteelCookingBookPreview.cpp)，交易见 [酒馆柜台](../../Source/FPSGAME/UI/ColdSteelShopModel.cpp)。
