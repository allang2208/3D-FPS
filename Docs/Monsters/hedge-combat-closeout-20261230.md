# 树篱迷宫六只怪物 · 音效与钟尾棘蟒收尾

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

批次 `HedgeCombatCloseout_20261230`。范围是持烛魔偶、提灯畸偶、赤角飞蛾、千唇聆渊者、钟尾棘蟒、祭师守卫的声音及直接调用链，以及钟尾棘蟒的动作、伤害、控制、巨钟反制、特效和尸体交接。覆盖六只怪物现用本体和相关武器、特效、尸体、场景巨钟，不把玩家可穿戴组合或其他迷宫怪物纳入本次统计。

## 完成度和例外

| 角色 | 当前引用声部 | 依据与结论 |
|---|---:|---|
| 持烛魔偶 | 22 | [共同播放逻辑](../../Source/FPSGAME/Monsters/CandleHuskAudio.cpp) 读攻击起时、序号和步点，命中声由服务器触发，烛台落地随本地碰撞 |
| 提灯畸偶 | 22 | 10 条独有，脚步、接触与法球共用持烛的 12 条。[攻击状态](../../Source/FPSGAME/Monsters/LanternHuskMonster.cpp) 与 [法球](../../Source/FPSGAME/Monsters/LanternHuskArcaneOrb.cpp) 分别持有起始时刻；爆裂优先由施法者转发，失去施法者时由法球补发 |
| 赤角飞蛾 | 20 | [动作与场](../../Source/FPSGAME/Monsters/CrimsonAntlerMothAudio.cpp) 分开推进，翼风、眠雾、琥珀波、受控、倒地和死亡有对应声音 |
| 千唇聆渊者 | 31 | [动作和环境声](../../Source/FPSGAME/Monsters/SteleCantorAudio.cpp) 与动作时钟、喷流、扑压和摆环交接，受击与接触以服务端结算为准 |
| 钟尾棘蟒 | 37 | [当前声音表](../../Source/FPSGAME/Monsters/BelltailAudio.cpp) 采用 R2 甲片和 R1 共鸣咆哮。原主动敲钟四声及旧 Shriek 的 UE 包已隔离，旧 Shriek 母带是制作供体 |
| 祭师守卫 | 39 | [R2](../../Source/FPSGAME/Monsters/PriestessGuardAudio.cpp) 使用动作采样时间和移动步点，旋风两圈分别结算命中，死亡有两套落戟时点 |

以上共 171 个引用，去重后 159 个 SoundWave，其中 16 个循环。六组制作记录共 164 个声音包，另有 1 个场景钟声。逐个核对包路径、母带 SHA-256、时长、声道和循环配置。未发现缺包或配置差异。当前去重后时长约 217.3 秒，磁盘 .uasset 共 13,305,499 字节，不能据此推算同时驻留内存。音频入口见 [音效 CSV](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/audio.csv) 和 [交叉核对](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/bank_report.json)。本机预载注册 及 [Cook 目录](../../Config/DefaultGame.ini) 覆盖上述入口。未打包验证。

**早期死亡脓池需求仍有归属差异。** [赤角飞蛾](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) 的 Pollen 是翼风产生的眠雾，死亡清场，没有生成腐蚀脓池。找到的 [腐蚀脓池](../../Source/FPSGAME/Monsters/FatZombiePusPool.cpp) 来自[感染者](../../Source/FPSGAME/Monsters/FatZombie.cpp)。飞蛾的 20 条定稿音效不含独立的死亡脓池声。本次没有给飞蛾新增伤害机制，也没有把飞蛾的眠雾声挪给感染者。

## 联机与性能修复

