# 祭师守卫 · 长戟破风与攻击特效 R2

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

2026-12-29　混搭已接入，正式记录见文末。保留 [R1](priestess-guard-audio-r1-20261229.md) 的待机、警觉、受击、击倒、起身与两种死亡选样。新版共用玩家实装重甲步态原声，重制五招挥动、风切、尾流与六个命中层。玩家原声和技能特效保持不变。未实机试听。本轮按用户要求只在本机隔离。

动作和刃光试听页（历史） · 新旧混搭对比（历史） · 移动重甲（历史） · 推荐五招（历史） · 四组风声（历史） · 四组挥空（历史） · 四组命中（历史） · 双圈旋风（历史）

页面默认定位在 11 秒附近的直刺。A、B、C、D 或 M 键切换音色。单听风声时循环五招。模型为 R9 LOD2 原地骨架，旋风光带按原始条带近似显示，非 UE 实录。保留页面同级的 guard.js、wake.js、PG_*.wav 及原候选目录。

| 版本 | 重心 | 风声独听有效 RMS / dBFS | 6 kHz 以上能量占比 |
|---|---|---:|---:|
| A 近身戟锋 | 收紧风尾，戟杆推送和回抽 | -18.77 | 1.01% |
| B 裂风锐刃 | 明亮横切，加大掠过时的音高变化 | -18.91 | 5.52% |
| C 辉光风环 | 青金刃光与气流共振，保留余风 | -18.77 | 1.66% |
| D 重压破阵 | 冲锋风压、重劈和制动 | -18.88 | 0.27% |

## 时间与选源

- [移动发声](../../Source/FPSGAME/Movement/FPSFootstepAudioComponent.cpp) 对应 [重甲母带](../../SourceAssets/HeavyArmorFoley20261201/Masters/) 和 `/Game/Audio/HeavyArmorFoley20261201`。Walk 和 Run 各四条，按动画落脚轮换，起步、收步、后撤及攻击步点也取自相同声库。试听以固定顺序和原速混入石地靴声，不改玩家音量或随机规则。
- [五招原轨迹](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/Attacks/) 按 60 Hz 从戟尖、刃中、杆尾重建轴向、切向、迎面速度和风压。直刺在第 20 帧到达发力点，横扫在第 28 帧掠过，重劈在第 33 帧下压，冲锋保留接近、突刺、制动和回握。第 34 和 74 帧为旋风正面接触示例。实际接入仍需按服务器伤害结果选择命中分轨。
- [旋风光带](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/FX/Wake.json) 包含 203 条，按 [材质时序](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/FX/Whirlwind.ush) 的 11 层宽度、弧长、出生和衰减加权。第 24 至 31 帧增强，第 94 至 105 帧停止生成，最长约 18 帧余迹。前四招只有空气尾流，未添加新技能。参考无遮挡推进，实际游戏位移可被阻挡。
- 推荐混搭采用 A 直刺、B 横扫、D 重劈与冲刺、C 旋风。每种攻击分别导出主体、仅风与特效、仅破风、仅尾流、仅甲片与步点。主体已经混音，后四项供选样调整，不能与主体重复叠放。每组另有六个独立命中分轨。28 条共用声音位于 A 目录。新旧对照每段约 8.88 秒，先 R1 后 R2，比较条按有效 RMS 匹配。

## 资料与恢复

分轨 WAV（历史） · [来源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Attack_R2_20261229/provenance.json) · [客观指标](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Attack_R2_20261229/manifest.json) · [时点和混搭](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Attack_R2_20261229/timeline.json) · [运动曲线与刃光强度](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Attack_R2_20261229/motion.json)。仅内部选样，录音库按原许可保留，包含 artisticdude 的 CC0 Battle Sound Effects 切片。本次未调用远端生成模型。

保留 R1 候选、原选样表、R1 试听目录、模型数据、项目原音及 [制作脚本](../../Tools/PriestessGuardSet/AudioR2/)。从工程根在空输出批次运行 `python -B Tools/PriestessGuardSet/AudioR2/compose_attacks.py --data-root F:/FPSGAMEData`。

## 已选混搭与正式包 AudioR2_20261229

用户选定 A 直刺、B 横扫、D 重劈与冲刺突刺、C 双圈旋风斩。动作与命中分别选同组。其余沿用 R2 共用部分，走跑步含现有玩家重甲摩擦，未改玩家原声。站立与倒地死亡沿用 D 躯体和 A 落戟。共 39 条，Idle 与 Stun 两条循环，37 条单次。按选定分轨逐字节复制原始 48 kHz 单声道 24 bit WAV，不对试听条做二次混音。

- [角色预载和动作](../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp) 沿用现有角色包和迷宫预载。独立生成时缺失的声音异步取得，专服不创建声音组件。[声音逻辑](../../Source/FPSGAME/Monsters/PriestessGuardAudio.cpp) 使用上身动作、警觉与轻伤、左脚、右脚四个可复用声源。落戟和实际命中在接触位置发声。
- [本地动作采样](../../Source/FPSGAME/Monsters/PriestessGuardPlayback.cpp) 复用同步的动作序号、起始时间、受击过渡和步态。攻击按采样时间续播，打断停止，旋风光带位置修正不重复发声。走路按 0、36 帧，跑动按 0、18、34、54、69、89 帧，左右脚按当前动作相位触发，后撤用倒放步态。每端以自身骨架动画为准，不逐步发 RPC。实际步态相位可能因网络平滑略有差异。
- [服务器受击结算](../../Source/FPSGAME/Monsters/PriestessGuardImpact.cpp) 将命中声与伤害结果关联，击退免疫和致死仍可触发。每次挥击的多目标共用一次命中声，旋风第 69 帧分圈，两圈独立。命中、警觉、非硬直受击为携带服务器时间的非可靠多播，超过 250 ms 的旧声跳过。丢包时短反馈可能缺失。主机与客户端使用同一播放入口。
- [长戟脱手](../../Source/FPSGAME/Monsters/PriestessGuardDeath.cpp) 沿用死亡姿态和本地地面修正。第 37 或 104 帧起播独立落戟声，随后的撞击在同一条录音内。动作落地分支从当前倒地进度进入。静止尸体不回放。
- [正式音频](../../Content/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Audio/R2/) 位于 `/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Audio/R2/SW_PG_*`，沿用父级烘焙配置。[母带](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/AudioR2_20261229/FinalMasters/) · [逐条映射和散列](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/AudioR2_20261229/provenance.json) · [导入清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/AudioR2_20261229/import_spec.json) · [导入回执](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/AudioR2_20261229/import_receipt.json)。保留 R1 和 R2 制作源，恢复时从工程根运行 [固化选样](../../Tools/PriestessGuardSet/AudioR2/select_guard.py) 并传 `--data-root F:/FPSGAMEData`，从项目 UE Python 队列调用 [新包导入](../../Tools/PriestessGuardSet/AudioR2/import_guard.py)。该脚本只处理本批空目标，拒绝覆盖已有包。
- UE 导入批次 `0639341218875357263-67b54443e2aa43168534d9bb63b11843` 已保存 39 条 SoundWave。[构建回执](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/AudioR2_20261229/build_receipt.json) 记录 V4.0 批次 `0639341220410745610-d220a47efe4c47a985d17b922d311753`，FPSGAMEEditor Win64 Development 27 步，重新链接 UnrealEditor-FPSGAME.dll 并正式发布至 blue。未作实机、主客机或中途加入试听。本轮按用户要求只在本机隔离。
