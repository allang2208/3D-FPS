# 手脑 R9 · 接入、联机与资产收尾

以 [正式双手锁喉](handbrain-grip-r9-live-20261226.md) 为准。继续使用原蓝图 `/Game/Monsters/HandBrain/BP_HandBrain`、R2 活体、R3 冠手、R5 世界效果集与 R9 专用近景动画和材质。没有第三只鬼手。千手禁锢保持魔攻 × 1.2，默认基础 81.6，基础禁锢 0.8 秒。0.78 秒仍受限、0.81 秒已释放的边界按本地默认角色核对，联机角色另按各自属性结算。

## 正式路径清点

| 入口 | 实际接入与处理 |
|---|---|
| 出生与资源 | `DevelopmentSpawnComponent` 的 HandBrain 项、村庄刷怪器、丘陵夜袭名册、伐木场、采石场、铁矿场和天文台任务使用同类手脑。任务按预加载路径取蓝图，`FDungeonMonsterRenderPreparation::BodyMesh` 解析 VisualMesh。效果集和近景动画为硬引用，`DefaultGame.ini` 已列入手脑目录。 |
| 地牢 | 树篱迷宫专属伏击第 2 组读取手脑蓝图。修复资源失败时回退到无模型原生类的问题，改走原有 DiscardEncounter 和 NotSettled。旧文档所说的终局手脑已经由当前生成器改为何雀，保留现状。 |
| 伤害与状态 | [战斗组件](../../Source/FPSGAME/Monsters/MonsterCombatComponent.cpp) 的攻击选择、忙碌、受控及生命查询，[弱点入口](../../Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp) 转到动态口部轮廓，[攻击逻辑](../../Source/FPSGAME/Monsters/HandBrainSpecial.cpp) 在服务端检查落点、身高、掩体、恐惧和去重。千手禁锢保持 14 秒冷却及 150 cm 半径。左右横抡保持 2 m 和 140°，在第 0.50 至 0.70 秒命中，按切向施加推力。第 0.84 秒撑地没有第二段扣血。 |
| 受击者 | 原有状态组件、受击移动、闪避、跳跃、突进、恐惧与状态显示保持接入。禁锢只控制移动。命中与落空轨迹各 257 个采样点。镜头与武器反馈仅作用于本地第一人称，检查了净化、换视角、打断、死亡与解除。 |
| 死亡与归属 | 击杀和经验继续走 NotifyKillByOwner、AwardKillByOwner，任务死亡检测使用 Health 和死亡状态。客户端保留软体倒地，专服仅处理死亡状态、碰撞退出、击杀经验归属与寿命。实际奖励存档和各地图完整任务流程只追踪了代码入口。 |

## 修正与性能

- [手脑状态](../../Source/FPSGAME/Monsters/HandBrainMonster.cpp) 在攻击期间增发稀疏的 16 位动作年龄样本，按 150 毫秒间隔更新。客户端按本地经过时间和可信的服务器时钟前进，避免时钟回调倒放。初始复制不重复播开场，过期砸击不补播，嚎叫从已过的时间开始。
- [近景与场景效果](../../Source/FPSGAME/Monsters/HandBrainEffects.cpp) 改取本地控制器，忽略不同步的施法批次。摄像机由本人受缚信息驱动，旁观玩家只接收场景表现。命中后立即捕获并发布状态，避免只要求网络更新却仍发送上一份状态。
- 砸击投地点只向场景支撑物查询，避免玩家胶囊截住投线。平地实测拳心位于正前 160 cm，提示面高于地面 3 cm。嚎叫在受击回调打断后停止后续结算。
- 专服跳过纯视觉提示材质、额外冠手、锁喉视效及无阻挡尸体的软体解算。提示环、鬼手、拳风与扬尘碎石关闭不必要的光追可见性。冠手离屏不再强制刷新，近景和主攻击命中保留精度。碎石和烟尘分组更新实例数据，避免整组逐帧重建渲染代理。

