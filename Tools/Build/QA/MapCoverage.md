# 动态地图与子关卡 · QA R6

2027-01-01。已修改工程和发布检查，未运行 Cook、打包、更新客户端或联机游戏。QA_000001、QA_000002 和 1 → 2 补丁不变，均无法补齐当前缺失的村庄建筑地图。下次获得打包授权时必须先做一次带新地图的完整 Cook，可使用 `-ReuseFrom` 共用内容相同的容器。

## 排查结果

逐图清单（本机记录）覆盖项目 Content 下 115 张地图和未启用的 VoxelFree 插件下 26 张示例地图。汇总（本机记录）记录 81,426 个注册包、514 个蓝图或数据资产，以及加载调用（本机记录）。对照两版已有的 Cook 引用清单、Stage 文件清单与源文件，现役 15 张地图中只有建筑子关卡在两版均缺失。

| 入口或用途 | 游戏实际加载的地图 | 旧版情况 |
| --- | --- | --- |
| 启动、回城、建房 | DayNight_Lighting | 两版均有 |
| 森林场景 | ForestPathStudy/Maps/L_ForestPathForest | 两版均有 |
| 村庄、教程、继续、重访 | GameMaps/L_ForestPathVillage | 两版均有 |
| 村庄建筑、居民、门和交互 | WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage | 两版均漏 |
| 村庄地形 | ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest | 两版均有，须与同名独立场景分开 |
| 采石场、铁矿、伐木场、女巫小屋 | L_ForestQuarry、L_ForestIronMine、L_ForestLumberMill、L_ForestWitchHut | 两版均有 |
| 猎人小屋、钓鱼小屋、蒸汽工坊 | L_ForestHunterLodge、L_ForestFishingCabin、L_ForestSteamWorkshop | 两版均有 |
| 设施、矿洞、树篱迷宫 | L_Dungeon_Randomized、L_QuarryCavern_Subject、L_HedgeMaze_Subject | 两版均有 |

七个据点和地形由村庄主图保存引用。建筑通过 [ForestVillage.cpp](../../../Source/FPSGAME/WorldGeneration/ForestVillage.cpp#L59) 按长包名实例化，旧版只打入同目录的 75 个资源包，未打入建筑 .umap。两版的排除清单均未主动排除该地图。它的 811 个直接依赖中，290 个未进旧版，包括 277 个静态网格、8 个材质实例、4 个材质和 1 个马厩管理员蓝图。七个据点合计 679 条直接硬引用均在旧版引用清单内，按边计数，可能涉及共享资源。逐条依赖（本机记录）

### 联机与特殊入口

- [启动菜单](../../../Source/FPSGAME/UI/TransitStartupMenu.cpp)创建房间时从主神空间监听，加入及重新连接时传入网络地址。地图以服务端当前世界为准，地址不作为本地包名登记。
- [组队切图](../../../Source/FPSGAME/Multiplayer/ColdSteelTeamTravel.cpp)区分全队 ServerTravel 与独立房间进出。[联机地牢](../../../Source/FPSGAME/Dungeons/DungeonRoomSubsystem.cpp)在主神空间加载设施，在村庄加载矿洞，客户端依复制的实例标识加载相同地图。SessionDungeon_ 加实例编号属于运行时名字。树篱迷宫按全队切图处理，返回时使用村庄主图。
- [七个据点](../../../Source/FPSGAME/WorldGeneration/ForestVillageGrassCover.cpp#L1004)按槽位选择软引用。已补上铁矿、伐木场、女巫小屋、钓鱼小屋四份地图的丘陵联机内容签名输入。联机两端需使用同一个新构建，未修改存档格式、世界 ID 或玩家数据。
- 丘陵联机检查工具的主机、返回路线与掉落实例改用现役村庄地图。保留旧存档识别和历史制作脚本。公寓、清水展示、旧地牢配方、生态设计图及开发测试地图均未发现现役玩法切图入口。M09 天花板测试及天气专项路线在缺少可选测试图时提前退出，不把大型演示地图带进玩家包。
- 世界分区的外部 Actor、运行时生成的关卡实例、单纯的当前地图名称判断不等同于独立旅行目标。清单中 review only 表示短名命中需结合上下文人工判断，不表示已自动批准打包。

## 下一次构建的约束

1. [RuntimeMaps.json](../../../Config/Packaging/RuntimeMaps.json)按完整包名登记用途。[DefaultGame.ini](../../../Config/DefaultGame.ini#L1047)显式纳入全部 15 张图，不能只写 AlwaysCook 目录。预检核对实际 UAT 参数、源 .umap、NeverCook、默认地图、据点绑定和联机签名输入。[MapLoaders.tsv](../../../Config/Packaging/MapLoaders.tsv)登记已审阅调用。新增或改变入口时先核对目标与主客机路径，再按实际调用更新登记。
2. [QA 选择清单](Audit/prepare_scope.py)独立标记 15 张地图，受保护项由 7,951 增至 7,960。原有 2,140 条可选排除不会覆盖地图。[编辑器 Cook 回调](../../../Source/FPSGAME/Development/FPSQACookScope.cpp)在本轮真实注册表中复核 World 类型与子关卡引用，并保护地图直接依赖的运行时网格、材质、蓝图、光照贴图配置及 Niagara 系统。外部 Actor 和编辑器专用数据不按松散资源强求。
3. [发布检查](Audit/runtime_maps.py)按长包名核对 ReferencedSet 和 Manifest_UFSFiles_Win64。地图必须命中 .umap，直接资源按 .uasset 匹配，短名相同或只有目录文件均不算命中。QA 同时核对本轮编号和原生回执，签名前再检查将实际发行的目录。
4. 纯代码模式要求基线带签名的地图检查回执，重新核对资源清单与源地图摘要。旧版 1 和 2 均不能直接复用为纯代码基线。地图发生变化时重新 Cook，不能通过只换 EXE 修复。

## 本次证据与边界

- UE 设置与反向引用（本机记录）确认 15 个 World、8 个村庄地图引用，7,960 个已登记包无缺失。9 项合成用例和已有离线范围用例通过。旧版 1（本机记录） 与 旧版 2（本机记录）的实际历史清单都会被拒绝。该检查覆盖可见源码、已登记加载调用、注册表与序列化引用，任意未来字符串拼接仍需人工审阅。
- 编辑器构建回执（本机记录）记录实际重新链接。只执行只读注册表和配置命令，不启动玩家游戏。新 Cook 回调、最终容器、实机进村、联机加入及重连仍待后续获准构建与实测。
- Y 盘修复前备份与本批输入（本机记录）。本批未替换正式包，未移动或删除任何地图、玩家存档和已发布补丁。
