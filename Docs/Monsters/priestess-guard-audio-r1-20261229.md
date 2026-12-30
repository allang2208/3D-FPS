# 祭师守卫 · 长戟与重铠音效候选 R1

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

2026-12-29　树篱迷宫叶穴幽闭石室 / APriestessGuardLord。仅供内部选样。未改玩家装备、怪物、动画、UE 包或联机事件。未实机试听。本轮按用户要求只在本机隔离。

同步试听页（历史） · 四组快听（历史） · 步态（历史） · 五招（历史） · 两种死亡（历史） · 混搭试听（历史） · [混搭选项](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Audition_R1_20261229/mix.json)

每组 36 条 48 kHz 单声道 PCM24 分轨。快听条每 10.58 秒换一组，按 A、B、C、D 排列。完整条各 34.584 秒，命中为示例，另有去掉命中层的 `PG_*_Air.wav`。页面使用本地 guard.js，由 WebGL 2 显示 R9 LOD2 骨架样本及长戟脱手轨道。按 60 Hz 读取姿态，材质用色块近似，省略世界位移、运行时脚步修正、布料模拟及片段间混合。页面和音频放在同一目录，单独分轨依赖原 F 盘制作路径。

| 试听 | 主体 | 峰值 dBFS | RMS dBFS |
|---|---|---:|---:|
| A 铁甲禁卫（历史） | 厚板、石地、皮带 | -4.64 | -23.26 |
| B 银链寒锋（历史） | 领口锁甲和锋刃 | -4.71 | -23.38 |
| C 幽晶回响（历史） | 面甲气流和青色晶坠 | -4.65 | -22.90 |
| D 破阵重戟（历史） | 沉重落足与发力 | -4.20 | -22.92 |
| 推荐混搭 | A 步态、收甲和落戟，B 直刺横扫旋风，C 待机眩晕，D 重劈冲刺倒地死亡 | -4.20 | -23.25 |

## 制作依据

- [R9 模型和动作](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/) 的长戟长 189 cm，握距 48 cm，重甲包括硬板、金属护颈、皮革和软面。肩臂与髋部的相对转动分别控制金属摩擦强弱。以 [步态时钟](../../Source/FPSGAME/Monsters/PriestessGuardPlayback.cpp) 的上限 1.5625 倍演示步行和追击，走路每圈两步，跑动每圈六步，分别保留四条脚步变化。警觉为可选提示，未新增游戏状态。
- [接触窗口](../../Source/FPSGAME/Monsters/PriestessGuardTracks.inl) 直刺 20–25、横扫 27–31、重劈 32–37、冲刺突刺 38–46、旋风 28–68 与 69–93 帧。试听以 22、29、34、43、34/74 帧代表一次命中。重劈最低刃口仍离平面约 24 cm。冲刺第 24 帧撤手、第 69 帧回握，旋风第 95 帧的制动风声无第三段伤害。实际挂接应分开动作声和服务器命中通知。
- [死亡和长戟](priestess-guard-death-r1-20261227.md) 分开身体与武器。站立第 20 帧松手，第 37、52 帧触地。倒地死亡从第 72 帧起听，第 97 帧松手，第 104、107、111 帧触地。Drop 和 DropDown 零时点是戟首次落地，Death 和 DeathDown 保持原 144 帧长度。正常击倒保留长戟。
- Colab 连接当时不可用。本轮基于本地重铠 CC0 素材与工程现有石地、破风、金属、呼吸和冲击录音，部分 CC0 底材由有损预览转制。保留原素材许可。无新增生成模型、音乐或对白。

## 恢复

候选（历史） · [来源与层级参数](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Audition_R1_20261229/provenance.json) · [指标](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Audition_R1_20261229/manifest.json) · [动作数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Audition_R1_20261229/motion.json) · [时间表](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio/Audition_R1_20261229/timeline.json)。保留 [原始骨架读取](../../Tools/PriestessGuardSet/DeathR1/rig.py)、[落戟轨迹](../../Source/FPSGAME/Monsters/PriestessGuardDrop.inl)、[剪辑函数](../../Tools/Monsters/CandleHusk/compose_candlehusk_r1.py) 与 [本批工具](../../Tools/PriestessGuardSet/AudioR1/)。在空输出目录重建时，从工程根依次运行 `Tools/PriestessGuardSet/AudioR1/compose_guard.py` 与 `Tools/PriestessGuardSet/AudioR1/mix_preview.py`，参数均为 `--data-root F:/FPSGAMEData`。
