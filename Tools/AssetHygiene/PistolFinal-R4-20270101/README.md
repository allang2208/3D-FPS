# 手枪收尾复核 R4

[结果与恢复](../../../Docs/Production/PistolFinal-R4-20270101/README.md) · [近期工作流](../../../Docs/Production/CloseoutWorkflow.md) · [统一队列](../../Build/README.md)

本批 11 个原编号已经核销。下列信息仅用于定位和恢复，不能从历史命令自动重播已完成任务。

- 原厂战斧保留 OH02 制作源与公共材质。实际 UE 包使用 `M_TacticalHatchet_Head_Factory_RuneCarrier`，握柄和柄尾继续使用 `M_TacticalHatchet`。重导后按 `SourceAssets/OneHandAxe20261101/CommonRunes20261104/Factory.json` 取出 target_slot，在基础材质就绪后最后写回静态网格的独立槽名。旧导入脚本的 set_material 步骤不能覆盖这次槽名更新。[carrier.py](carrier.py) 的写入只接受本批改前哈希和未被占用的包。发布走 Invoke-UEPython，重新加载时使用独立进程和 `-PIReadCarrier`。不得清空已有回执来强制执行。
- 原生装备限制使用 ShotgunAttachmentAudit 的 `-PistolAmmo -PistolBookGateR4`。服务端通过隔离影子档走实际装备处理函数。大弹鼓使用 `-PistolBody -DualStandards -DualDrumFitR4`，按方向、枪身及实际安装的手别分组。两者由 Invoke-UEHeavy 的 ReadOnlyReview 排队。
- 赐福激光用 [wire.ps1](wire.ps1) 在 Invoke-QueuedTask 的 Review 与 AssetMutex 下启动一组隔离主客机及重连，回环端口 19974。只检查双 Pit Viper，手别和枪身必须在两端对应。底层开关为 PistolOrderedWire、PistolLaserDelta、PistolPitLaserR4。
- [review.py](review.py) 读取命名回执和运行批次，核对新旧武器及动作来源，不会自行修改主表或启动 UE。回执目录、工单编号与源码摘要均按本次冻结。
