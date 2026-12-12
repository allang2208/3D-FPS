# 魔晶方尖碑 · 固定首领

[2026-12-13 收尾记录](../Production/MineCloseout_20261212.md) · 当前底座和主体已启用 Nanite，光墙补为 3 级 LOD。下文 V4 和 V5 网格参数为原始制作记录。

历史截图、废案与整模导出已[分类归档](../Publication/MineKeepsakesObelisk20261213/README.md)。当前恢复使用 V3 纹理与母版、V4 眼窝和分件 FBX、V5 至 V10 的实际依赖。

## 当前旋转门与激光音效 · GateAudioV10_20261212

- 旋转门沿用震爆环的 `SlamCharge` 蓝晶材质参数。施法开始先点亮晶体，0.40 秒后三道棱面和碎晶一起从地下升起，1.50 秒时达到完整高度并开始伤害判定。伤害阶段持续 32 秒，匀速每秒 22.5°，共旋转两圈。此前的遮挡规则、三面间距、随机转向和每名玩家 0.5 秒受伤间隔保持不变。结束后用恢复期中的 0.42 秒沉回地下，该阶段不造成伤害。
- [音频逻辑](../../Source/FPSGAME/Monsters/MagicCrystalObeliskAudio.cpp) 以原有服务器施法时间和施法编号为准。激光发射、光墙破土时分别起播。三面光墙共用一个空间循环，光墙音高倍率 0.91、音量倍率 0.55，激光音高倍率 1.00、音量倍率 0.82。进入表现范围较晚时，从循环中的对应位置播放。技能结束或打断时淡出并带尾音，死亡、移除时清理。专用服务器不分配音频组件。
- 用户提供 [激光.mp3](D:/FPS3D/资产/音效/怪物音效/方尖碑/激光.mp3)。[本地制作脚本](../../Tools/Monsters/MagicCrystalObelisk/master_gate_audio_v10.py) 使用这份录音制作 48 kHz、24 位单声道 PCM，分为 0.458 秒起音、4 秒循环和 0.847 秒尾音。将五段持续声按相关性选取接缝，恒功率交叉淡化 0.54 秒，末段折回第一段。仅中段设置循环。
- [源录音副本、母带及溯源](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GateAudioV10_20261212/) · [导入配置](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/GateAudioV10_20261212/import_spec.json) · [导入回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/GateAudioV10_20261212/import_receipt.json)。恢复时运行本地制作脚本，将上述配置及回执路径分别传给 `FPSGAME_AUDIO_IMPORT_SPEC` 和 `FPSGAME_AUDIO_IMPORT_RECEIPT`，通过 UE 无界面命令运行[工程音频导入脚本](../../Tools/AudioPipeline/import_audio_ue.py)。[正式音效](F:/FPSGAMEData/Content/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/) 的逻辑根为 `/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10`，保留原有 V5 至 V9 资产。NAS 待备份，未做 V10 游戏测试或试听。

## 光墙材质和遮挡 · GateVeilV9_20261212

V9 制作时沿用 V8 的方向、转速、持续时间和单人伤害间隔。当前时序见 V10。V9 更新光墙截断方式和材质，其他技能保留原有魔法遮挡处理。

