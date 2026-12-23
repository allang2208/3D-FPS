# 负碑刑徒 V47 · 定稿与恢复

2026-12-23。本次只发布负碑刑徒对应的运行时代码、文本配置、制作工具、恢复目录和经验。UE 资产包、模型、贴图、音效、作者工程、隔离文件及本机日志均不进入 Git。正式资产共 155 包，284,074,027 字节。[包名、SHA-256、动作来源与槽位](assets.json) · [历史收尾及联机记录](../../Monsters/LoadbearerClosing20261223.md)

## 运行与制作

- [角色](../../../Source/FPSGAME/Monsters/LoadbearerLord.cpp) · [预判跳劈](../../../Source/FPSGAME/Monsters/LoadbearerLeap.cpp) · [刚体和链条](../../../Source/FPSGAME/Monsters/LoadbearerStoneBody.cpp) · [震碑](../../../Source/FPSGAME/Monsters/LoadbearerResonance.cpp) · [护体与破碑](../../../Source/FPSGAME/Monsters/LoadbearerResonator.cpp) · [音效](../../../Source/FPSGAME/Monsters/LoadbearerAudio.cpp) · [制作工具](../../../Tools/Monsters/Loadbearer)
- 最终体型 1.25 倍，基础追击速度 219.52 厘米/秒。跳劈在 5.5 米外至 14 米内可用，起跳前预判并锁定。生命降至 60% 时切换阶段，右手投斧、卸碑、持链，战斗中可顺路拾取左手斧。震碑半径 19.5 米，每圈每目标扣一次基础 5 SAN。护体只影响本体，破坏石碑仍可打断。
- 工程入口 `Content/Monsters/Loadbearer` 对应 `F:/FPSGAMEData/Content/Monsters/Loadbearer`。保留 43 个动画包，其中 42 个槽位和 1 个备用待机。还保留 4 个骨骼体、4 个静态网格、骨架、物理、LOD 设置、材质、贴图、72 个声音与 12 个听觉配置包。现役双环石碑启用 Nanite 并有三级回退。已由新版替代的旧握把、链环和单环碑已退役。V19 的骨骼体和物理配置保留供导入及共用依赖使用。
- 制作源根为 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ObeliskCourtLords/Loadbearer`。按清单中的相对路径取输入；V6 使用 Final 下的版本。早期编号仍含现役动作、生成输入或材质。V3 两份数组供 V4 姿态求解，V37 数据供正手左斧，V41 为重砸和破碑提供骨骼求解与动作。V42 Raw 和来源记录保留，V43 FinalMasters 为已选的正式混音。恢复使用正式包和对应版本制作源；历史工具的旧预览分支不再作为投产步骤。
- 本机 [专项检查](../../../Source/FPSGAME/Development/LoadbearerAIAuditCommandlet.cpp) 在清理前完成 41 项检查，包括模拟客户端和状态同步。清退前以 AssetHygiene 读取全工程依赖与 UClass。宽泛的 Printf 目录前缀同时匹配了历史版本，另按实际枚举展开 42 个动作插槽，核对独立备用路径、共用依赖及 UE 注册表全部反向引用。90 个退役包没有来自保留包的引用。清退后保留包逐个比对原哈希，并确认 43 个动画 FBX 和 57 份 Blender 文件的 117 个外部依赖可用。没有在本次清理中启动游戏或重跑联机测试。

## 发布边界

远端基线与工作站的共享文件存在并行差异。F6 选择预载接在该基线的 GatherLordPreview 上，复用角色 GatherAssetPaths。若工程另有统一预载注册表和迷宫首领生成接口，分别参考 [预载注册表增量](MonsterPreloadRegistry.cpp.patch) 和 [迷宫生成高度增量](HedgeMazeProgressionSubsystem.cpp.patch)。本地当前工程已包含对应改动，切勿重复应用。两个补丁不包含尚未进入远端的其他系统。Git 中的源码和配置需要匹配的 UE 本机资产与项目依赖，未对裁分后的远端快照作独立构建。

迷宫补丁的上下文采用空格缩进。仅在已具备对应生成接口、已引用 `LoadbearerLord.h` 且尚未修正生成高度的版本中，用 `git apply --ignore-space-change --check` 核对，再以相同参数去掉 `--check` 应用。

## 可逆清理

- [分项统计](retired-summary.json)。共 22,737 个文件，37,425,178,720 字节，含 206 个 GIF。按用户要求全部同盘隔离，没有永久删除，释放 0 字节。D 盘位于 `D:/FPS3D/FPSGAME/trash/LoadbearerFinal20261223`，F 盘位于 `F:/FPSGAMEData/trash/LoadbearerFinal20261223`。未跟随 90 个目录联接。
- 逐文件清单及恢复脚本位于 `F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Final-V47/Manifests`。按 `retired.jsonl` 中的原绝对路径选择 JSON 数组，运行 `python restore.py retired.jsonl selection.json` 预览。补回时追加 `--apply`，不覆盖已存在目标。
- 资产快照 `Y:/备份/FPSGAME_AssetClean_20261223/LoadbearerFinal47` 对 1,126 条正式及宿主 UE 包路径按哈希存储 287 个不同对象，均已回读。需要从 NAS 恢复时使用该目录的 `manifest.jsonl` 与 `restore.py`。先按包名和哈希对照定稿清单，避免以旧覆盖新。NAS 未收录全部制作源，原料与母版仍需保留。
