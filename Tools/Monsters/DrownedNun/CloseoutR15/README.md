# 溺亡修女和枯枝兜帽 · R15 收尾

[项目索引](../../../../Docs/Production/README.md) · [工程存储规则 4.1](../../../../WORKFLOW.md#41-存储分配与文件操作边界) · [版本、证据和恢复](../../../../SourceAssets/DrownedNun/Closeout_R15.md)

- 原快照脚本已入补充归档，历史批次仅用于恢复。沿用工程根目录与 F 盘 ArtProduction/DrownedNun/20261222-CloseoutR15。不要重新覆盖已有恢复批次。
- [构建和读回](run.ps1) 的 Build 阶段仅构建 FPSGAMEEditor。Read 和 Published 通过资产库重新读取角色两目录，检查包、网格、动作、贴图、音频和材质。批次仅在用户要求排查时运行。
- [独立宿主](private.ps1) 固定已编译模块并复制两只怪物的实际包，其他目录通过目录联接读取。不得把依赖联接当作可清理副本。仅在新的审计批次使用 [private_assets.ps1](private_assets.ps1) 执行 Fit 与 Final，读取 [LOD 配方](lod.py)。[发布](publish.ps1) 仅涉及两份 LOD 设置、两只角色及水弹。已有文件必须与保存前散列一致，正式包实际落在 F 盘。退出异常时必须重新启动独立进程检查结果并保留异常日志。
- [资产预算](inventory.py) 接收 DN_ART 指向 R12 制作源，从 DNW2 帧头直接取出最大几何量。[正式包校对](compare.py) 与预算工具均由 DN_LOG 指向本批回执目录。
- [联机运行器](wire.ps1) 需要私有宿主时以 HostReceipt 传入 peer.json。改动后由 [模块同步](sync_module.ps1) 设置当前模块版本。-Nun 选择修女，默认枯枝兜帽。-Lag 为监听服务器和远端各注入 60 ms 延迟和 3% 丢包，并在远端引入 3 秒校时偏差。-Dedicated 选择专用服，默认不注入弱网。独立 UserDir、档案、回环 UDP、Entry、NullRHI、禁声音。主客进程以同一模块启动，脚本只回收本次启动且按路径确认归属的进程。
- [R6 统计](summarize_briar_r6.py) 使用当前剪切帧，按动画骨点测合剪时刻。五连和重新相关性场景对目标施加仅在试验中有效的击退豁免，其余场景保留正常推移。[修女统计](summarize_nun.py) 同时使用血量变化和服务器确认伤害。水盾用已接受射击输入触发，分别调用实时射线与服务器回溯，未模拟真实装备扣弹。试验入口仅限带 BriarWire 且带 NunWire 的开发版命令行。