- 持烛与提灯的攻击提示此前只按 8 位序号去重。离开相关范围后序号可能回绕。现在动作与音频都使用序号及服务器起时识别事件，时间 0 也可进入。提灯斧击被弹反后，旧攻击帧不能再覆盖新的硬直姿态。
- [千唇聆渊者攻击](../../Source/FPSGAME/Monsters/SteleCantorAttacks.cpp) 在多人横扫、二段跟步、喷流及扑压伤害的同步回调后复核动作序号与生存状态。首击被打断立即停止本轮处理，避免继续命中第二位玩家或强行回到待机。单帧跨过两段时先结算首击，再计算第二段跟步。
- 持烛、提灯、飞蛾及千唇的短音多播同时使用服务器时间偏移和过期丢弃。沿用各角色 0.30 或 0.32 秒上限，不重复发包，不改声音母带。祭师和钟尾原有时间定位保留。非可靠短音仍可能因丢包缺失，布娃娃、灯笼和烛台的局部落地声会受各端物理时刻影响。
- [钟尾棘蟒](../../Source/FPSGAME/Monsters/BelltailDrum.cpp) 仅在震波实际需要做掩体查询时收集附属装备忽略列表，一帧多个目标复用。眩晕仍由服务器抽一次装备抵抗。沿用 [移动交点与状态同步](belltail-drum-stun-20261230.md)、[六招判定及过渡](belltail-combat-alignment-20261230.md)。专服保留实战骨骼判定，跳过声音和纯视觉组件。死亡交接后单独创建的软体网格沿用活体的光追及距离场排除。两次落地声音均已处理时，不再为软体求解器设置额外撞击回调。
- 原 [HeadCamShield 崩溃修复](../../Source/FPSGAME/Movement/EntityBodyContact.cpp) 仍在。同名对象已存在时使用新名字，护盾只响应镜头。玩家敲钟反制沿用 [青铜部件判定](../../Source/FPSGAME/Dungeons/HedgeThornBell.cpp) 与服务端放波标记。没有恢复蛇主动撞钟。
- 专服、监听主机、远端、晚加入和打断按代码路径排查。没有运行新的 PIE、客户端对战、丢包模拟、GPU 采样或帧率测试。以下资产数据为正式包回读结果，不能替代这些实测。

## 模型和 LOD

普通角色整身 LOD0 的 [3–10 万三角面](../../skills/_shared/asset-model-workflow/references/geometry-budgets-by-use.md) 是选型起点。按[分件重拓扑原则](../../skills/asset-model-workflow/references/retopology-and-lod.md)，还要看实际数量、近景轮廓、活动关节、布料和材质分区。下表是当前正式 UE 包各档渲染数据，六个本体均为骨骼网格，全部关闭 Nanite。

| 本体 | LOD0 | LOD1 | LOD2 | LOD0 分段 | 建议 |
|---|---:|---:|---:|---:|---|
| 持烛魔偶 | 185,841 | 92,919 | 37,167 | 14 | 普通怪，优先审烛台和共用皮肤、长袍，注意尸体交接 |
| 提灯畸偶 | 155,691 | 77,845 | 31,137 | 12 | 普通怪，与持烛共用高成本部件，优先联动 |
| 千唇聆渊者 | 243,461 | 128,999 | 64,499 | 1 | 本组最高，先考虑中远档及非活动表面，保护口、爪及环体轮廓 |
| 赤角飞蛾 | 185,956 | 46,486 | 23,243 | 1 | 现有中远档下降明显，保护翼膜、触须、赤角 |
| 钟尾棘蟒 | 183,527 | 82,584 | 33,031 | 1 | 保留活动颈节、甲片、双牙、锤刺及尸体绑定，按实测定位局部成本 |
| 祭师守卫 | 143,219 | 85,756 | 48,755 | 15 | 342 骨。分区与蒙皮压力值得排查，保护铠甲关节、布料与戟尖时序 |

持烛与提灯两者 LOD0 的共用身体皮肤各为 63,724 面，裙摆、上袍和皮革合计各 42,172 面。持烛的烛台相关四个分区合计 49,494 面。掉落烛台为 49,494 / 24,747 / 10,889 面，配合去烛台的尸体使用，不叠加到活体。两种魔偶首档切换屏幕尺寸均为 0.09，多只同屏时需要重点关注。祭师角色的 15 个渲染分段中，铁、铜、皮革、甲片和戟合计 112,029 面。分段不等同于最终 draw call 数。

### 分件重拓扑优先级

1. **持烛与提灯一起处理**。两者绑定姿态下，各有 22,320 个小于 1 mm² 的三角面落在共用皮肤材质区，20,002 个集中于躯干两侧、手部附近的高度带，另 2,318 个贴近脚端。持烛整身小面占 13.4%，提灯占 19.3%。提灯战斧 18,484 面中有 7,245 个小面。先检查握持、指节及绷带等局部轮廓和遮挡，再减少内部与过密的平缓区域。烛台的铁件、缠柄和蜡体也值得分件处理。武器切换到尸体时要同步处理独立道具。
2. **千唇聆渊者与祭师守卫分别处理**。千唇绝对面数最高，单材质、单分段，存在 50 个零面积面及 142 个同位置非退化重合面。后者与对应面绕序相反，可能承担薄片双面表现，不能直接删除。先处理退化点和中远档。祭师有 4,703 个长宽比大于 30 的三角面，集中在金属与布料分区，另有两个同向重合候选。优先检查轮廓、权重、缝边和隐藏面，远档仍有 15 个分段。
3. **钟尾棘蟒、赤角飞蛾保留现状**。分别只有 131 和 240 个小面，未发现成片同位置重复面。飞蛾有 1 个零面积面可留给下一次源模型修订。蛇的软体尸体引用已确认指向 SoftCorpseG，实际为 183,527 / 78,732 / 29,547 面，单级旧尸体不参与该绑定。角色近景面数较高，但现有数据不足以支持整身减面。