## 从已保存资产与渲染缓冲读回

| 骨骼网格 | LOD0 三角面 | LOD1 | LOD2 | 骨骼数 |
|---|---:|---:|---:|---:|
| 活体 | 230,023 | 109,950 | 45,084 | 39 |
| 冠手 | 59,992 | 31,194 | 14,698 | 170 |
| 复用鬼手 | 27,270 | 13,634 | 5,454 | 23 |
| 软体尸体 | 186,560 | 80,034 | 30,036 | 733 |

以上均为整包级数据，战斗中按状态隐藏部分分段，不能把四行相加当作实际同帧成本。四种骨骼网格均未启用 Nanite。按项目规范由骨骼 LOD、更新率、可见性和尸体预算管理，保留近景握指和软体形变。两只近景鬼手固定使用 LOD0，世界鬼手使用 LOD1。地面/气流平面仅 2 面，碎石 80 面且为移动实例，均不启用 Nanite。活体使用 15 个物理体、3 个约束，特效组件不参与碰撞。11 条动作的骨架绑定匹配，材料依赖中查到 28 张纹理，6 张 4K、21 张 2K、1 张 1K，无强制常驻标记。纹理分辨率和面数不等同于实机显存或帧率。

[资产与面数清单](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/asset-report.json) · [正式双手命中](F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_R9Live_20261226/caught.mp4) · [侧移脱离](F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_R9Live_20261226/escape.mp4) · [横抡](F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_SealR5_20261226/sweep.mp4) · [反向横抡](F:/FPSGAMEData/ArtReviews/Monsters/HandBrain_SealR5_20261226/reverse.mp4)。D3D12 离屏检查使用相同的战斗和展示代码，后续增加了客机短时保留蓝图类引用和等待测试档案的逻辑，未改画面。未取得独立 GPU 帧耗时、多人公网、极端丢包或密集夜袭压力测试结果。

## 检查方法与范围

使用 [原生临时世界检查命令](../../Source/FPSGAME/Development/HandBrainSealAuditCommandlet.cpp) 和 [独立联机夹具](../../Source/FPSGAME/Development/HandBrainWire.cpp)。联机夹具仅在编辑器构建显式带 `-HandBrainWire` 时运行，使用真实角色、PlayerState、手脑蓝图以及战斗组件的 CanAttack/TryAttack。测试控制站位、冷却和施法顺序，关闭手脑自动寻路决策。以同机 127.0.0.1 的 IpNetDriver 建立两个进程，用户目录、测试角色和存档均与正式存档分开。弱网参数是主客双方各自配置 65 ms 发包延迟和 3% 丢包模拟，不代表公网实测延迟。

- [本地检查日志](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/audit-20261226-215749.log) 记录口部正反面、张嘴时段、砸击落地、攻击选择和冷却、双印去重、149/151 cm 边界、掩体、恐惧保护、视角恢复、横抡单次结算和左右位移。72 项通过，0 错误。汇总中的 6 条警告为 5 条 ModelingService Python 同名暴露以及 1 条隔离目录未找到村庄存档。
- 首轮监听测试有出生点冲突，复测先让出出生点。早期专服夹具自行设置的临时档案会与真实档案上传竞争，已移除临时档案，等客机档案实际绑定后才开始测试。血量净变化受回复影响，命中次数按服务端伤害回执单列。测试工具的报告解析和无本地玩家的专服就绪判定也已修正。
- 一轮客机等待共享缓存服务时中断了多次动作观测。改用测试进程专属的本地缓存回退设置，没有修改项目全局配置。另一轮重入时有 1009 ms 的 Default__BP_HandBrain_C 网络序列化等待，动作和恢复状态同帧到达。客机现于手脑网络实例销毁后保留其类引用 5 秒，不保留怪物、受害者或镜头。重入测试在隐藏期间额外触发一次客机垃圾回收，检查蓝图仍在内存中。
- “重入”验证的是客机已连线而该怪物在攻击中途首次对其相关，不等于新玩家从公网全新连接或任意长时间断线重连。首次冷加载、长时间离开后重载仍可能耗时。

