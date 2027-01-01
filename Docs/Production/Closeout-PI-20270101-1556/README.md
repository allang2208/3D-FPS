# 武器与怪物开发收尾记录

2027-01-01，批次 `Closeout-PI-20270101-1556`。按本次指定的规则移交同盘 trash，等待用户手动清空。未将这批废案送到 NAS，移动时实际释放 0 字节。

## 在用版本和恢复入口

- 观者保留[贴地波纹](../../Monsters/watcher-ground-rootseer-v11-20261230.md)。树精保留 [V10 动作及腰藤](../../Monsters/rootseer-v10-motion-20261230.md)、[死亡木块](../../Monsters/rootseer-timber-fall-20261230.md)和[紫雾](../../Monsters/rootseer-violet-mist-20261230.md)。正式制作索引 `MO-ROOTSEER-LORD-R01` 第 2 版可取回 73 个在用包。V11 至 V13 的 9 个停用包已移交，正式入口重新提取一致。台账编号 `MO-ROOTSEER-V10-R02`。
- M4 保留原有战术手套、黑色皮革手套、V10 裸手和原有握枪动作。试点仅作技术储备。保留改动前后边界和最终结论。
- 武器按[沙鹰标准动作](../DesertEagle-B02-20270101/README.md)和[手枪复核](../PistolCoverage-20270101.md)的有效回执执行。历史试验不能当作新模块结果。保留唯一正式 Excel、最终证据和必要跨枪输入。PKM 由独立任务处理。

## 同卷移交

本机证据目录以本页所在目录为准。`Rootseer.json` 记录树精停用资产及制作副本，`Sessions.json` 记录手枪、手套等工作文件，`Ledger.json` 记录表格候选和预览，`Ledger-receipts.json` 保留台账发布依据。按清单内来源和去向逐项核对文件标识、字节数与 SHA-256。恢复前先核对现役版本，避免整目录回填旧版。工作表、文件清单及二进制均由本机维护。

日常操作见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)，仓库交付范围见[发布说明](../../Publication/CloseoutPI20270101/README.md)。本次收尾未发起新的 UE 实机、联机或打包测试。
