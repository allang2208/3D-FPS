# 手枪 360 条专项核查 · 2027-01-01

[核查报告](../../../Docs/Production/PistolChecks-20270101/README.md) · [范围](../../../Docs/Production/PistolCoverage-20270101.md) · [近期收束工作流](../../../Docs/Production/CloseoutWorkflow.md)

本目录只记录核查方法，不接入运行时，不处理旧件。生产资产和游戏代码只读。六个 PI 编号各自沿用原台账，单独按明细编号关联回执。没有回执的动作、未确认的设计意图、测试环境错误和运行风险分开判断。

## 本次取证

本次取得五份原生回执。组件任务与挂点补读未取得执行窗口，不能当作实机证据。当前结果见[独占队列回执](../../../Docs/Production/PistolChecks-20270101/queue.json)和[逐条记录](../../../Docs/Production/PistolChecks-20270101/Cases.md)。

- `inventory.py` 从台账、物品及改造目录、六份制作清单读取正式关系。对照文件与 SHA-256，识别供体和现役消费者。复用 R19 的导入及制作源证据。
- `resolve.py` 追索实际的公共选项过滤、改造件、枪身、挂点、供体及装填器。读取武器模型，按目录键和宿主核实资源。选项同名不会直接推断为模型共用。
- `matrix.py` 展开左右手、武器组、枪身和关联改造。代码条件推演与原生观测分开保存。交叉索引按单条适用关系展开，不把多槽全排列计入本次样本。
- `engine.py` 和 `functional_fit.py` 分别通过 V4.2 的 `Tools/Build/Invoke-UEPython.ps1` 独立排队，前者按资源加载并读骨骼动画。后者计划用临时组件核对双手实例隔离、槽名、材质及部件撤下，未获执行窗口。只读运行，不写回 UE 包。不得绕开排队、从副本启动 UE 或重新发布。
- `package_seats.py` 直接读取包中已保存的插槽名称和相对位置，`part_checks.py` 检查选项及部件映射，`socket_review.py` 预留公开组件接口复取。`foregrips.py` 比对实际配置、计算限制和说明符号，`grip_frames.py` 读取确认的生产通道，在五种手位下检查局部变换。`queue_receipts.py` 仅记录本批回执。
- 原生审查使用 `Tools/Build/Invoke-UEHeavy.ps1 -ReadOnlyReview`。用到 ShotgunAttachmentAudit 的 PistolAmmo、PistolBody DualStandards 和 PistolBody Completion，以及 WeaponEquipCameraAudit 的 PistolOffhandEquipQA。全部以 NullRHI 独立执行，不渲染，不使用个人存档。入口的覆盖上限及失败记录见报告。不要原样重跑已知过时的检查。
- `evidence.py` 比对来源、真实动作路径和原生结果。`report.py` 保留每个案例的不同证据与未决问题。工具读取本批输入，不接受修改历史回执来消除未通过项。`publish_plan.py` 产生本会话的增量计划，已核销项跳过。正式提交仍须使用[唯一台账工具](../CloseoutBoard/README.md)。

取证期间中间文件位于 `Work/PistolChecks-20270101/`。永久回执在 `Docs/Production/PistolChecks-20270101/`。复查只对新授权的缺口和变化新开工作目录及回执批次，不覆盖现有记录。此目录不含自动执行入口，不会接管其他会话。
