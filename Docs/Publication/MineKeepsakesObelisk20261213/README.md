# 白崖深窟 · 双信物、魔晶方尖碑与蓝晶矿冢

批次 `MineKeepsakesObelisk20261213`。本次只发布本轮的文本源码、制作工具、工作流和恢复资料。游戏内资源仍从本机 `/Game` 加载。

## 直接进入源码树的部分

- [方尖碑](../../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp) 为固定首领，仅接入 F6。包含激光、召唤、震爆、旋转门、循环音频、战斗分派、数值和研究员出土同步。[制作记录](../../Monsters/MagicCrystalObelisk_GhostV3_20261212.md) 逐版列出模型、材质和音效依赖。
- 安娜的跪地和退场同步、友方注册、受控状态恢复以及人形角色的可覆写生命下限。这些改动可与原有怪物接口共存。
- [遗失的魔法书](../../Dungeons/lost-spellbook-20261212.md) 的模型制作和导入工具。书本来自 evildeer 的 book2，按 CC BY 4.0 保留原作者署名与本机授权说明。外部匕首石台母版及原有材质仍是输入。导入器单列所用的通用 FBX 与材质函数，避免依赖另一事件的完整制作器。
- [蓝晶矿冢](../../Backlog.md) 暂停于无头 V2 概念，没有新增怪物类或模型包。五类工作流经验见本次提交的 `skills/`。

## 双信物的集成边界

公开基线 `24bf7d857` 尚缺魔晶构造体、完整晶牙匕首试炼、怪物预载注册以及部分矿洞房间、帕维尔自爆和对话接口。完整工程在 D 盘保留这些实现。**只取本提交不能运行双信物全流程。** 未把同文件内其他任务的房间、角色和事件一次性引入主线。

1. [协战补丁](Integration/companions.patch) 保存完整的 `ScorchedFireMageBook.cpp`，以及安娜、本体与左手攻击、名称显示等改动。针对本次提交的源码生成零上下文补丁，限定在这一版上用 `git apply --check --unidiff-zero Docs/Publication/MineKeepsakesObelisk20261213/Integration/companions.patch` 检查。不要对完整本机工程重复应用，也不要向其他版本按行号强套。
2. [共享实现](Integration/) 的 `.inc` 是按功能保留的源码片段。路径相对于 `Source/FPSGAME/`，文件头记录完整宿主文件的 UTF-8、LF 版 SHA-256，分段注释记录对应行号。它们不参与编译。先恢复上述前置模块，再按函数语义合并事件池、房型与传送、试炼交谈、结盟标志、R12 生成、索敌、禁招及胜利退场。片段不包含前置模块的完整实现。
3. [联机与模型审计](../../Production/MineCloseout_20261212.md) 的编译及资产读回均针对完整本机工程。公开组合未另行编译，未做双端、专服或 GPU 实测。

## 本地恢复

- [制作索引](../../Production/README.md) 登记正式内容、F 盘可编辑母版及导入批次。工程的 `Content/` 指向 `F:/FPSGAMEData/Content/`。用户提供的音频、派生 WAV、参考图、字体、模型、纹理、UE 包和构建产物不随源码发布。保留 V3 纹理及母版、V4 眼窝及分件、V5–V10 生效配方与 `MineCloseout_20261212/PreChange` 回退包。NAS 新备份待登记。
- [归档统计](cleanup-summary.json) 覆盖工作素材 178 份，合计 704,204,920 字节。D 盘 111 份，F 盘 67 份，逐文件 SHA-256 无差异。旧截图、旧方案及非依赖整模导出分别在两盘的 `trash/MineKeepsakesObelisk20261213/`。归档移动未释放整盘空间。
- [逐文件清单](F:/FPSGAMEData/ArtProduction/StorageLayout/MineKeepsakesObelisk20261213/cleanup-manifest.json) 在归档目录之外。恢复时核对目标文件的大小及 SHA-256，按清单中的 destination 取回至 source。已有同名内容时另存比对。发布过程产生的索引和差异文件单独登记，不计入上述工作素材。
