---
name: fpsgame-task-closeout-audit
description: FPSGAME 对话收尾全景自检、联机排雷、性能优化与 UE 5.8 Nanite/LOD 决策标准工作流。当用户在任务收尾阶段说「看看你这一段对话中的工作是否都做完了，有什么遗漏或者bug，特别是联机部分。该做的合理优化是否都做了，导入的模型是否都做了nanite处理，性能是否友好」或请求收尾核查、联机排查、性能优化与模型 Nanite 决策时使用。
---

# FPSGAME 任务收尾自检与 Nanite 决策工作流

**第一条　FPSGAME 文件落盘与引用路径。** 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**多段怪物攻击**　按实际使用者、独立包、母带和场景声分组。联机区分免控、随机抵抗、漏判和漏同步。按同屏成本、LOD 和细节用途判断减面。[钟尾棘蟒与魔偶实例](../ue5-monster-workflow/references/hedge-serpent-combat-closeout.md)。

**武器收尾。** 区分发射数、服务器发出的表现通知、客户端预算选择、实际显示和归还数量，终点误差只比较同一事件。读取旧压测表时注明原构建与场景。回收含目录联接的隔离宿主前逐个辨认目标，保留任务外的正式库和存档；共享索引与远端不同步时按工程第 8 节分离本次发布。见[收尾案例](../../Docs/Weapons/viper-combat-closeout-20261229.md)。

### 多模式手枪收尾

用武器自己的握持方式和换弹接触窗口定义断言，分别记录本地处理器、进程间传输、断线重连和声音验证。小心将旧测试夹具的假设当成模型问题。保留用例前后证据，见[手炮收尾与恢复](../ue5-weapon-workflow/references/ferro-mode-and-assembly.md#收尾与恢复)。

[联机切枪的证据与私有宿主清退](references/arm-switch-evidence.md)

**跨版本角色收尾。** 从角色加载路径和每档材质槽反查实际模型，同时追踪软引用、打包目录、制作脚本读取的旧版布料、动作供体和帧数据。资产注册表看不到 Python 拼接的输入路径。退役候选与最终资产分开列，按运行引用闭包保护共用依赖。若对照视频要退役，先让重建流程能从保留的动作源生成对照。统计特效优化时分别报有效顶点、补齐后的提交量及网格重建次数，和实机帧耗分列。参见[午后收尾案例](../../Docs/Production/Afternoon-Closeout-20261228.md)。

审计怪物抓取、位移和共享掉落时，使用[怪物联机收尾检查](references/monster-network-closeout.md)。分别核对受害者、旁观者和服务器日志，保留失败样本与同口径复测。

**区分网测与性能证据。** 用户要求对应检查时，先记录被测模块和正式包版本。施法逐招对照服务器接触次数、客户端本地结算次数、预警和声音次数。覆盖同序号更新、结束先到、掉目标、护盾破裂与重连。把模拟回调、真实专服加远端客户端、监听主机分别列出，标明每向延迟、丢包及实际运行的场景。

NullRHI 下自定义计时只说明采样区间内的 CPU 成本。记录样本数、P95、峰值、并行负载和缓存状态。复用网格时区分已分配容量、有效面数和提交量。没有图形设备采样就把 GPU 耗时列为未测。保存资产清单是历史快照，清退前按当前包依赖、制作重绑输入和回退版本重新核对。

在已发布的建筑或房间中核对 Nanite、自动减面 UV、实例覆盖材质和旧版退场时，参见[场景网格的保存后回读](references/saved-scene-meshes.md)。

排查短控制、移动状态、镜头归属、网络相关性与蓝图冷加载时，读[抓取和短控制的联机复核](references/capture-network.md)。

本工程实践见[随机场景的联机顺序、资产回读和统计口径](references/procedural-scene-readback.md)。

完整工作规划、自主权衡边界、Nanite 决策规则与收尾排查清单统一维护于仓库快照：
- 完整收尾工作流：[fpsgame-task-closeout-audit](../_shared/fpsgame-task-closeout-audit/SKILL.md)
- UE 5.8 Nanite vs 多级 LOD 决策规则：[nanite-decision-rules.md](../_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md)
- 联机、性能与资产收尾排查要点：[closeout-audit-checklist.md](../_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md)

关联工程基线（按需按领域查阅，不盲目全读）：
- 联机权威与网络合同：[ue5-multiplayer-netcode](../ue5-multiplayer-netcode/SKILL.md)
- 性能开发约束：[fpsgame-performance-development.md](../ue5-performance-packaging/references/fpsgame-performance-development.md)
- 关卡批量 Nanite 与无头真 Nanite 实拍：[nanite-rollout-collision-and-commandlet-qa.md](../ue5-performance-packaging/references/nanite-rollout-collision-and-commandlet-qa.md)
- 遵循工程默认规则：后台执行、仅按需编译 `FPSGAMEEditor Win64 Development`（不编独立 EXE/不打包）、不主动启动交互式 UE 或 PIE、汇报简洁直陈事实并标明 `runtime_tested=false`。
