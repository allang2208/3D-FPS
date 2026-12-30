# 树篱迷宫六怪音效与钟尾棘蟒动作定稿

恢复批次 `HedgeCombatFinal_20261230`。本页是当前入口。较早的试听、开发和审查记录用于查来源、选择依据和当时的判定，旧版导出路径不再是发布入口。

## 取用资产

[清单](assets.json)列出本轮 159 个独立声音包及母带、19 个动作包及 FBX、11 个特效包，另列 1 个制作供体。校验值为实盘文件 SHA-256。清单以 `FPSGAME_DATA` 为根，本站为 `F:/FPSGAMEData`。正式包沿用 `Content` 到 `/Game` 的映射。共享本体、骨架、巨钟、圆环、软体、材质和贴图沿用[工程内容库](../../AssetSetup.md)。Git 仅含本次源码、制作配方、说明和内容索引。磁盘清理清单不能用于恢复已被手动清空的文件。

| 角色 | 运行引用 | 正式声音源与信息 |
|---|---:|---|
| 持烛魔偶 | 22 | [CandleHusk](../../../SourceAssets/CandleHusk/README.md) · R1 |
| 提灯畸偶 | 22 | [LanternHusk](../../../SourceAssets/LanternHusk/README.md) · R1 独有 10 条，另复用持烛 12 条 |
| 赤角飞蛾 | 20 | [CrimsonAntlerMoth](../../Monsters/crimson-antler-moth-audio-r1-20261229.md) · R1，死亡无独立脓池 |
| 千唇聆渊者 | 31 | [SteleCantor](../../Monsters/stele-cantor-audio-r1-20261229.md) · R1 |
| 钟尾棘蟒 | 37 | [BelltailSerpent](../../Monsters/belltail-armor-audio-r2-20261229.md) · R2 甲片 36 条及共鸣咆哮 1 条 |
| 祭师守卫 | 39 | [PriestessGuardSet20261222](../../Monsters/priestess-guard-audio-r2-20261229.md) · R2 |

制作源在 `ArtProduction/SourceAssets/Monsters/<角色>/Audio/AudioR1_20261229`，蛇与守卫为 `AudioR2_20261229`，守卫上级分类为 `Characters`。现役直接使用 `FinalMasters` 与对应 `import_spec.json`。咆哮单列在蛇源目录 `ResonantRoarR1_20261229/Audio`。旧 `SW_BT_Shriek.wav` 只供重制咆哮。原始导入回执和来源许可保留，恢复定稿无需试听文件。如需重新设计，先用对应 compose 脚本和已授权原声重新制作候选，再做选配。

## 钟尾棘蟒

[制作工具](../../../Tools/Monsters/BelltailSerpent/README.md) · [攻击与状态](../../Monsters/belltail-combat-alignment-20261230.md) · [砸地与反制](../../Monsters/belltail-drum-stun-20261230.md) · [收尾记录](../../Monsters/hedge-combat-closeout-20261230.md)。

- V5 一期保留 5 个移动与待机片段。二、三期的采样及一期旧咬击采样仍供 V5.1 使用。三期保留波峰与喉部表面，四期保留 7 个反应、受控及死亡片段和金色胶囊。苏醒取 `CombatAlignment_20261230`，六个攻击片段取 `Motion_V51_Impact_20261230`。
- 在缺包的独立制作目标中按需用 V5 的 `import_phase1.py`、`import_phase3.py`（仅表面）、`import_phase4.py`、`import_impact.py` 和 `import_awaken.py`。保留 `V4/install_roar.py` 的命中后处理与声音，以及 `V4/install_drum_r3.py` 的四种材质。UE 操作遵循[队列入口](../../../Tools/Build/README.md)，先确认对应目标包为空，禁止覆盖已有结果。
- 玩家仍能敲钟反制，蛇没有主动撞钟攻击。四波咆哮附加 8 秒致残。连续十拍逐拍结算，装备随机抵抗保留。六个角色目前保持各自的模型细节、LOD 和 Nanite 方案。

## 发布与本地恢复

共享源码以发布时的远端主线为基准，只合入本轮功能。本地飞蛾 R8 使用可变动作速率和对应翼频，较早的主线使用原片时钟和原飞行混合。两边均由动画和音频共用翼频函数。合并 R8 时保留其 `ActionRateForState` 与 `WingCyclesPerSecond`，本轮不另发体型、全局预载注册表或跨怪物数值调整。历史构建记录适用于当时的本机工程。本次 Git 整理没有在独立发布树启动 UE、编译或联机测试。

本地回执位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/HedgeCombatFinal_20261230`。`moved.jsonl` 只列已移动项，各项的 `unit-编号.json` 保存来源、目标和文件散列。需要取回时按编号确认目标与散列，在原路径为空时逐项恢复。旧导入清单须另存比对，不能覆盖现役清单。本轮按要求仅做同盘隔离，未写入 NAS。

本轮隔离的 39 个旧包包括 21 个早期动作、6 个被 V5.1 替换的攻击、5 个旧音效及 7 个旧特效包。原 A_Belltail_Idle 供命令行历史姿态工具使用，A_Belltail_Awaken 供新旧苏醒对照使用。两者不参与现役角色播放。旧版 V3、V4 复盘按原批次采样和回执追溯，不能用历史整套导入覆盖现役包。
