# 白崖深窟 · 深渊鸣母、侵蚀魔法师、方尖碑与分流大厅

发布批次 `PavelChoirMineEyeR10_20261215`，公开基线 `b68ca8de5a55d40f65c819767f90943ee4dc284f`。当前工作版本沿用 D 盘工程，`Content` 联接 F 盘正式资产。仅发布可分发的文本源码、作者配方、配置改动、经验和恢复说明。

## 主线源码

- [深渊鸣母](../../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp)包括独立动作时钟、左右爪、物理击退、撕咬、尖啸提前量、晶翼风暴和软体交接。含 F6、战斗组件、行为树、怪物档案及[制作脚本](../../../Tools/Monsters/AbyssalChoirMatriarch/)。原始 Meshy 模型、贴图、骨架、蒙皮、动作、物理绑定、音频与法术材质仍需本机库。
- [侵蚀魔法师](../../../Source/FPSGAME/Monsters/ScorchedFireMageNova.cpp)包括三次血线保护、石柱遮挡、举杖与下砸时钟、独立坎肩、两秒施法间隔、重拳距离和复用音效。公开版沿用远端的敌对角色及基础平衡值，未引入本机其他任务对全局平衡和任务事件的修改。与试炼降服和转为友军有关的逻辑见下节。
- [魔晶方尖碑](../../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp)按随晶体运动的正面虹膜判定弱点。宝箱蛇和被侵蚀的左手只登记缺口。详见[弱点清单和 R10 坐标](../../Dungeons/MineEyeAndR10_20261215.md)。

## 集成边界

本机的主题房刷怪器、怪物预载注册表和法术书协战接口尚未完整进入公开主线。为避免将并行任务整体提交，本批按实际宿主提取增量，保留于 [Integration](Integration/)。四份补丁已分别在对应输入副本上试应用并比较输出。不能在缺少前置功能的分支直接应用，也不要在已接入的完整工程重复应用。

1. 具备 `BuildThemeRoomEncounterDef`、`SpawnThemeRoomEncounter`、批量烟雾与入房封门框架后，再合并 [R10](Integration/r10-theme.patch)。本机分流大厅新增六个点，入口十字镐两只、侧翼提灯两只、后排爆破两只。完整工程复用主题房计数、刷怪声与一进三出铁闸。
2. `MonsterPreloadRegistry` 可用时合并[深渊鸣母预载](Integration/choir-preload.patch)，涵盖类型、路径、批量与活体网格入口。
3. 原有[双信物协战资料](../MineKeepsakesObelisk20261213/README.md)中的事件宿主和 `ScorchedFireMageBook.cpp` 就绪后，将[敌友状态与阈值接口](Integration/pavel-book-hooks.patch)及[旧波退场](Integration/book-trailing-wave.patch)按相应函数合并。保留法术书试炼的投降下限。

补丁为零上下文，按文件名与函数复核前置版本，再用 `git apply --check --unidiff-zero` 检查。资料中列出的编链和专项检查来自完整本机工程。公开组合未独立构建，未进行实机联机或 GPU 验收。

## 检查范围

- 完整本机工程的两只首领战斗和模拟复制检查 84 项通过。方尖碑和其他三个核心的独立检查 15 项通过，退出码 0。临时场景有角色未完整挂载骨架的警告，未运行真实双端。
- 远端基线与发布候选分别运行 `Tools/Monsters/check_monster_core_stats.py`，两次均报告相同的 13 项旧六维对照差异。候选新增的鸣母与侵蚀魔法师分支匹配。公开分支仍有毒液僵尸，保留其检查。本机已退役该角色，旧对照差异为 12 项。

## 制作与恢复

- [鸣母制作记录](../../Monsters/AbyssalChoirMatriarch.md)与[资产复读](../../Monsters/PavelChoirCloseout_20261213.md)记录现役网格、动作、LOD 和物理实现。重导采用撕咬 V3、双横扫 V4、死亡 V2、尖啸 V1、风暴 V3。保留先前母版与正式骨架、材质、旧软体链和飞行碎片的供体。旧 FBX 和旧 UE 动作包不会在正式导入步骤中重新创建。
- [法师制作配方](../../../Tools/Monsters/ScorchedFireMage/Nova/)沿用 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ScorchedFireMage/MotionsColab/NovaSlam_20261212/`。选中的 A 版依赖 R15 v02、R8 v04、各自的来源记录与 `Masters/ChoiceA`。共用角色、观星服装、法杖、音频及重定向工具从完整本机库恢复。不得将源动作、母版、UE 资源或验收媒体随代码再分发。
- [归档汇总](cleanup-summary.json)记录 D 盘 4303 个文件、F 盘 351 个文件，合计 6,078,300,441 字节。归档包括拆帧、审查 GIF、一次性检查输出、废弃动作、10 个无引用旧动画包及其冗余交付物。各盘保留相对目录，恢复时从 [逐文件清单](F:/FPSGAMEData/ArtProduction/StorageLayout/PavelChoirMineEyeR10_20261215/cleanup-manifest.json) 取得原址、目标与 SHA-256，核对目标后仅恢复所需项目。发布过程中生成的工作文件独立记录。NAS 待备份。
