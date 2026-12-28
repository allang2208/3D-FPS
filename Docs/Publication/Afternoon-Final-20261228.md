# 午后与白龙 · 终稿及恢复

本次在 D 盘正式 FPSGAME 工程内按远端 main 重放午后改动。共享文件按功能提取，保留远端原有的库存、酒馆、阅读器与打包设置。当前开发工作区包含其他尚未发布的工作，不能以整个工作树替代发布树。

## Git 内容

- [午后角色与动作](../../SourceAssets/Afternoon/README.md)、[角色模块](../../Plugins/AfternoonTraveler/Source/)、[制作工具](../../Tools/GarmentLab/Afternoon/)和角色对应的 Cook 条目。
- [《午后的笔记本》](../../SourceAssets/AfternoonNotebook/README.md)首册、续页及游戏内文字，书籍读取和翻页、商店单册售卖、库存操作与掉落分支。交易数据和库存仍由原系统处理，阅读本身只作用于本机。源码版的库存分支按远端既有接口接入，保留远端其他物品逻辑。
- 仅交付可公开的自有文本、源码与恢复说明。引擎、第三方工具、生成模型、用户原件、UE 包、原画与贴图、图标、动画曲线、打包水线、视频、日志、缓存和 NAS 归档不随 Git 分发。需要原始授权环境及本机制作源恢复。离线对照不等价于游戏内测试，远端裁剪版未独立编译或打包。

## 资产恢复

旧版概念稿和 144 帧分镜已放进 `extras.zip`，不作为当前时序依据。若继续设计多天气过渡、空间音效或反向变身，可按需取回 `concept/Afternoon-Tideline-Plan.html` 查看原意，动作同步以已选《引星》168 个时间间隔为准。

从本机最终备份取回 `Content/Characters/Afternoon` 中终稿及依赖、Kaitlin 骨架和待机、Niagara 拖尾、`Content/Items/AfternoonNotebook`、图册书壳、书页插图与图标。恢复形态对应的可编辑文件和 `SourceAssets/AfternoonNotebook/20261226-R1` 下美术资产。把 `SourceAssets/Afternoon/Tideline/R3/Fx/TideR3.bin` 同步到 `Plugins/AfternoonTraveler/Resources/TideR3.bin`。该二进制在插件 Build.cs 注册为 UFS。保留的 [模型回读表](F:/FPSGAMEData/ArtProduction/Afternoon/Hub/Closeout20261228/models.json) 含退役前的历史版本，实际引用以终稿索引和代码为准。

本次隔离批次为 [Y 盘 trash](Y:/备份/trash/FPSGAME-Afternoon-20261228-1212/)。[外部清单与回执](F:/FPSGAMEData/ArtProduction/Afternoon/Archive20261228/)独立保存。恢复单个文件时，从对应的 `*.verified.json` 找到 `source` 和 `member`，在空目录中解出该条目，核对字节数与 SHA-256 后恢复到原实盘路径。不要覆盖已更新的文件。按 `*.removed.jsonl` 中的 `transferred` 统计已从工作盘移出的文件，ZIP 的大小只计入归档介质占用。旧版整体验证时先恢复历史输入和原来的目录联接。
