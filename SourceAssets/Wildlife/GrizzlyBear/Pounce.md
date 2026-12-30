# 灰熊 R6 · 冲刺飞扑 AttackPounce

> [2026-12-30 终版与恢复入口](../../../Docs/Publication/GrizzlyMelee20261230/README.md)。下文按制作时状态记录，已退役的制品和改前副本见清退清单。

双机位 MP4（历史记录） · 循环 GIF（历史记录） · [Blender 动作母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Master/SK_GrizzlyBear_R6.blend) · [含模型的 GLB](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Exports/GrizzlyBear_R6.glb)

2026-12-29。将用户提供的 [1080p 原片](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Original/Grizzly_bear_charging_and_pouncing_163e9fb4_1080p.mp4) 裁取有效动作段，重排为一次攻击。保留 [R5](R5.md) 的网格、骨架、移动和反应动作，新增同一招的两个版本。跟拍和全景使用同一套 60 fps 曲线和 LOD0 网格，展示片首尾各加了 18 和 28 帧待机。以下时间从攻击动画第 0 帧算起。

| 阶段 | 帧 | 时间（秒） |
|---|---:|---:|
| 低头压身 | 0–33 | 0–0.55 |
| 短跃，前爪承重，后腿收至腹下 | 34–89 | 0.57–1.48 |
| 后腿蹬地至离地 | 90–112 | 1.50–1.87 |
| 主飞扑，双臂伸展 | 112–137 | 1.87–2.28 |
| 右前爪、左前爪落地 | 137、140 | 2.28、2.33 |
| 屈肘缓冲，后脚先后落地 | 141–163 | 2.35–2.72 |
| 重心回稳，接回待机 | 164–206 | 2.73–3.43 |

- [原地 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Exports/A_WL_GrizzlyBear_AttackPounce.fbx) 对应 `AttackPounce`。角色沿朝向推进时可使用[逐帧水平距离](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Rig/root_motion.json)（厘米，累计值）。这版单独播放时角色原地运动。
- [根运动 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Exports/A_WL_GrizzlyBear_AttackPounce_RM.fbx) 对应 `AttackPounce_RM`。地面根骨携带 558.6 厘米水平位移，腾空高度在 Body 上。主飞扑水平位移 200 厘米。原片中途推近并跟拍，距离按熊体长和支撑点估算。使用根运动时不要再叠加推进曲线。
- [动作时序与源帧映射](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/authoring.json) 中第 120–141 帧（2.00–2.35 秒）为一次攻击的建议接触区间。开头短跃只用于加速。未添加伤害、AI 行为、地图布置或网络逻辑。

## 落地修订 LandingLock

前掌慢放对照（历史记录） · 第 161 帧（历史记录） · [FBX 掌垫采样](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/landing_report.json) · [修订前备份](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/BeforeLandingLock/)

原版第 146–169 帧，左肘下侧先触地，防穿地修正向上平移了整副骨架。第 161 帧双掌距地约 70.2 毫米。修订在胸部卸掉部分侧倾，引导肩胛前滑，在完成躯干高度修正和待机混合后，按各爪接触帧重新求解肩、肘、腕和后腿。支撑掌的落点在世界空间固定。

以实际骨架回读两版 FBX，按 120 Hz 计算 LOD0 蒙皮掌底高度。修订后两前掌自各自接触起至收势均未离地。计入插帧时掌底最低约在地面下 2.45 毫米。第 0–140 帧原始动作矩阵、位移曲线和攻击时序不变。对照使用相同机位，按三分之一速度播放并在第 161 帧短停。

## 制作与恢复

制作源在 [F 盘 R6/Pounce](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/)。以 [原始关节定义](README.md)、[R5 母版](R5.md) 及本次 Raw、Rig 为恢复基线。其他两招的首帧和提示词见 [R6](R6.md)。

1. 视频按原始帧率缩至 1280×720 供 [MoCapAnything V2](../../../Tools/Wildlife/GrizzlyBear/VideoCapture/capture.py) 提取。RTX 3080 Ti 使用原灰熊代理骨架和 BiRefNet，输出 30 fps、240 帧。[动捕底稿](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Raw/) 包含 BVH、旋转和位置预测、日志以及[从 1080p 片源提取的轮廓轨迹](../../../Tools/Wildlife/GrizzlyBear/Attacks/track_pounce.py)。
2. 恢复时将 Original、Raw 复制到独立制作目录，建立 Rig 子目录，给 [fit_pounce.py](../../../Tools/Wildlife/GrizzlyBear/Attacks/fit_pounce.py) 传入 R1、R5、该目录。脚本以旋转和位置预测恢复躯干、颈部和四肢，结合轮廓、支撑时段和爪尖关键位置，按掌垫和蒙皮求地面接触。主飞扑单独拟合重心抛物线，保留腾空。也可直接使用现有 [BearMotion.npz](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/Rig/BearMotion.npz) 和 authoring.json。
3. Blender 5.1 后台加载 R5 母版，[author_bear.py](../../../Tools/Wildlife/GrizzlyBear/author_bear.py) 使用 `-- <独立制作目录> --pounce` 另存 R6 和两段 FBX。[export_glb.py](../../../Tools/Wildlife/GrizzlyBear/export_glb.py) 从 R6 母版导出 GLB。[展示脚本](../../../Tools/Wildlife/GrizzlyBear/Attacks/present_pounce.py) 供需要预览时使用。

## UE 资产

落地修订批次 `0639340759619907701-8f7bd32c702047398acb66ce4ebb9c33` 在原路径更新原地和根运动两段 AnimSequence。保留动作集、蓝图与骨架引用。[保存及 UE 压缩曲线回读](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/ue_landing_saved.json) · [修订日志](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/ue_landing_import.log) · [旧版文件清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/BeforeLandingLock/sha256.json)。逐帧读取落地至结束的腕、掌、趾骨，右侧 70 帧、左侧 67 帧，所有采样骨骼的高度极差均低于 0.74 毫米。此处测量的是平地骨骼动画。场景地形与角色移动仍需游戏内确认。

V3.5 批次 `0639340750861888247-fdd7caa0251e44e38e6fe9bfa0017b6f` 已将两段 AnimSequence、DA_WL_GrizzlyBear_AnimationSet、BP_QP_GrizzlyBear 保存到 `/Game/Monsters/Wildlife/GrizzlyBear/R6/Pounce`。[保存回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/ue_saved.json) · [制作日志](F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear/R6/Pounce/ue_import.log) · [导入脚本](../../../Tools/Wildlife/GrizzlyBear/import_bear.py)。

R6 模板继承 R5 的动作配置，`PlayTemplateAction("AttackPounce")` 播放一次原地版。调用方负责移动。另存的 `AttackPounce_RM` 已启用根运动，供能消费根运动的角色使用。R5 和原有地图未改。未运行游戏或 PIE，未另作 NAS 备份。