- [光墙逻辑](../../Source/FPSGAME/Monsters/MagicCrystalObeliskGate.cpp) 沿每一道光墙的径向扫过整个有效截面。查询横向覆盖 10 厘米厚度并留出少量边缘余量，垂直范围从底座地面以上 24 厘米到 3.6 米。下沿留空避免贴地裙边被地面本身挡住。取复杂可见碰撞和阻挡角色的简单碰撞中最近的实物，光幕与碎晶到此停止。角色与随身物件不会替别人挡住整面墙。没有查询碰撞的纯装饰物不提供掩护。
- 服务器按接触时刻重建墙面方向与跨度，再从塔心检查玩家身体中心所在方向及躯干遮挡。相邻帧扫过的接触还会考虑玩家当前位置，防止已经进入掩体的玩家被追补伤害。遮挡成功不扣血，也不占用每人 0.5 秒的计时。
- 折面薄膜上下各有一条立体棱线。晶格、蓝晶裂纹、能量流与贴地微光按实际距离采样，墙变短时纹理密度不变。撞墙时根据接触位置点亮局部，碎晶沿塔心方向回弹。三面共用一个最多 150 枚碎晶的实例组件。专用服务器只做接触判定。
- [Blender 脚本](../../Tools/Monsters/MagicCrystalObelisk/build_gate_veil_v9.py) 生成 [母版、FBX 与流场数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GateVeilV9_20261212/)。[UE 导入脚本](../../Tools/Monsters/MagicCrystalObelisk/import_gate_veil_v9.py) 复用原碑体的 T_MCO_Sapphire_BC，保存两组网格、两份材质与一张流场贴图。工程路径 `/Game/Monsters/MineZombies/MagicCrystalObelisk/GateVeilV9` 对应 [F 盘正式资产](F:/FPSGAMEData/Content/Monsters/MineZombies/MagicCrystalObelisk/GateVeilV9/)。[制作回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/GateVeilV9_20261212/assets.json)。恢复时保留 V5 至 V7 的现有资源，重建 V9 后编译 FPSGAMEEditor。NAS 待备份。未做 V9 渲染或实机测试。

## 第四种攻击 · 分割旋转门 · RotatingGateV8_20261212

当前 F6 轮换依次为旋涡激光、召唤研究员、震爆环、分割旋转门，再回到激光。召唤条件未满足时仍按原规则跳过召唤。方尖碑保持原地，已开始的旋转独立于初始目标，主动施法可被破韧打断。

- 主机在每次起手时随机选择顺时针或逆时针，三道蓝光墙间隔 120°，目标起初位于其中一个扇区的中央。预警 1.5 秒内由静止逐渐加速，不造成伤害。随后按每秒 18° 旋转 8 秒，结束后间隔 1.8 秒。
- 光墙从底座中心伸向三个方向，最长采用现有攻击范围（默认 30 米）。每面厚 10 厘米，顶部距底座地面 3.6 米，下缘延伸到地面下 90 厘米以适应缓坡。V8 旧版使用离地 135 厘米的射线，V9 已改为截面扫掠，其他角色不会改变长度。墙面可以穿过，不封路或改变寻路。
- 仅主机对存活玩家结算。首次接触即时造成 24 点基础魔法伤害，持续接触每 0.5 秒再次判定。每名玩家独立计时，三面共用同一冷却。按相邻帧的角色胶囊位置和旋转角度扫过的区域判断接触，避免高速穿墙漏伤。易伤沿用通用魔法伤害结算，光墙本身不加层。
- [攻击实现](../../Source/FPSGAME/Monsters/MagicCrystalObeliskGate.cpp) · [施法状态与参数](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.h) · [轮换入口](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp) · [已退役 V8 制作源](D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Tools/Monsters/MagicCrystalObelisk/author_rotating_gate_v8.py)。旧版 UE 使用 `/Engine/BasicShapes/Cube` 和 `/Game/Monsters/MineZombies/MagicCrystalObelisk/RotatingGateV8/Materials/M_MCO_RotatingGate`。工程 Content 联接至 [F 盘正式资产](F:/FPSGAMEData/Content/Monsters/MineZombies/MagicCrystalObelisk/RotatingGateV8/Materials/M_MCO_RotatingGate.uasset) · [V8 制作回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/RotatingGateV8_20261212/material.json)。现用光幕从 V9 重建，V8 仅作历史参考。NAS 待备份，未做 V8 玩法测试或渲染。

## 第三种攻击 · 震爆环 · ShockRingV7_20261212

F6 生成后先发射旋涡激光，再召唤蓝晶研究员、施放震爆环，V8 在下一轮激光前插入分割旋转门。研究员仍存活或召唤冷却未结束时跳过本轮召唤，直接进入震爆环。震爆环的易伤可作用于后续旋转门。

