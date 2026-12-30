# 钟尾棘蟒 · V5 第四期

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

`Motion_V5_Phase4_20261230`。适用于树篱迷宫与开发菜单共用的 [ABelltailSerpentLord](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp)。保留 V5 警戒、移动和 [V5.1 六招](belltail-motion-v51-impact.md)，同一 36 骨绑定。本期单独替换七条受控和死亡序列，保留旧包。主客机使用同版资源与程序。

## 动作和声音

按 60 Hz 源帧编排，首帧为 0。沿用已选 R2 甲片、击退、暴露和死亡音效。前胸的受力、腹部的推挤、末端的扭转分别处理，附甲和锤头的次级摆动使用 480 Hz 求解。

| 动作 | 区间 | 对应事件 |
|---|---|---|
| `A_BT5_HitReact` | F0–41 | 头颈先闪，F4 回缩，F9 甲片余振，F15 前胸稳住。短硬直从当前姿态回待机 |
| `A_BT5_Pushback` | F0–66 | 头部后仰，腹段压低制动，F26 尾锤摩擦，约 F37 结束水平滑移。服务器对减速曲线积分 |
| `A_BT5_IdleToStun` | F0–28 | 颈部屈折，F7 受力，胸腹先落，进入低伏 |
| `A_BT5_Stun` | F0–144 | 2.4 秒循环，错开喘息、头部摇摆和尾甲轻颤 |
| `A_BT5_Stun_WeakpointOpen` | F0–216 | F19 伏地、F21 尾甲下沉、下颌张开，抬起喉核。三次敲钟反制仍暴露 6 秒，仅拉长 F27–179 的呼吸段 |
| `A_BT5_StunToIdle` | F0–43 | 下巴先抬，F16 腹甲松开，颈部略抬过头再回警戒 |
| `A_BT5_Death` | F0–168 | 先失衡再侧倒，F70 躯体着地，F114 尾锤落地，F120 后尝试转交软体尸体。无可用解算预算及迟到的静态尸体使用动画末姿 |

- [衔接](../../Source/FPSGAME/Monsters/BelltailTransitions.cpp) 按上一帧的局部速度接续，重击打断时尾锤保留较长过渡。倒伏、眩晕、起身共用低姿态，转向和受控沿用[地面支撑](../../Source/FPSGAME/Monsters/BelltailTrail.cpp)。
- [音频](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 根据服务器起始时刻定位，受击声选择与动作序号一起复制，弱点暴露复制持续帧数和破钟标记。延长暴露仅复用中段呼吸，末尾留 37 帧恢复。死亡使用[动作导出的两个落点](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase4_20261230/death_contacts.json)，错过的撞地声不会在交接物理时重播。软体结算为本地表现，最终尸体姿态可能因地面或解算预算而不同。

## 金色胶囊粒子与致残

[尾锤蓄力](../../Source/FPSGAME/Monsters/BelltailDrumFX.cpp) 使用独立的三维圆头胶囊网格、金色内芯和半透明外层。每只蛇复用一个实例组件，挂在 `tail_hammer` 到 `tail_hammer_tip` 的中点。每拍砸地前 36 帧按三拨、每拨 16 枚沿弯曲路径汇聚。由动作时钟、拍号和实例序号直接计算，触地、打断和死亡时隐藏。落地扬尘与地面波纹仍用原 R3 资源，持续砸地节奏及巨钟反制规则不变。专服不创建特效组件。

[咆哮判定](../../Source/FPSGAME/Monsters/BelltailAttacks.cpp) 在服务器确认造成伤害且目标存活后调用 [AddCripple](../../Source/FPSGAME/Combat/CombatStatusFormula.cpp)，基础持续 8 秒，标准减速 50%。保留状态免疫、减速免疫、抗性缩时和既有减速合并规则。每次攻击的四个波峰共享命中记录，不因连续波峰叠加。玩家的[状态复制组件](../../Source/FPSGAME/Multiplayer/FPSStatusReplicationComponent.cpp) 复制减速数值和到期时间。保持原有掩体、闪避、距离和房间边界规则。

## 制作与恢复

- D 盘 [制作脚本](../../Tools/Monsters/BelltailSerpent/V5/phase4.py)、[动作编排](../../Tools/Monsters/BelltailSerpent/V5/reactions.py)、[胶囊几何](../../Tools/Monsters/BelltailSerpent/V5/gold_charge.py)、[材质源](../../Tools/Monsters/BelltailSerpent/V5/gold_charge.hlsl) 和 [UE 导入](../../Tools/Monsters/BelltailSerpent/V5/import_phase4.py)。沿用 V2 骨架、几何和接地求解器、V3 低姿态与死亡末姿、V4 静态网格和材质工具、V5 待机及动作曲线。Python 3.11 执行 `phase4.py bake`，Blender 5.1 后台执行 `phase4.py -- export`，导入由 `Tools/Build/Invoke-UEPython.ps1` 持票，在新包名上操作。
- F 盘 [动作母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase4_20261230/Rig/Belltail_Control_V5.blend)、[动画和时点](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase4_20261230/FBX/Animations/)、[骨骼采样](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase4_20261230/Samples/)、[胶囊母版和三档 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/Motion_V5_Phase4_20261230/Surface/)、[导出记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase4_20261230/exports.json) 与[网格记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase4_20261230/mesh.json)。
- UE 根 `/Game/Monsters/BelltailSerpent/` 对应 [D 盘工程入口](../../Content/Monsters/BelltailSerpent/) 和 [F 盘正式库](F:/FPSGAMEData/Content/Monsters/BelltailSerpent/)，序列在 `Animations/V5/`，胶囊和金光材质在 `TailDrum/V5/`。

## 发布记录

- [正式 V4.2 共享发布批次](../../Saved/BuildEditor/QueueV2/Results/0639342045251704880-c0ba0a4422f046579a53234b08debb63.json) 为 50 步，实际链接并发布到 green，无链接回退。前序构建曾受地牢重生、隐藏通道传送位置、Rootseer 模型接口的并行改动阻塞，未改动这些功能。
- [正式导入票据](../../Saved/BuildEditor/QueueV2/Results/0639342037069922584-eab168c0b1284d6c9d47b4fc98d0ffb2.json) 使用以上 RuntimeBatch。[保存回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/Motion_V5_Phase4_20261230/import.json) 记录七条动画、`SM_BT5_GoldCapsule` 及 `M_BT5_GoldCharge`。D3D12 导入日志（历史） 记录 SM6 着色器编译和保存。未进行交互式渲染、试听、实机或联机验收。本轮按用户要求只在本机隔离。
