# G18 · X13 Auto 动作与射击音频

1. 通过[制作目录与功能索引](../../Docs/Production/README.md)的 G18 条目进入，遵循[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)。UE 正式目录为 `/Game/Weapons/G18/X13Actions_20261218`。[本批制作源和恢复版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18X13_ActionAudio_20261218/)包括音频、回执、制作配方、正式增量包和修改前后的源码。工作目录为 `Work/G18X13_ActionAudio_20261218`。
2. 使用用户提供的 Workshop 3529260905 手枪 GMA，X13 Auto 类为 `mg_iw9_golf18`。读取 `vm_iw9_golf18.mdl` 的 5004 事件、武器 shared.lua 与 customization.lua 引用，以及 `weapon_iw9_pi_golf_plr.all.lua` 的音频注册。X13 的别名本身使用 golf17，扳机层使用 golf21。原始 OGG、48 kHz 24-bit PCM 母带、文件哈希、前导时间与触点收录于恢复版的 Original、Masters 和 source.json。素材权属沿用来源。
3. 原 G18 换弹与检视曾使用 M4/HK416 弹匣、M16 拉动、M4 复位，普通枪声由[旧 G18 录音配方](../../SourceAssets/G18FireAudio20261003/README.md)的 Walther PPQ 近场音源制作，消音走项目手枪公共声库。旧资产保留。只改 G18，不改其他枪械、数值、玩法判定、动作内容和上批[装备音效](../G18X13_EquipAudio_20261218/README.md)。

## 动作与声部

- 新建 79 个 SoundWave。43 条换弹和检视机械声，普通、消音腰射各 8 条，普通和消音 ADS 各 1 条，扳机按下、松开和末发机械层各 6 条。Lua 注册的腰射首样为 01，另外 7 条为同一包中的同组录音。沿用项目连续射击避免相邻重复的选择方式。普通和消音分支均只有一条主枪声，末发机械层保留源第 1 帧偏移，独立设置扳机起落音量。腰射裁掉起音前约 18 ms 空白，保留尾音并限制重叠声部。消音与 ADS 保留独立音色，未照搬 Lua 的 10 倍增益。
- 共用 5 个同源 SoundWave。检视套筒拉动、复进与上批装备包相同。Viewmodel.Small / Medium / Large 沿用已入库的基础包装备轻响。空仓换弹的 `MW_MagazineDrop.SMG.Metal` 指向独立基础包 2459720887，手枪包没有该落地声，未在动作上追加落地录音。X13 没有独立空击录音，保留原项目的空击声。
- 标准、扩容与 50 发弹鼓分别处理普通和空仓换弹、检视，共 12 条时间表。按 R2 的骨骼触点和 WAV 峰值对齐出匣、落座和复进。扩容空仓的出匣从第 19 帧改以第 9 帧为触点，普通弹鼓检视的套筒段后移 6 帧。单持和镜像双臂沿用完整检视，单臂检视过滤固定弹匣的拔插与移动。单持按实际片段和速度取时间，双持分手换算非线性起手、倍率与当前弹匣。中断与续接沿用原有动作索引。声音不改变弹药提交时刻。
- 左右手轮换、枪口改装、同型号和混搭的声音各自绑定。复用拥有物品预载与角色机械音和射击事件，按枪型和手别登记联机允许的声音。新增包位于现有 G18 打包范围。

## 恢复

Python 3.11 运行 prepare.py。将生成的 G18X13Bank.inl 从工作目录纳入 Source/FPSGAME/Weapons，按 runtime_files.txt 合并源码。stage.ps1 通过隔离 UE 5.8 命令行宿主导入新版本，publish.ps1 仅增量发布，when_free.ps1 构建 FPSGAMEEditor，archive.py 保存配方和回执。已有正式包按归档恢复，不覆盖其他批次的文件。没有实机试听或联机运行验收。