- 主体在 1.5 秒内抬高最多 145 厘米，按顶部净空限制行程。蓝晶切面、晶窗外壳、浮石中的蓝晶和底座晶簇同步亮起。黑瞳、眼窝和玄武岩保持原材质。0.18 秒内加速下砸，底尖撞到中央石台，碎石弹起，主体回弹后恢复深蓝悬浮。底座和角色碰撞不升降。
- 爆点在底座中央。复用 [帕维尔晶爆](../../Source/FPSGAME/Monsters/PavelCrystalNovaFX.cpp) 的冲击、碎片、光环和回声，沿用晶爆音效。帕维尔保留杖尖位置和原伤害时机。方尖碑不触发帕维尔的血量阈值或自爆保护。
- 服务器按 1.16 秒的主环扩散曲线逐一结算，半径随攻击范围，默认 30 米。波前抵达目标中心时，从底座上方 103 厘米向躯干判定魔法遮挡。石柱或实墙挡住该射线时伤害和易伤一并免除。其他角色不构成掩体。已躲过的目标出掩体后不补伤，回声不重复命中。
- 默认基础魔法伤害 96。实际受伤并存活的目标通过项目状态系统叠加 5 层魔法易伤，基础持续 10 秒，每层使魔法伤害增加 5%，沿用既有免疫和负面状态时长修正。蓄力时可破韧打断，环发出后受到硬直仍会扩散，首领死亡结束技能。

[技能逻辑](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp) · [属性与状态](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.h) · [材质制作源](../../Tools/Monsters/MagicCrystalObelisk/author_shock_ring_v7.py) · [正式材质](F:/FPSGAMEData/Content/Monsters/MineZombies/MagicCrystalObelisk/ShockRingV7/Materials/M_MCO_ShockSapphire.uasset) · [回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/ShockRingV7_20261212/material.json)。恢复时按 V5 贴图和网格、V6 激光、V7 材质的顺序制作。V7 逻辑包为 `/Game/Monsters/MineZombies/MagicCrystalObelisk/ShockRingV7/Materials/M_MCO_ShockSapphire`，通过每个首领独立的 `SlamCharge` 参数控制。NAS 待备份，未做 V7 实机或画面测试。

## 旋涡激光 · LanceV6_20261212

- 朝激光看时，旧材质使用圆柱表面法线与视线的点积。视线接近平行时，沿整条光束的侧壁都接近掠射角。V6 将视线投影到光束横截面，再计算径向亮度。单独设置蓝白亮芯、蓝色外辉和内壁亮度，按镜头距离衰减并限制自动曝光补偿。
- 眼部光团与落点光斑改用独立球面材质。发射中复用帕维尔线条的 76 个实例，光丝分别在眼部汇入和命中处散射。全射程没有阻挡时将光丝保留在眼部。光环由材质沿光束轴线绘制，按服务器施法时间推进，每 230 厘米一道，每秒前进 505 厘米。破韧、死亡或施法结束时一并关闭。服务器发布有效光束端点后客户端才切换到发射表现。
- 只改表现。持续时间、每次伤害、提前量、半径 44 厘米的命中判定、遮挡和召唤逻辑沿用 V5。伤害判定不包括光晕外缘。
- [材质制作源](../../Tools/Monsters/MagicCrystalObelisk/author_lance_v6.py) · [首领程序](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp) · [同机位可见度检查](../../Tools/Monsters/MagicCrystalObelisk/check_lance_v6.py)。[正式材质](F:/FPSGAMEData/Content/Monsters/MineZombies/MagicCrystalObelisk/LanceV6/Materials/) 使用 `/Game/Monsters/MineZombies/MagicCrystalObelisk/LanceV6/Materials`。[材质回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/LanceV6_20261212/materials.json) · [M26 临时场景对照图](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/LanceV6_20261212/)。NAS 待备份。

## 基础模型和战斗 · CombatV5_20261212

