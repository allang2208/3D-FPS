# 灰熊 R6 · 三连击和单爪突进横扫

> [2026-12-30 终版与恢复入口](../../../Docs/Publication/GrizzlyMelee20261230/README.md)。下文按制作时状态记录，已退役的制品和改前副本见清退清单。

2026-12-29。以 [飞扑接地修订母版](Pounce.md) 为基础，沿用原骨架和网格，保留移动、受击、眩晕、击倒、死亡及飞扑。两条视频各提取了一套 30 fps、240 帧的 MoCapAnything V2 底稿。按原片清晰的手腕位置、肩部转向和承重时刻精修成 60 fps 游戏动作。

正面与侧前方同步 MP4（历史记录） · 三连击 GIF（历史记录） · 横扫 GIF（历史记录） · [完整 Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/Master/SK_GrizzlyBear_R6Claws.blend) · [带网格 GLB](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/Exports/GrizzlyBear_R6Claws.glb)

## 动作与接触时序

**当前版本 ClawDrive**　上一版与本次同机位对比（历史记录） · 三连击（历史记录） · 单爪横扫（历史记录） · [爪尖运动数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/claw_drive_report.json) · 上版备份（历史记录） · [旧文件清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/BeforeClawDrive/sha256.json)。

三连击前两下由胸肩转动带动前爪向内、向下划过。头部跟随角度减小，肘部外展，为收爪留出空间。双爪重击在下落前调整掌面，第 155 帧两侧爪尖均低于对应手腕约 15 厘米。横扫保留 50 厘米推进，越过中线后向下收，第 58 帧右爪尖由高于腕部约 9 厘米改为低于腕部约 6 厘米。数值按 60 Hz 角色曲线和 LOD0 前掌最前端 2 厘米内的代表点估算。招式时长、接触标记、根骨位移曲线沿用 Impact。

恢复时依次将 R1、R6/Claws/BeforeClawDrive、含 Rig 子目录的独立输出目录传给 [claw_drive.py](../../../Tools/Wildlife/GrizzlyBear/Attacks/claw_drive.py)。它使用上一版母版数据，沿用同一条视频的动作时间轴。再从 R6/Pounce 母版按下方 Blender 步骤烘焙。原片和最初的动捕数据仍在 R6/Claws 下的 Original 和 Raw。

### 上一版的调整记录

**Impact 微调版**　同机位原速对照（历史记录） · [挥击轨迹数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/impact_report.json) · 上版母版、导出、预览和 UE 原件（历史记录） · [修订前清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/BeforeImpact/sha256.json)。

原版右前掌转向与前臂不同步，收爪时前臂到掌趾的折角最大约 101°。新版让转动分布到上臂和前臂，沿前臂约束掌尖方向。起手时右肩先展开，扫过身体中线后头颈保持朝向目标，回收时掌尖在落地前逐渐转平。新版该折角峰值约 50°。以 60 Hz 的右前掌最前端顶点估算，横扫的横向跨度约 2.04 米增至 2.57 米，峰值速度约 16.35 米/秒增至 22.99 米/秒。这些数值仅描述动画，实际命中范围由玩法决定。

三连击第 0–118 帧沿用原关键帧。末击缩短举爪后的停顿，两掌同时向前下方发力，落掌后肩胸继续下沉缓冲。右爪下落峰值速度约 10.61 米/秒增至 18.19 米/秒。

### 现行动作时序

| 动作 | 角色自身出爪侧 | 起始、击中、结束帧 | 秒 |
|---|---|---|---|
| AttackTripleClaw | 左 | 36、40、46 | 0.600、0.667、0.767 |
| AttackTripleClaw | 右 | 82、86、92 | 1.367、1.433、1.533 |
| AttackTripleClaw | 双爪同时 | 151、155、161 | 2.517、2.583、2.683 |
| AttackSingleSweep | 右 | 47、51、56 | 0.783、0.850、0.933 |

按每个动作第 0 帧计时。展示视频在动作前后各留 18 帧和 30 帧待机。橙色短线为建议接触区间，原片没有可见受击目标。

