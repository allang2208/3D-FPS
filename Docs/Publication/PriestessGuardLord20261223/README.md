# 祭师守卫 · 秘陵祭卫重铠 · Stage5Lord

2026-12-23。正式角色是 Jason 持长戟的重装人形领主。制作版本为 Stage2R8 高模、Stage2R9 分件、Stage4AttacksR9 持械整身及 Stage5Lord 游戏代码。[制作说明](../../../SourceAssets/PriestessGuardSet20261222/README.md) · [护甲经验](../../../skills/_shared/ue5-clothing-workflow/references/articulated-plate.md) · [包清单](assets.json)

## 2026-12-26 · PursuitR7

本次更新覆盖 ReachR2 至 PursuitR7。领主的受击体、动作混合与步态、普攻轮换、击退、击倒、直线追击及后退目标截击共用原先的 69 个正式包。主客端一起更新。重建受击体用 Stage5Lord 下的 pose_sample.py 和 pose_bake.py，详见[制作说明](../../../SourceAssets/PriestessGuardSet20261222/README.md)。

完整工程已接入远端枪击判定。仓库基线缺少共享的 ColdSteelPlayerHitSettlement.cpp，补齐同版共享文件后按需应用[远端枪击补丁](Integration/GuardGunHit.patch)。已有 GuardTarget 判定的工作站跳过此补丁。叶穴与预载沿用下文的独立补丁。

工作站已编译 FPSGAMEEditor，执行 `-run=PriestessGuardAudit -Backpedal -nullrhi`。20、30、60 Hz 单招共 150 场，自由交战 12 场。明细保存在本机 [PursuitR7](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/PursuitR7/backpedal.json)。该结果针对完整工作站的无界面场景，未覆盖独立仓库构建或真实网络传输。

## 恢复内容

1. [角色](../../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp)、[动画控制](../../../Source/FPSGAME/Monsters/PriestessGuardAnimInstance.cpp)、60 Hz 接触及位移采样、F6 入口、重装互斥、核心属性和韧性随源码提交。大旋风和冲刺突刺从起手分别计冷却 20 秒、10 秒。客户端按同一个动作序号、时间和过渡还原表现。联机各端需要同版代码。
2. 将获授权的 69 个正式 UE 包恢复到 `/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/`。对应工程 `Content` 下相同相对位置。共 328,101,688 字节，含 20 个动画、31 张贴图、15 个材质、三级骨骼网格、LOD 配置和旋风网格。另需原生 `/Game/AsianMale_Jason/Mesh/Body/SKM_Jason_body_Skeleton`、布料类、共用怪物行为树和正式项目依赖。外部素材、模型、贴图、用户记录、UE 二进制、编译产物和隔离文件均不进 Git。
3. 本机制作根为 `F:/FPSGAMEData/ArtProduction`。正式包恢复先用 [publish.py](../../../Tools/PriestessGuardSet/Stage5Lord/publish.py)，参数为制作根。它从 `PriestessGuardSet20261222/Stage4AttacksR9/Host/Content` 读取同名资产，只补缺失包。对照散列处理已有版本。要重新制作时保留同级 `selection.json` 和 `SourceAssets/Characters/PriestessGuardSet20261222` 中的定稿源，使用 [host.ps1](../../../Tools/PriestessGuardSet/Stage3Halberd/host.ps1) 的 `-RecoverR9` 入口独立重建，已移除从退役 R8 宿主拷贝的步骤。重建不保证与原始导入逐字节一致。运行 [bake.py](../../../Tools/PriestessGuardSet/Stage5Lord/bake.py) 时传入定稿源下的 Stage4AttacksR9 目录。编译目标为 FPSGAMEEditor Win64 Development。

## 共享接口版本

当前完整工作站已接入树篱迷宫叶穴和 MonsterPreloadRegistry。发布基线缺少这两个接口。保留该基线的 F6 生成和原生领主逻辑，在 [定向补丁](Integration/) 中交付与新接口相关的修改。只在已具备叶穴占位守卫和统一预载注册表、尚未接入祭师守卫的对应版本分别应用。用 `git apply --check --ignore-space-change` 先核对再应用，勿对已接入的工程重复运行。补丁依赖同版共享系统，不包含其他任务尚未发布的地牢、存档或 UI 逻辑。独立远端快照未作完整 UE 编译。

## 核对与隔离

完整工作站上完成 FPSGAMEEditor 编译与无界面专项检查。72 项通过，覆盖真实动画求值、提前量、10/60 Hz 命中、序列化、模拟客户端与两个临时控制器的密室流程。含完整密室接口的工作站可运行 `-run=PriestessGuardAudit -Vault -NullRHI`。未连接真实客户端，未测正式关卡、网络延迟、玩家存档奖励或 GPU 帧耗。本次收尾没有重跑游戏或 UE 导入。

- 藏起布料代理后骨骼体三档可见三角面为 142195 / 84732 / 47731，均保留 14 个显示分段。近景绑定布料。独立长戟、分件及拾取模型均有三级 LOD。旋风加法网格 7816 三角面，单段，50 米剔除。以上模型均未启用 Nanite。
- [退役统计](retired-summary.json)。同盘隔离至工程 `trash/PriestessGuardLord20261223` 和 `F:/FPSGAMEData/trash/PriestessGuardLord20261223`。未清空垃圾箱，释放空间为零。只移动实际文件，原有目录联接保留在原位。
- 外部回执位于 `F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/Retirement`。按 plan.json 查原路径、目标、散列和替代物，按 moved.jsonl 核对结果。使用 PowerShell 7 调用同目录 retire.ps1，带 `-Restore -Prefix 'Art/Stage4AttacksR8/'` 可只恢复该批源，已有文件会跳过。旧版操作说明与诊断资料随原阶段归档。未新增 NAS 快照。