入口为 F6 怪物列表中的「魔晶方尖碑（首领）」。仅由主机放置，未加入地牢生成池。选择净高大于 7.2 米、地面平缓且能支撑半径 1.66 米底座的位置。基础生命 5200，等级 8，重型首领。实际生命受项目倍率影响。

- 保留岩座、碑身、晶窗外壳、旋涡和浮石五组四级 LOD。整体按 2 倍等比缩放，底座固定，悬浮主体随目标转向，碎石有独立起伏。晶窗和所有蓝晶切面共用不透明的深蓝材质。当前版本没有矿工、手印或幽魂雾丝。
- [首领类](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp) 使用服务器时间、施法序号和截断后的光束终点同步。首次攻击为蓝色激光。两种技能均使用帕维尔的光丝网格和出拳材质，76 根光丝在旋涡眼汇聚 1.5 秒。激光发射 5 秒，每 0.5 秒进行一次魔法伤害判定。默认每次 24 点基础伤害，半径 44 厘米，射程 30 米。根据目标移动和前方障碍修正提前量，发射期间转向上限为每秒 48 度。命中按实际光束及目标胶囊计算，掩体截断光束。
- 激光结束后间隔 1.9 秒。首次召唤优先于下一轮激光，成功召唤后间隔 2.4 秒再攻击。每次成对召唤两名[蓝晶研究员](../../Source/FPSGAME/Monsters/ObeliskResearcher.h)，20 秒召唤冷却，V5 版本在上轮仍有存活者时继续使用激光，当前轮换见 V7。先找齐两个独立落点，失败时不保留单只。首领死亡或被清除时一并移除尚存的召唤物。
- 研究员复用 `A_MinerZombie_Emerge` 的攀爬动作。将矿工 Hips 和肢体旋转映射到研究员骨架，按髋高适配根部位移，末 15 帧过渡至 `A_CrystalResearcher_Idle`。成品 60 fps、2.4 秒，由 `AMinerZombie::BeginUndergroundEmerge` 驱动出土和工头黑烟。

### 恢复与文件位置

使用 [V5 制作脚本](../../Tools/Monsters/MagicCrystalObelisk/author_combat_v5.py) 读取已保存的 V4 网格、蓝晶贴图和两种怪物的原生动作。通过无界面 UE Python 命令保存到 `/Game/Monsters/MineZombies/MagicCrystalObelisk/CombatV5`，工程 `Content/` 联接至 [F 盘正式目录](F:/FPSGAMEData/Content/Monsters/MineZombies/MagicCrystalObelisk/CombatV5/)。[制作回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/CombatV5_20261212/assets.json) 记录各包和动作来源。已有 V5 网格时可用 `MCO_V5_STAGE=animation` 仅恢复动作。工程后台日志位于 `D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Work/MagicCrystalObelisk/`。NAS 待备份，未运行游戏或制作 V5 截图。

## 历史母版 · 幽灵版 V3

制作批次 `GhostV3_20261212`。沿用 [V2](D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Docs/Monsters/MagicCrystalObelisk_GhostV2_20261212.md) 的 3.60 米尺度、正面 −Y、地面中心原点和 13 个分件。V2 母版与评审图存入可恢复归档。

## 模型与实拍

- [Blender 5.1 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GhostV3_20261212/BlenderMaster/MagicCrystalObelisk_Ghosts_V3.blend) 内嵌贴图，保留岩座、上下碑身、旋涡、黑瞳、魂体等独立枢轴和工作室灯光。材质表现以母版为准。
- [GLB](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GhostV3_20261212/Exports/MagicCrystalObelisk_Ghosts_V3.glb) · [FBX 目录](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GhostV3_20261212/Exports/) · [纹理](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GhostV3_20261212/Textures/) · [几何与分件回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/GhostV3_20261212/model.json)。
- [正面与侧前方同框](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/GhostV3_20261212/Obelisk_V3_Pair.png) · [正面](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/GhostV3_20261212/Obelisk_V3_Front.png) · [侧前方](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/GhostV3_20261212/Obelisk_V3_ThreeQuarter.png) · [矿工鬼魂](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/GhostV3_20261212/Obelisk_V3_Ghosts.png) · [旋涡眼](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/GhostV3_20261212/Obelisk_V3_Eye.png) · [岩爪与底座](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/GhostV3_20261212/Obelisk_V3_Base.png)。这些画面由 Cycles 加载已保存的母版后另行拍摄，制作回执中的渲染标志仅描述建模脚本。