### 正式构建联机复核

- [监听主机和客机 12 / 12](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/listen-20261226-215517-352/summary.json) · [专服加客机模拟弱网 11 / 11](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/dedicated-weak-20261226-215635-343/summary.json)。两轮和本地检查使用同一正式构建模块，摘要中记录了对应文件哈希。主机与客机互换被抓角色，观察方没有收到对方的近景鬼手、镜头或专属移动限制。已测移出范围、重叠双印去重、打断、净化、重入、双向横抡、砸击、恐惧、死亡。专服不创建近景特效和软体尸体，客机保留倒地表现。
- 客机在两次 GC 重入时观察到攻击已进行至1.088 秒与 1.087 秒。测试角色普通锁喉和重叠双印均各收到 1 次 64 点伤害，离开时 0 次。64 是该联机角色经过减伤后的回执，不能用来替换 81.6 的基础值。左右空旷横抡分别测得 125 cm 位移。

### 调试时的异常记录

- [一次弱网提前打断观测未完整通过](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/dedicated-weak-20261226-214427-764/summary.json)。服务端命中后约 0.26 秒被打断。客机收到预警和打断，未采到期间的短抓握，最终没有残余效果或锁定。[相同隔离模块复跑](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/dedicated-weak-20261226-214750-825/summary.json) 与正式构建复跑均通过，仍可能在严重卡顿或丢包时跳过已经结束的短反馈。不为补看动作重加控制或额外伤害。

## 范围外与已知差异

旧 [全怪常量检查脚本](../../Tools/Monsters/check_monster_core_stats.py) 仍按 2026-09-28 的历史六维推导断言，[全表运行结果](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/core-stats.txt) 共 12 项差异，包含手脑。按物防、魔防、暴击抗性顺序，旧脚本为 75 / 65 / 40，当前工作区 [实际常量表](../../Source/FPSGAME/Monsters/MonsterCoreStats.cpp) 为 66 / 62 / 30。这是既有数值与旧校验基准之间的差异。没有擅自改平衡或放宽断言。专服启动日志另有练习靶字体、GameFeatureData 规则提示，未修改无关共享配置。

## 构建与恢复

- [正式构建记录](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/final-build.json) 对应 FPSGAMEEditor Win64 Development，模块 SHA-256 为 `485CA4E0404612954BBBC3DEE0E28C3582B6FFBD41243F2E412F6860B3DDD465`。保留 [构建日志](../../Saved/BuildEditor/HandBrainCloseout-20261226214538.log)。本次未打包，也没有更换 R9 资产。
- [收尾前源码](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/Before/) · [源码对照](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/Before/delta.json) · [复测脚本](../../Tools/HandBrain/Closeout/)。如需回到此次排查前的 R9Live，按备份差异仅撤销本次手脑修改。共享的 MonsterCombatComponent.cpp 和 DungeonRandomEventNode.cpp 只回退保留类引用与迷宫伏击校验对应段落，保留同期其他改动。独立新增的测试入口为 Development/HandBrainWire.h、HandBrainWire.cpp 和 Tools/HandBrain/Closeout。回退代码后重新编译编辑器模块。此前版本的资产另见 [R9Live 恢复说明](handbrain-grip-r9-live-20261226.md)。
- 已将两轮被正式构建替代的临时链接文件共 22 个、216,137,540 字节移入工程 `trash/handbrain-closeout-20261226/`，见 [首次归档](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/private-archive.json) 与 [重入复查归档](F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226/reentry-archive.json)。同盘可恢复，未释放磁盘空间。后续已退役隔离宿主，见[最终发布与归档记录](../Publication/HandBrainR9_20261226/README.md)。