统计用 Geometry Script 提取 LOD0 渲染缓冲，按厘米计算，1 mm² 即 0.01 cm²。长宽比取最长边相对该边高。面积阈值与长宽比只用于筛查，不作为项目强制删面线。按顶点坐标一致查重，不跨接缝焊接。位置推断不能替代动作下的手指变形与遮挡观察。这次没有重拓扑、重绑或改角色贴图。详见[分区统计](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/density.csv)和[重合与退化数据](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/density.json)。

### Nanite 与运行成本

- [UE 网格明细](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/meshes.csv) 涵盖 23 个网格包，含历史包、尸体、独立道具和场景钟件。不是同屏清单。唯一启用 Nanite 的是 `SM_TB_Frame`，原生接口返回 **128,951** 个 Nanite 三角面，传统回退也是 128,951 面。显式切线及回退开启，回退比例 100%，不透明父材质支持 Nanite，使用复杂碰撞。随摆动的钟体与钟舌分别为 31,311 / 16,907 / 7,201 和 796 / 462 / 214 面，均采用普通 LOD。
- **本次对话新增的特效网格不适合 Nanite**。声浪波峰 9,384 / 3,720 / 1,364 面，近口气流 9,744 / 3,744 / 1,352 面，金色胶囊 320 / 192 / 96 面。均为半透明材质，三级 LOD，无简单或凸包碰撞，运行组件禁碰撞、投影、光追及距离场影响。金光材质已设实例用途。四个预建波峰在当前时序中最多两个重叠，含近口网格时理论近景最高 28,512 面。48 枚胶囊若全部采用 LOD0 则最多 15,360 面。二者属于不同招式。旧版近口网格和 R1 波峰留作恢复。原震地环 2,880 / 1,440 / 400 面，仍使用 R3 材质。
- 祭师旋风尾迹是 7,816 面的单档加法材质，时间和分层依赖原始 UV，运行时 50 米剔除。保留原几何。普通独立长戟使用三级 LOD。镜头近距离的半透明覆盖率、动态灯与多实体骨骼代价仍需 GPU 数据判断。
- 读取了上述目录下的 59 张二维贴图，其中 12 张 4K。没有发现 NeverStream 开启或禁用 mip 的项。材质槽、碰撞和纹理数据见[初次回读](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/assets.json)及[补充记录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/render_ready.json)。各目录之外的共享材质纹理、项目全局流送压力不在统计内。未据磁盘体积推断显存、CPU/GPU 毫秒或帧率。

## 证据与恢复

- 工程入口 [D 盘正式工程](../../FPSGAME.uproject)，[逻辑 Content](../../Content/) 映射 [F 盘正式库](F:/FPSGAMEData/Content/)。本批仅调整本次相关源码，不改资产包。角色源与导入回执沿用每个角色的原批次。音频混搭和动作恢复可查[持烛](../../SourceAssets/CandleHusk/README.md)、[提灯](../../SourceAssets/LanternHusk/README.md)、[飞蛾](crimson-antler-moth-audio-r1-20261229.md)、[千唇](stele-cantor-audio-r1-20261229.md)、[棘蟒](belltail-armor-audio-r2-20261229.md)与[祭师](priestess-guard-audio-r2-20261229.md)。
- [工具](../../Tools/Monsters/BelltailSerpent/Closeout20261230/) 的 read_assets.py、read_topology.py 通过 V4.2 队列和 NullRHI 只读提取，summarize.py 对照运行代码、实际包、母带和导入回执，density.py 汇总几何。本批 F 盘[收尾目录](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/) 保留结果和有效回执，清理时已隔离原始几何转储与临时日志。
- 第一次补充几何提取在 UE 后台 CopyMeshFromSkeletalMesh 遇到空数组断言。已改用无图形界面路径，先获取 LOD 和分段数据再提取，最终六个本体和烛台完成，补充回读错误表为空。该故障发生在只读命令行进程，未修改模型。按本地回执追溯两次提取日志。
- 构建初次遇到并行武器工具的 SetupPulseWire 声明不一致，未修改该模块。[正式共享构建](../../Saved/BuildEditor/QueueV2/Results/0639342304333141132-0447d48ab02446fb81437c7121b2f479.json) 完成 790 步，实际链接并发布至 green。[本批回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/HedgeCombatCloseout_20261230/build_publish.json) 复用该成功批次，没有第二次链接。本轮按用户要求只在本机隔离。