## V3 改动

1. 从项目矿工原型局部加密，重塑双眼、眉弓、颧骨、鼻腔和下颌。两顶矿帽增加灯圈、固定钉和曲面镜片。手掌体素融合后重刻掌纹，沿晶壳内壁弯曲。
2. 三套 1536² 烟雾纹理分层铺在弯曲网格上，从下颌和手腕延伸至晶体深处。取消 V2 的细线束。烟缕在远景 LOD3 省略。
3. 旋涡改为沿眼窝凹腔展开的透明渐隐漏斗，独立黑瞳和 2048² 冷光雾臂。晶齿、蚀刻岩片、斜裂隙和浮石保持独立几何。
4. 重新制作 4096² 蓝晶与 2048² 玄武岩 PBR 纹理。岩爪根部压入多层碎石。局部接触阴影写入顶点色 `Tint`，A 通道控制晶窗和幽灵透光。

| FBX | 三角面 |
|---|---:|
| LOD0 | 226,660 |
| LOD1 | 126,452 |
| LOD2 | 55,481 |
| LOD3 | 21,819 |

## 重建

依次运行 [贴图脚本](../../Tools/Monsters/MagicCrystalObelisk/make_surfaces_v3.py)、[Blender 制作与导出脚本](../../Tools/Monsters/MagicCrystalObelisk/author_obelisk_v3.py)。脚本从工程 Content 联接解析 F 盘。依赖 MineZombies/BlenderMaster/MinerZombie_Master_V2.blend 和 MineZombies/Props/MineProps_Master.blend，以及项目原有的五指拓扑函数。重建会更新此批次同名文件，手工迭代应先另存。

[渲染脚本](D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Tools/Monsters/MagicCrystalObelisk/capture_obelisk_v3.py) 从已保存母版运行，本批参数为 `-- Ghosts Eye Front Base ThreeQuarter Pair`。同框模式使用两个共享网格的实例，排在最后。日志在 `D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Work/MagicCrystalObelisk/author-v3-135315.log`、`capture-v3-135411.log`。

GLB 使用三角化副本和统一的 `Tint` 颜色流。Blender 导出器在玄武岩、蓝晶、晶窗的粗糙度和金属度合并时提示沿用首个采样器，两路实际取自同一 ORM 图。第三方查看器对透明排序、视角发光与 Blender 原生材质的表现可能不同。尚未接入 UE、绑定动画或运行游戏。NAS 待备份。

## 后续版本 · 旋涡眼岩层 V4

`EyeRimV4_20261212` 由 [局部制作脚本](../../Tools/Monsters/MagicCrystalObelisk/refine_eye_v4.py) 读取 V3 母版，复用 V3 的坐标和导出函数。06 分件按实际切口重做层状玄武岩、自然剥片与接触阴影，上沿蓝晶根部向内收。05 分件只压薄眼窝高度左侧的附着岩块。保留旋涡和黑瞳、幽灵、底座、原有贴图和灯光。V3 母版及截图不覆盖。

