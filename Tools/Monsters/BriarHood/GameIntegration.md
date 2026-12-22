# 枯枝兜帽 · 游戏接入

[源与正式版本](../../../SourceAssets/BriarHood/README.md) · [联机](NetworkAudit.md) · [存储规则](../../../WORKFLOW.md#41-存储分配与文件操作边界)

R6 的当前入口为 [combat_r6.py](combat_r6.py)、[beats_r6.py](beats_r6.py)、[export_combat_r6.py](export_combat_r6.py)。该版本保留先前的手腕、辅助骨、击倒单手松剪、起身回握和原冲刺曲线。源数据按 R1/Inputs、R4 与 R5 的动作数组及 R6 最终动作组合。全量导入走 [import_game.py](import_game.py)，使用 R6/Export 和 Game_R5 的纹理及声音。若仅替换普剪和五连，使用 [import_r6_attacks.py](import_r6_attacks.py)。旧导入记录中的 R5 FBX 已归档，需要完整复原旧版时按清单选择恢复。

重建时分别处理已认可的蒙皮、材质、物理与 LOD。未经明确发布不覆写正式包。离线导出与 UE 生成器各自的输出目录分开。F6 注册、AI 战斗和流血结算保持原生入口。
