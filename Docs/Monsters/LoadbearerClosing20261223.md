# 负碑刑徒 V47 · 震碑护体与收尾审计

2026-12-23，承接追击与体型改版。最终运行清单见[定稿发布说明](../Publication/LoadbearerFinal20261223/README.md)。范围为负碑刑徒的两阶段、双持、移动与跳劈、投斧、独立链碑、连段、十连拍、破碑、受击、布料、死亡、状态/音效/表现复制，以及同目录所有保存包。

## 震碑护体

- 从服务器成功生成可攻击石碑开始，到震碑动作 12.6 秒时结束。窗口包含 2.6 秒起手和 10 秒连拍，最后 1.4 秒收势按正常伤害处理。取消、破碑、死亡、退场提前解除。沿用开发面板一击必杀。
- 怪物本体受防御结算后的伤害乘 0.5，石碑独立血量照常减少。免疫眩晕、冻结、石化、束缚、牵引、强制击退和弹反。仍能掉血、削韧及受到普通减速，破韧也不会提前打断拍碑。变身阶段仍是原有全状态免疫。击碎石碑保留 3 秒专属硬直后退。
- [状态与石碑](../../Source/FPSGAME/Monsters/LoadbearerResonator.cpp) · [伤害和动作时钟](../../Source/FPSGAME/Monsters/LoadbearerLord.cpp) · [状态目录](../../Content/ColdSteelData/status_effects.json) · [牵引入口](../../Source/FPSGAME/Monsters/MonsterFormationPull.cpp)

## 联机与缺陷修复

- 本体和石碑分别由服务器结算，正式状态条目为 `loadbearerStoneGuard`。状态开始与结束主动发布；各端按复制动作和服务器期限恢复控制标签。仅移除自己新加的标签，不依赖石碑引用先解析。旧石碑引用替换时立即关掉旧碰撞，避免旧目标继续挡住射线。延迟伤害还要通过当前石碑身份、序号、生命和窗口判定。
- 修复投斧离手后怪物被击杀仍能造成落地伤害的问题。保留斧头落地表现。处理破韧后群体牵引绕开免控的入口。保留现有首击与回击独立接触记录、冲击波单圈去重、独立刚体服务器模拟和远端插值。
- 服务端保留攻击需要的骨骼、动画、石碑和查询碰撞。对无本地显示的专用服隔离装饰握把、链环、斧头、音效、火星、波壳、布料与局部灯光。移动件关闭不必要的光追、距离场与贴花接收，握把和链节使用 50 米剔除距离，波光关闭阴影及体积雾散射，45 米内渐隐。未改变伤害主体的网络相关距离。
- [专项检查源码](../../Source/FPSGAME/Development/LoadbearerAIAuditCommandlet.cpp) · [41 项结果](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Closing-V47/Receipts/guard-results.txt) · [原始日志](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Closing-V47/Receipts/guard-20261223-010056.log)。临时场景 41 项通过，0 失败。原始伤害 24，经防御后 12，护体时 6；石碑 80 点攻击仍扣 80。两圈 SAN 100 → 95 → 90，同一圈重复采样未重复扣除。130 个表现预载路径、46 个服务端路径，缺失 0。检查含客户端角色切换、复制状态回调、迟到石碑、权限拒绝和清理。5 条 UE Python 建模服务命名警告位于本次修改范围外。
- 未启动交互游戏或 PIE，未做真实多进程网络丢包、地图长时间追击和 GPU 帧时间测试。上述检查使用无界面世界与模拟角色，不能证明网络传输质量或具体帧率。

## 实际包回读和渲染处理

[退役前回读的 245 个包](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Closing-V47/Receipts/Published.json) 全部读取成功，含历史版本。128 个动画使用同一骨架，72 个音效均为 FORCE_INLINE，已绑定距离衰减与并发设置。6 张贴图均允许流送。保留巨型角色的 4K 基色/法线，身体 ORM 和武器贴图上限为 2K。衣摆模拟仅在近处、可见且最高细节时参与，客户端远距保留动画更新率优化。

| 模型 | 方案 | 各档三角面数 |
|---|---|---|
| 负碑原始体 / 披布体 | 骨骼 4 LOD，非 Nanite | 96,410 / 50,132 / 23,138 / 9,640 |
| 卸碑原始体 / 现役布料体 | 骨骼 4 LOD，非 Nanite | 87,662 / 45,584 / 21,038 / 8,766 |
| 双环石碑 | Nanite 及 3 档回退 | 13,919 / 6,682 / 2,922 |
| 旧版石碑 | Nanite 及 3 档回退 | 12,747 / 6,118 / 2,676 |
| 双刃斧 | 动态 3 LOD | 10,000 / 5,000 / 2,200 |
| 现役握把 | 动态 3 LOD | 9,800 / 4,704 / 2,058 |
| 现役链环 | 实例化 3 LOD | 912 / 484 / 256 |
| 旧握把 / 旧链环 | 动态 3 LOD | 1,752 / 928 / 490 和 288 / 152 / 80 |

- 四个骨骼体均为 63 骨，每个 LOD 保留 30 根带权手指骨。原始负碑模型导入高度 460 厘米，1.25 倍缩放约 575 厘米。两版石碑保留 4 个简单凸包、挂点和显式切线。表中 Nanite 行记录回退网格面数，不代表实际相机下的 Nanite 渲染面数。
- 原 M_Loadbearer 未保存 Nanite 和实例化所需的材质标记，现已补齐。握把为小型动态附件，改为常规 3 级 LOD。斧头带动态尾链材质，服装与手指依赖骨骼变形，均保留传统 LOD。同步修改了 [主导入](../../Tools/Monsters/Loadbearer/engine.py)、[握把](../../Tools/Monsters/Loadbearer/RightCast/author_cast.py)、[旧版石碑](../../Tools/Monsters/Loadbearer/Unbound/author_unbound.py) 的重建设置。

## 交付与恢复

- [正式目录](../../Content/Monsters/Loadbearer) · [脚本](../../Tools/Monsters/Loadbearer/Closing) · [6 个正式修改包及前后哈希](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Closing-V47/Receipts/mesh-release.json) · [构建回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Closing-V47/Receipts/build-20261223-004951.log) · [模块记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Closing-V47/Receipts/module.json)。构建返回成功，最后一次 UBT 报告目标最新，未重复链接。现有编辑器无 PIE、相关包无未保存改动时通过互斥桥保存单独六包。清单由正式磁盘回读重建，未重复保存资产。
- [恢复批次](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261223-Loadbearer-Closing-V47) 保留 Before、After 和正式回执。上表包含清理前使用的旧版对照。退役后保留 155 个包，仅双环石碑使用 Nanite。独立宿主与旧包的恢复路径见[定稿发布说明](../Publication/LoadbearerFinal20261223/README.md)。
