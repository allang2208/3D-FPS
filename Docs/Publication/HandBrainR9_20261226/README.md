# 手脑 R9 双手锁喉发布及恢复

本次以双手从肩侧绕到身前、掌面朝向视野、逐节收拢的版本为准。头顶额外飞手方案已退役。保留怪物本身的冠手、地面预警和世界效果。见[战斗与联机复核](../../Monsters/handbrain-closeout-20261226.md)、[第一人称接入](../../Monsters/handbrain-grip-r9-live-20261226.md)、[归档摘要](cleanup-summary.json)及[正式包清单](assets.json)。

## 恢复与制作

正式工程位于 `D:/FPS3D/FPSGAME`，`Content` 联接 `F:/FPSGAMEData/Content`。下表列出同一终版的不同输入。恢复已有资产优先使用同版本保存包。重新制作时保留原骨架、材质、尸体绑定及 FleshHand 共用依赖。

| 使用位置 | 当前制作入口与保留理由 |
|---|---|
| 身体、口部和砸击 | [R2 作者工具](../../../Tools/HandBrain/R2/) 和本机 `SourceAssets/HandBrain20260910/CombatR2`。保留母版中的基础动作供 R3 读取。只导出本体与砸击 FBX，口部采样写入 HandBrainContact.h。 |
| 左右横抡与冠手 | [R3 作者工具](../../../Tools/HandBrain/R3/) 使用上述母版和 FleshHand20260926 的 Charge、LocalRig。正式制作源在 `SourceAssets/HandBrain20260910/CombatR3`。R3 的四条动作、冠手、骨架、掌印和皮肤材质仍需保留。 |
| 千手禁锢 | [R5 世界效果](../../../Tools/HandBrain/R5/) 只管理世界材质与共用网格等绑定。先恢复 R9 完整效果集再单独维护这些字段。不得用旧的视角材质覆盖 Fingers。 |
| 玩家视野 | [R9Live 配方](../../../Tools/HandBrain/R9Live/) 的 gesture.py 从 ThroatR8_20261226/bind.json 重算指骨，pose.py 与 bake.py 生成命中和躲避曲线。安装器消费 finger-tracks.json、frames.json 和效果集保存前的备份。绑定和轨迹位于本机制作批次。 |
| 复核 | [检查工具](../../../Tools/HandBrain/Closeout/) 与 Development 下的 HandBrainSealAuditCommandlet 和 HandBrainWire。复测时由 wire.ps1 重新准备隔离环境。归档中的旧模块无需复用。 |

制作批次根为 `F:/FPSGAMEData/ArtProduction/HandBrain/`。终版恢复集在 `Y:/备份/FPSGAME_AssetClean_20261226/HandBrainR9/`。Approved 包含当前使用的新增包、正式蓝图、基础网格及终版制作输入。Recovery 包含软体尸体、手指绑定和回退输入。Retired 只在还原旧方案时使用。各目录附 manifest.jsonl 与只补缺失文件的 restore.py，先用 `--dry-run` 清点。以上是专项备份，完整项目仍需原有共用资源。UE 资产、模型、纹理、录屏、照片、原始测试档案和日志不随 Git 公开发布。

本批退役文件按源盘分别移入 `D:/FPS3D/FPSGAME/trash/HandBrainR9-Publish-20261226/` 与 `F:/FPSGAMEData/trash/HandBrainR9-Publish-20261226/`。制作批次下 [Publish_20261226](F:/FPSGAMEData/ArtProduction/HandBrain/Publish_20261226/) 的 media.jsonl、final.jsonl 记录逐文件路径、SHA-256、原因和替代项。恢复前核对目标散列和原位置空缺。临时宿主联接仅按 media-links.json 记录复建。不要复制或删除联接目标。正式保留命中、侧移、左右横抡四段成片。

## Git 版本边界

主工程的暂存区包含并行修改，本批从 origin/main 建立一次性隔离工作树，按文件和代码段发布。远端角色仍使用合并的 FPSGAMECharacter.cpp，已在该文件接入跳跃、相机复位与近景偏移。当前工作区的分拆文件与新增迷宫事件使用 [分拆宿主补丁](Integration/split-host.patch) 记录改动。仅当目标具备相应宿主且尚未接入时按需应用。合并版不要重复应用。

旧主线尚无当前工程的夜袭建筑选敌接口、整套夜袭相关性覆盖与同版全怪数值表。发布保留各自既有宿主实现和属性默认值，不带入无关改动。千手禁锢始终读取当前角色魔攻 × 1.2 和 0.8 秒基础时长，本文引用的 81.6 是开发工程魔攻 68 下的结果。此处的检查结论对应本机正式构建。未对不同基线的远端快照另行编译、打包或运行。