- [三连击 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/Exports/A_WL_GrizzlyBear_AttackTripleClaw.fbx) 用时 3.37 秒。原片 37971455 前两下均由右爪发力。按选定方案镜像第一次挥击，换侧承重后接右爪。末段后脚支撑、上身立起，两爪同时向前下方压落。角色根骨原地。
- [单爪横扫 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/Exports/A_WL_GrizzlyBear_AttackSingleSweep.fbx) 用时 2.42 秒。原片 f40e5edd 的白色拖影不作为掌尖位置。右爪由外向内扫过，左前掌在挥击前落下承重，右前掌制动后左掌跟步。按设计设定 50 厘米推进，原地版由角色按[逐帧累计距离](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/Rig/sweep_motion.json)移动。[根运动版 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/Exports/A_WL_GrizzlyBear_AttackSingleSweep_RM.fbx) 已含这段位移，使用时无需再叠加。

## UE 资产和恢复版本

ClawDrive 已由项目 V3.6 队列批次 `0639341086242946602-def3a13bcb23473fb70639b65b9bd04e` 原位保存三连击、原地横扫、根运动横扫。保留现有动作集、蓝图、飞扑、伤害设定和地图。[本次三段动画及同步标记](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/ue_clawdrive_saved.json) · [导入日志](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/ue_clawdrive_import.log)。未运行游戏或 PIE。

Impact 已由项目后台队列批次 `0639341075363617234-d6901a25b5394adea79cea5ccbbba14c` 原位保存三段动画和动作集。三连击的击中标记为第 40、86、155 帧，横扫的两个版本均为第 51 帧。保留原有蓝图、骨架和飞扑。[四份资产与时序回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/ue_impact_saved.json) · [本次导入日志](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/ue_impact_import.log)。原版回执只对应第一批资产。

重新制作 Impact 时，[polish_claws.py](../../../Tools/Wildlife/GrizzlyBear/Attacks/polish_claws.py) 依次接收 R1、R6/Claws/BeforeImpact、含 Rig 子目录的独立输出目录。随后按下方 Blender 步骤导出。使用 BeforeImpact 作为编辑基线，避免对同一动画重复加速。

V3.5 后台批次 `0639340771736655926-f06863250c124a2298f1a2e1da77cb2c` 已在 `/Game/Monsters/Wildlife/GrizzlyBear/R6/Claws` 新建三段 AnimSequence、DA_WL_GrizzlyBear_AnimationSet、BP_QP_GrizzlyBear。[保存回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/ue_saved.json) · [导入日志](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/ue_import.log)。新动作集继承 R6/Pounce，`PlayTemplateAction` 使用 `AttackTripleClaw`、`AttackSingleSweep` 或原来的 `AttackPounce`。模板只采样原地版，根运动版本单独供支持根运动的角色使用。

每段动画的 `ClawTiming` 轨道含每次出爪的 Begin、Impact、Release 同步标记。模板的单接触区间仅对横扫赋值。三连击保留三个分开的区间，见[时序与源帧对应表](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/authoring.json)。本次仅微调这两招，不改伤害、AI、地图、联网逻辑或其他动画。已按用户要求复看两招，未做游戏内测试，未另作 NAS 备份。

[制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Claws/) 的 Original 保存两条原片，Raw 保存 BVH、位置与旋转预测和原始模型，Rig 保存精修曲线。恢复时保留原版，复制 Original、Raw 到独立制作目录并建立 Rig 子目录。[精修脚本](../../../Tools/Wildlife/GrizzlyBear/Attacks/fit_claws.py) 的三个参数依次为 R1、R6/Pounce、独立制作目录。脚本先修正躯干高度，再以固定的世界空间接触点解算支撑肢体。可直接复用 Rig/BearMotion.npz 和 authoring.json，使用 Blender 5.1 后台加载 R6/Pounce 母版，通过 [author_bear.py](../../../Tools/Wildlife/GrizzlyBear/author_bear.py) 的 `-- <独立制作目录> --claws` 追加动作。[GLB 导出](../../../Tools/Wildlife/GrizzlyBear/export_glb.py) · [双机位展示](../../../Tools/Wildlife/GrizzlyBear/Attacks/present_claws.py) · [UE 发布](../../../Tools/Wildlife/GrizzlyBear/import_bear.py)。
