# 写实衣物和双怪物发布 · 2026-12-22

[写实成衣 SKILL](../../../skills/_shared/ue5-clothing-workflow/references/garmentlab-production.md) · [溺亡修女最终输入](../../../SourceAssets/DrownedNun/Final_R16.md) · [枯枝兜帽最终输入](../../../SourceAssets/BriarHood/README.md) · [R15 联机与资源证据](../../../SourceAssets/DrownedNun/Closeout_R15.md) · [本机正式包清单](packages.json) · [归档统计](retired.json)

仓库保存自编程序、脚本、工具版本锁、参数和恢复说明。UE 二进制、用户模型、原始扫描、外部依赖、贴图、声音及本机工作档案留在本地，恢复需配套正式资源。D 盘实际工程为 D:/FPS3D/FPSGAME，Content 联接至 F:/FPSGAMEData/Content。第三方工具按各自许可取得，安装入口见 [GarmentLab](../../../Tools/GarmentLab/README.md)。本次未分发第三方工具源码或软件包。

## 远端与工作站版本差异

工作站主分支落后且有大量并行暂存工作。本次在独立、无检出索引上从远端 main 构建提交，保留原暂存区与历史。共享文件按功能增量合入。旧仓库即时射击仍在 FPSGAMECharacter.cpp，本地已拆到 FPSGAMECharacterFiring.cpp。按两版实际入口接入同一盾面查询。

远端缺少本机的完整命中结算、预加载注册表和支持 T3 锚点、出场烟雾及房间轮询的新地牢控制器。对应的自编差异在下列补丁中，作为工作站恢复依据。恢复时先取得配套基线，检查是否已有对应入口，再按上下文合入。地牢补丁使用零行上下文，匹配原版后先运行 `git apply --unidiff-zero --check`。不要在已有接入的本机重复应用。

- [枪弹结算、回溯与拦截](ColdSteelPlayerHitSettlement.cpp.patch)
- [角色预加载](MonsterPreloadRegistry.cpp.patch)
- [T3 房间状态](HedgeMazeProgressionSubsystem.h.patch) 和 [权威触发、锚点与回收](HedgeMazeProgressionSubsystem.cpp.patch)

本地实际版本已完成 R15 构建和两组回环联机排查。历史统计不代表此远端树能单独编译或带资源运行。本次发布只检查文件范围、文本差分、恢复路径、脚本与技能结构，未启动 UE。

## 整理

旧过程版、临时宿主和检查文件移入同盘 trash。没有跨盘删除或回收空间。保留最终游戏包、完整可编辑角色、独立成衣、原件和当前重建所需的高模、纸样、输入数组、工具环境及签收数据。原路径与逐文件散列在 [StorageLayout](F:/FPSGAMEData/ArtProduction/StorageLayout/GarmentLabFinal20261222/)。同批 [恢复脚本](../../../Tools/Monsters/DrownedNun/FinalR16/restore.py) 支持按组复制，临时宿主使用当前工程重新建立。
