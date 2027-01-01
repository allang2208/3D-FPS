# 手枪专项补查 R2 · 审查代码说明

[工作流](../../../Docs/Production/CloseoutWorkflow.md) · [结果与恢复入口](../../../Docs/Production/PistolChecks-R2-20270101/README.md) · [上一批发现](../../../Docs/Production/PistolChecks-20270101/Findings.md)

此处只维护手枪审查工具，游戏规则、玩家存档和正式资产保持不变。范围键为 `PI-CHECK-R2`、`PI-ADAPT-R2` 及原六个 PI 专项。用户只为本次手枪检查源码批准了父目录读保护的窄范围例外。此例外不能沿用到后续任务。

## 已有入口

全部从工程根运行，按 [V4.2](../../Build/README.md) 走队列。收到明确核查指令后，先从 [台账](../CloseoutBoard/README.md) 选定尚缺的证据，使用本批次独有的输出位置。不要重放已有检查。

|开关|适用范围|
|---|---|
|`ShotgunAttachmentAudit -PistolAmmo`|用真实物品栈验证开火、装填、打断、共享储备和旧档回传|
|`-PistolAmmo -OrderedAuthority -PistolAuthorityPlan=<本批 JSON>`|按 6/8 和 9/11 两组槽位及实例核对命中和装填的服务端处理函数|
|`-PistolBody -DualStandards -DualOrderedActions`|双枪全顺序和改造对照，补齐异款装备、装填与中断轨迹。追加 `-DualEagleDelta` 只取含沙鹰的 11 组|
|`-PistolBody -Completion`|独左、切空、法杖、物理弹壳、实际掉匣、持握和回执时钟|
|`-PistolBody -Completion -PistolFeedDelta`|只测七种弹匣、两个装填器的双手装填与掉落|
|`-PistolBody -PistolCasesR2 -PistolPartsPlan=<本批 JSON>`|实装、卸下、属性、持握、占手、换组和恢复。使用审查档，不提交正式改造订单|
|追加 `-MarkerCycle`|读取切枪和供弹状态，等正式装备时钟走完，再按枪支实例核对标记弹发射、扣除与常规枪弹余量|
|`-ShotgunWireAudit -PistolPresentationWire -PistolOrderedWire`|本机监听主机、客户端和新连接，使用 [ordered_wire.ps1](ordered_wire.ps1) 通过 Invoke-QueuedTask 的 Review 同票执行|
|联机追加 `-PistolLaserDelta`|分别检查左右手远端激光和重连状态。由上述脚本按 Laser 批次选择，主机与观察端各写一份记录|

表中除联机外均由 `Tools/Build/Invoke-UEHeavy.ps1` 执行 `-run=ShotgunAttachmentAudit`，带本批独占的 `-Output=`、日志和 `-NullRHI`。联机脚本只接受队列环境和新证据目录。所有 UE Python 审查由 `Tools/Build/Invoke-UEPython.ps1` 启动。

## 输入、回执与复查边界

- [make_trials.py](make_trials.py) 展开剩余 331 个编号。已通过和确认排除的 29 条不进入输入。枪身分支通过宿主和槽位索引，右手、左手分开。同款双枪需要不同实例。
- [interfaces.py](interfaces.py) 用 UE 临时组件检查槽名、材质和网格恢复。材质名字冲突时，[contact_readback.py](contact_readback.py) 用原生索引复核，并通过组件读实际挂点。
- [match.py](match.py) 按枪型及动作汇总，保留原阈值。[collect_cases.py](collect_cases.py) 按明细编号关联原生回执，动作未覆盖、实际观察失败和待改设计分别记录。
- [audit_receipts.py](audit_receipts.py) 记录实际加载的构建批次，排除旧模块产生的 BooksMarkersR2 和 LaserR2。标记弹先看 BooksMarkersR3，再依次合入 ReadinessR4 与 StaffFeedR5 的未通过样本。按原编号、主副手、枪身、侧别和部件匹配，禁止把额外采样计作新项目。
- 首次加载法杖时，独立检查只有场景更新，缺少完整引擎帧循环。FirstStaffR6 仅在当前进程使用 `-ini:Engine:[ConsoleVariables]:s.StreamableDelegateDelayFrames=0`，沿用 StaffFeedR5 首个样本及相同检查。不要写入工程配置。检查记录及覆盖边界见 [FirstStaffMode.json](../../../Docs/Production/PistolChecks-R2-20270101/FirstStaffMode.json)。
- 早期领取例外和一次性安装程序已移交同卷 trash，旧例外不得重放。新批次只能由统一台账按当前范围认领。
