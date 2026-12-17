# V47 · T6 黑曜日晷中庭接入及主题房传送

[制作索引](../../../../Docs/Production/README.md) · [房间生成器](../../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) · [正式目录](../../../../Content/ColdSteelData/hedgemaze_catalog.json) · [本批回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA47/published.json)

## 房间和命令

单机或房主进入迷宫后可在控制台输入以下命令。传送沿用当前布局，不切换种子。

| 命令 | 用途 |
|---|---|
| `fps.HedgeMaze.TeleportRoom list` | 显示本局种子及实际分路 |
| `fps.HedgeMaze.TeleportRoom T6` | 黑曜日晷中庭西侧入口 |
| `fps.HedgeMaze.TeleportRoom T6 center` | 日晷西侧 265 cm，面向碑身 |
| `fps.HedgeMaze.TeleportRoom Sundial` | 同 T6，也兼容旧输入 T6l |

2026-12-17 的游戏日志记录了种子 9496338 在中路第一处主题槽生成 T6。旧命令把 T6l 作为完整房号，未匹配到 T6。V47 仅为这一误输入加大小写不敏感的别名，保留严格的数字房号。主题房传送启用目标碰撞处理，失败会明确报告，成功记录实际位置。T2 的中心落点也避开石盆。

## 随机池

[主题目录及绑定](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA47/bindings.json) 中的 T1 月光骸骨庭院、T2 哭泣荆棘回廊、T3 沉陷圣泉迷苑、T4 棘钟石碑广场、T5 低语界碑花园、T6 黑曜日晷中庭共同参与。按主题 ID 配对内置项，补缺、去重后复用原种子洗牌，左、中、右各分配两间。现有六间每局各一次。将来扩至六间以上时，仍从全部有效候选中无放回抽六间。模型选择不依赖分路、槽位或坐标。

## 制作与恢复

- 从 [V36 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA36/HM36_ObsidianSundial.blend) 经 [build.py](build.py) 合并完整 12 部件，写入[独立制作目录](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA47/)。保留 550 cm 碑身、倾斜铜环、分度、石座及地面时圈。[材质](sundial.ush) 用原石材和旧铜贴图，按面区分十种表面，延续天气湿度。
- [stage.py](stage.py) 创建独立宿主，[author.py](author.py) 生成 Nanite 网格及材质。石阶、碑身、倾斜铜环使用 50 个简化碰撞盒。地面时圈不增加阻挡。[制作参数](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA47/settings.json)
- [bind.py](bind.py) 更新 T6 中心件、石座落叶及目录绑定。[publish.py](publish.py) 按改前散列发布到 /Game/Dungeons/HedgeMaze/PlanA47。火盆使用 V35，沿对角线 ±(367.34, 203.62) cm 生成。沿用 V46 封顶门套和已有灯火管理。日晷刻度作场景装饰，没有新增计时玩法。
- [V46 回退原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261217-PlanA47/Before/) 保留原生成器与目录。回退时保留后续独立修改，同步恢复两处变更，再编译 FPSGAMEEditor。NAS 待备份。[构建日志](../../../../Saved/BuildEditor/build-20261217-095149.log)。制作完成时未运行游戏。后续单机实测见下。

## 树篱墙中景叶簇提案

[墙面局部与距离示意](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261217-PlanA47/HedgeWall-Study.html) · [可编辑页面](Review/wall-guide.html)。沿用 V36 和 V47 同机位图，针对墙身枝叶、距离分级及门肩净空提出调整方向。仅为提案，未修改资产、生成逻辑或性能配置，恢复基线仍为 V47。

## 2026-12-17 单机实测

[交互对照页](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261217-PlanA47/index.html) · [落点明细](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA47/landings.csv) · [正式记录](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA47/B/run.txt) · [日光补拍](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-PlanA47/Day/run.txt)

- [host.py](Review/host.py) 在 Work/HedgeMazeCamp/A47Play 隔离 Saved 和模块清单，沿用正式 Content 及 09:54 版 UnrealEditor-FPSGAME.dll。仅在私有 Probe 目录通过 FPSGAMEEditor 构建 [CourtObserver](Review/CourtObserver.cpp)。[attach.py](Review/attach.py) 将记录模块放入私有 Game 工程。未修改正式游戏模块、存档或地图。
- 以独立游戏进程进入 /Game/GameMaps/Design/L_HedgeMaze_Subject。使用 -game -RenderOffscreen -d3d12 -sm6 -ClearwaterNoMenu -SkipStartupMenu -ResX=1920 -ResY=1440 -ForceRes 和 -CourtOutput 指定新目录。初次 A 受启动菜单暂停影响，排除在结果外。B 使用 -CourtHour=18。Day 使用 -CourtHour=14 -CourtShort，单独补拍 9496338。仅在测试进程关闭角色受伤，保持角色碰撞及原场景照明。记录相机时隐藏玩家自身。
- 种子 9496338、73109、32861、381107、2048971、7654321 共 36 个主题房，全部 6 种布局可达，生成器报告重叠数为零。每局按主题核查中心件数量、分路及槽位，执行 6 次默认传送、6 次中心传送及 1 次 T6l。控制台回执、坐标与移动组件落地结果匹配共 78/78。未测多人和战斗门禁。
- [plates.ps1](Review/plates.ps1) 按原相机比例去掉截图上下黑边并排展示，原图另存。[report.py](Review/report.py) 从落地记录和游戏日志生成对照页。Blender 的 01、05、07 是原庭院，03、04 是模型棚拍。实机与参考采用相同相对机位和水平焦距，保留各自光照。黄昏暗面、铜绿与矿脉、叶幕和湿地反光仍有差距。
