---
name: fpsgame-task-closeout-audit
description: FPSGAME 对话收尾全景自检、联机排雷、性能优化与 UE 5.8 Nanite/LOD 决策标准工作流。当用户在任务收尾阶段说「看看你这一段对话中的工作是否都做完了，有什么遗漏或者bug，特别是联机部分。该做的合理优化是否都做了，导入的模型是否都做了nanite处理，性能是否友好」或请求收尾核查、联机排查、性能优化与模型 Nanite 决策时使用。
---

# FPSGAME 任务收尾自检与 Nanite 决策工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

## 收束工作流入口

用户直接下达“收束工作流”即可按已指定对象执行[标准步骤](../../skills/fpsgame-storage-cleanup/references/closeout.md)。涉及并行专项时读取[台账规则](../../Docs/Production/CloseoutWorkflow.md)。常规收尾只处理本次产物，保留最新认可源及实际复用分支。一次性预览、失败候选、临时宿主和废案当次收拢。仅用户要求时开展额外审计、测试或 Git 推送。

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

## 多模式手枪收尾

参照[双持、装配和满包旧档的判定](../fpsgame-storage-cleanup/references/branch-checks.md)。先核对样本与发布批次。只补测尚未通过的分支，保留原来的判定阈值。

## 磁盘标签与实际 Nanite 数据

仅在授权回读的范围内，按包名和批次指纹核对版本。已启用但磁盘三角形标签为零时，用支持 Nanite 的后台渲染配置读取 Nanite 顶点数、三角形数和回退网格。排队期间变更的包单列新指纹。无有效渲染上下文或载入失败的样本保留为未读。不要据此重存网格或批量切换开关。

按实际使用方区分默认材质、组件逐槽覆盖与未覆盖路径。标出有问题的具体槽和使用方。有效几何读数不能证明同屏性能、着色开销或联机效果。

**同一批次的导入、保存和冷读。** 按[共享设置与专服尺寸](references/saved-scene-meshes.md#共享设置与专服尺寸)区分编辑时的候选值、重新加载后生效的共享 LOD 参数和专服使用的尺寸。
