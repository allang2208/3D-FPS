# 夜鹰 N9 Game R1 与沙漠之鹰检视 Game R13

2026-12-17 · [制作目录](../../Docs/Production/README.md) · [工程存储](../../WORKFLOW.md#41-存储分配与文件操作边界) · [武器工作流](../../skills/ue5-weapon-workflow/SKILL.md) · [GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [两套食指定稿](../IndexFit_20261217/README.md)

## 正式入口

- [夜鹰单持和双持路径](../../Source/FPSGAME/Weapons/NightjarAssets.h) · [镜头曲线](../../Source/FPSGAME/Weapons/NightjarCamera.inl) · [游戏资产](../../Content/Weapons/NightjarN9/R5/) · [Game R1 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/Game_R1/)。
- [沙鹰路径](../../Source/FPSGAME/Weapons/DesertEagleAssets.h) · [R13 单持网格和检视](../../Content/Weapons/DesertEagle/R13/Single/) · [Game R13 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Game_R13/) · [原有 R12 与 Game R1](../DesertEagle_Game_20261217/README.md)。
- 正式资产逻辑入口为 D:/FPS3D/FPSGAME/Content，物理目标为 F:/FPSGAMEData/Content。批次宿主 [NightjarStudio](F:/FPSGAMEData/ArtProduction/Nightjar_Game_20261217/Stage/) 单独制作。输出包括夜鹰 148 包、图标 1 包和沙鹰 4 包，按 [发布清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/Game_R1/published.json) 发布，未覆盖旧版本。工作目录为 Work/Nightjar_Game_20261217。
- 物品 `ue_nightjar_n9`，半自动，沿用 `ammo_9`。15 发、每分钟 462 发取自本地 SWEP，游戏伤害初值 24，商店标价 2550，其余按同级 9 毫米手枪调整。提供原厂与竞赛扳机，沿用本枪原组件。配方 `assemble_nightjar_n9`，另登记初始军械库。未改已有存档。表格见 [ColdSteelData](../../Content/ColdSteelData/) 的 items、gunsmith、combat-weapon-formulas、modular_outfits、gun-assembly。
- 用户提供的 Workshop 3529260905 手枪包，`mg_iw9_mike2011`，模型 `vm_iw9_mike2011.mdl` 的 SHA-256 为 `b96e3195d9714dffc3c42f7709c137aa7ef3764397646341cddc403f19b4701d`。沿用原包素材与声音的项目内部用途。本轮没有核实额外发行授权。

## 单持动作与衔接

使用 R5 中的 18 条运行状态，保留其他变体作为制作源。常规拔枪使用 draw，空仓拔枪使用 draw_empty，避免每次换枪重复首次花式拔枪。第一人称双手握持使用项目标准骨架和 V9 裸手、衣袖系统。V9 预览形变转换为 23 个共用补偿通道和 1 个单独的右食指通道。夜鹰枪体使用 4 套 4K BaseColor、NormalDX、ORM。运行时裸手沿用工程 V9 材质，未替换全局皮肤或服饰。表面形变有压缩，离线图不等同于实机表现。

| 动作 | 源时长 | 交接 |
|---|---:|---|
| 常规 / 空仓拔枪 | 0.933 / 0.467 秒 | 开火或瞄准可打断，清理上一动作的机械声 |
| 普通 / 空仓检视 | 9.233 / 11.333 秒 | 各自手势、镜头和声音表。中断按上帧残余权重过渡 |
| 普通射击 / 末发 | 0.450 / 0.183 秒 | 腰射和瞄准各自取样。末发接空仓时保留后锁，避免回落至闭膛 |
| 普通换弹 | 2.367 秒 | 源帧 94 入位，末段手臂回握 |
| 空仓换弹 | 2.967 秒 | 源帧 88 入位，118 可续接，130 复进。中断保留待复进状态 |
| 待机 / 瞄准 / 冲刺 / 近战 | 25.667 / 1.500 / 2.133 / 1.300 秒 | 每项均有空仓姿态。瞄准采用原生保持姿态和项目入瞄、出瞄混合 |

镜头和接触时刻按源秒驱动，实际速度由现有装备和动作倍率调整。单持动作中断使用 FPSGunplayAnimInstance 的上一帧姿态保持与回落。后坐仍由角色与武器系统控制。双持不播放单持相机曲线。沙鹰保留 R12 全部非检视序列和原有音轨。R13 新骨架兼容 R12 单持骨架，以 R12 的 64 个通道为底，增补 10 个检视局部差量。普通和空仓均使用同一套 5.100 秒检视，空仓保持后锁。

## 主副手与本地包

- 双持、仅副手持枪、主手法杖或单手刀配副手枪沿用 PistolDualEquipment、PistolDualWieldComponent 与 PistolDualWieldCombat。同枪两件分别按实例持有弹量、扳机、换弹进度和反馈。夜鹰左右手各 14 个独立动作，取自工程的单臂手枪动作并适配本枪，未把单持双手动画镜像叠加。主手空置时夜鹰走左臂单持，保留单枪瞄准。双持沿用双枪准星、每手后坐和换弹时长倍率。
- 左右独立的换弹片段为 1.75 / 2.25 秒，0.3167 秒出匣、1.05 秒入位、1.6 秒空仓复进。客户端和服务端均按单臂动画的源时钟推进接触和弹药事务，装备属性决定实际时长。第三人称使用现有手枪全身动作和独立弹匣道具。主手夜鹰配盾沿用架枪系统，增加本枪护圈、枪口和照门位置。法术书和施法等沿用已有副手占用规则。
- [dual.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/NightjarN9_20261217/Game_R1/dual.json) 来自 inventory_dual.py 直接读取的本地 GMA。3,083 个条目中有 158 个 MDL。12 个主要动作模型含 797 个序列条目和 1,579 个动画描述，含配件变体和重复。没有发现可直接重定向的完整双持套装。沙鹰的 One-Handed 只选用 grip_cowboy_offset 并调整持枪偏移。P220 相关 Lua 注册 24 个含 akimbo 的声效名，未发现相应双持序列。inspect_dak 来自击锤附件。
- 后续建议先做夜鹰双枪与夜鹰配盾两组。双枪共用躯干与镜头，单臂独立抬枪、复进和回握，双手同时换弹时把非优先手的取匣区间错开。手枪配盾、法术书或照明物时定义让位、暂收、恢复三个接触点，给每种物品独立的手腕姿势。先沿用现有弹药、计时与联机规则。

## 重建和回退

- 从 FPSGAME/Tools/Nightjar_Game_20261217 运行。依赖正式 R5 和 R13 源、原手枪包、夜鹰 R2 模型与网格缓存、沙鹰 Game R1 的项目骨架和单臂动画缓存。Python 3.11 运行 inventory_dual.py、reduce.py、poses.py、meshdata.py、camera.py、sounds.py。Blender 5.1 后台运行 fbx.py、fbx.py -- --de、assembly.py、icon.py。图标是物品生产资产。
- 使用 stage.ps1 后台制作。只读引用旧版沙鹰和共用依赖。发布时用 publish.py --publish 按保存回执写入新包并运行 catalog.py，使用 when_free.ps1 在工程可用时编译 FPSGAMEEditor。compile_units.py、link_stage.py 只构建隔离工作产物，不用于覆盖主工程。publish.py --archive 保存制作记录和两套导出。正式导出按版本分别在 NightjarN9_20261217/Game_R1/Export 和 DesertEagleArt20261216/Game_R13/Export/DE13。
- 旧表副本在 Game_R1/BeforeCatalog/20261217_222858。按 catalog.json 的记录键恢复，不覆盖并行修改。回退沙鹰时将单持网格与两条检视路径同时指回 R12，恢复旧单持手模映射。已有 R12 包与旧母版均保留。未运行 PIE、游戏或多人测试。