- [V4 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/EyeRimV4_20261212/BlenderMaster/MagicCrystalObelisk_EyeRim_V4.blend) · [GLB](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/EyeRimV4_20261212/Exports/MagicCrystalObelisk_EyeRim_V4.glb) · [四档 FBX](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/EyeRimV4_20261212/Exports/) · [回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/EyeRimV4_20261212/model.json)。整模四档三角面数依次为 245,240、136,954、59,755、23,939。
- [V3 眼窝](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/GhostV3_20261212/Obelisk_V3_Eye.png) · [V4 眼窝](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/EyeRimV4_20261212/Obelisk_V4_Eye.png) · [正面](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/EyeRimV4_20261212/Obelisk_V4_Front.png) · [侧前方](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/EyeRimV4_20261212/Obelisk_V4_ThreeQuarter.png) · [双角度全身](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/EyeRimV4_20261212/Obelisk_V4_Pair.png)。用 [Cycles 脚本](D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Tools/Monsters/MagicCrystalObelisk/capture_eye_v4.py) 加载 V4 母版，参数 `-- Eye ThreeQuarter Front Pair`。
- 制作与渲染日志为 `D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Work/MagicCrystalObelisk/rim-v4-140747.log` 和 `rim-capture-v4-140807.log`。GLB 仍有 V3 同类采样器合并提示。未进行 UE 接入或游戏测试。NAS 待备份。

## 历史接入 · UE5_V4_20261212

在 F6 怪物列表的「魔晶构造体」下方选择「魔晶方尖碑（首领）」。由主机生成，正面朝向召唤者，放置需要上方约 3.6 米净空和半径约 0.8 米的支撑面。保留通行与视线检测，独立于导航网格。无自然刷新、随机事件和最终首领池引用。

- [AMagicCrystalObelisk](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.cpp) 暂用魔晶构造体的等级 8、基础生命 5200 和重型首领属性，生命套用项目倍率。受击时眼窝短暂亮起，死亡关闭碰撞、沉入地面后移除。通过 MonsterCombatComponent 提供名称与血量。没有自动攻击、追击或技能。后续攻击可从 [GetEyeLocation()](../../Source/FPSGAME/Monsters/MagicCrystalObelisk.h) 取得旋涡中心世界坐标。通用攻击入口现为关闭状态，位于 MonsterCombatComponent.cpp 的 CanAttackTarget 调用分支。
- [F6 入口](../../Source/FPSGAME/Development/DevelopmentSpawnComponent.cpp) 使用 `/Script/FPSGAME.MagicCrystalObelisk` 和 ID `MagicCrystalObelisk`。预加载只在请求此类时收集七组网格，游戏路径 `/Game/Monsters/MineZombies/MagicCrystalObelisk`，物理目录 [F 盘正式资产](F:/FPSGAMEData/Content/Monsters/MineZombies/MagicCrystalObelisk/)。
- 由 [Blender 导出脚本](../../Tools/Monsters/MagicCrystalObelisk/export_ue_v4.py) 读取 EyeRimV4 母版，在公共落地点分出底座、碑身、前晶窗、虹膜、碎片、矿工与雾丝。输入为 [七组四档 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/UE5_V4_20261212/FBX/) 和 [V3 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GhostV3_20261212/Textures/)。UE 使用 [导入脚本](../../Tools/Monsters/MagicCrystalObelisk/import_ue_v4.py) 保存网格、材质、贴图与 LOD。[导入回执](F:/FPSGAMEData/ArtProduction/MagicCrystalObelisk/UE5_V4_20261212/import.json) 记录各部件的资源包、材质槽和范围。默认全量恢复，MCO_STAGE=material 可重建材质并重新绑定现有网格。
- 编译 FPSGAMEEditor 后用 [D3D12 镜头脚本](D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Tools/Monsters/MagicCrystalObelisk/render_ue_v4.py) 从目录数据装配 M26「蓝晶钟乳穹殿」，在临时场景放置正式类并补光。[UE 渲染原图](F:/FPSGAMEData/trash/MineKeepsakesObelisk20261213/ArtReviews/MagicCrystalObelisk/UE5_V4_20261212/)。仅出图，不保存关卡，未启动 PIE 或进行玩法测试。日志保存在 `D:/FPS3D/FPSGAME/trash/MineKeepsakesObelisk20261213/Work/MagicCrystalObelisk/`，NAS 待备份。
