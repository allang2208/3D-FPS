# 双持原厂手枪复核 R3

[近期工作流](../../../Docs/Production/CloseoutWorkflow.md) · [36 组回执](../../../Docs/Production/PistolDual-R3-20270101/README.md) · [R2 检查入口](../PistolChecks-R2-20270101/README.md)

本批只处理 PI-DUAL 的 36 个顺序组合。按两手武器实例建立对应关系，不能把 A 配 B 的结果复制给 B 配 A，也不能把同款两把枪合并成一把。共用基础动作，左右手分别应用自己的动作阶段、枪械挂点和换弹时钟。第一人称、单手枪和其他改造专项沿用既有范围。

## 复核入口

- 修改前将本批次源码、依赖与原始证据保存在独立 F 盘目录。工作记录在工程内 `Work/PistolDual-R3-20270101`，正式结果在 `Docs/Production/PistolDual-R3-20270101`。不得覆盖历史结果。
- 原生构建使用 [V4.2](../../Build/README.md) 的 `Build-Editor.ps1 -WaitForEditor`。取得正式发布证明后运行检查。两项审查使用实际加载的模块批次关联源码。
- 体态复核由队列 `Invoke-UEHeavy.ps1 -ReadOnlyReview` 调用 `-run=ShotgunAttachmentAudit -PistolBody -DualStandards -DualOrderedActions -DualBasePairsOnly`，输出至本批独有路径。保留 R2 全部动作、阈值和枪型索引。追加与参考骨长的比较，以及回握时的分手握点误差。仅在用户授权时针对未结编号运行。
- [wire.ps1](wire.ps1) 是本批的本机联机入口。按 `Invoke-QueuedTask.ps1 -Kind Review -AssetMutex` 的同一张票管理主机、客机与重连。每个进程使用独立检查档，回环端口为 19973。客户端确认本轮新武器实例和远端两套动作绑定后，再启动握枪换弹观察窗。未就绪超时作为失败返回。
- [receipts.py](receipts.py) 只读取已生成的构建与实测证据，按组合和侧别归并。记录挂接位置、角度、肘部伸展、骨长、接触深度和实际换弹时间。网络验证包含固定 0.90 秒源姿势下的持续观察，用来区分动作起始时刻与当前源帧。不能据此推断公网对战或画面已经验收。
- [ledger.py](ledger.py) 只生成本批单项回执和主表增量。原始登记、核销、勾选与回读使用 [CloseoutBoard](../CloseoutBoard/README.md) 统一入口。完整 36 组进入待办前，原 PI-DUAL 记录和前一批证据必须一致。已核销后不得重新套用脚本或复用旧候选。
