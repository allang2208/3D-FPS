# Pit Viper 接匣与暗影重装战术手套视角切换

1. 从[制作目录与功能索引](../../Docs/Production/README.md)的弹匣、Pit Viper、暗影套装或第三人称手套条目进入，按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)维护文件。工作区为 `Work/ViperAndGloves_20261219`，[恢复版 ViperAndGloves_20261219](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperAndGloves_20261219/)含 Before、Release、Recipe 与 Receipts。恢复时按 changes.diff 合入相关段落，保留并行修改。

## 换弹

- 单持 Viper 使用原有的双手换弹轨迹。旧逻辑在动画已经把弹匣带出握把的同时还生成了物理落匣。现在第一人称的通用掉落配置对 Viper 双手动作不生成额外物体，覆盖右手主握与镜像左手主握、普通与空仓、原厂与扩容弹匣。第三人称同类动作不再登记落匣事件。
- 双持及没有接匣手的独立手臂保留原有掉落。没有改变动画、备弹、入匣和复进结算，也没有修改其他枪的掉落配置。

## 身体显示

- 使用男性 Jason、`ue_pit_viper2011`、`ue_heavy_tactical_gloves`，分别带和不带暗影背心。旧逻辑在切回第一人称的当帧仍显示第三人称手套和衣物。修正世界身体可见性更新顺序，在拥有者可见标记变化时立即同步模块化衣物及阴影 LOD。本人下视身体只展示躯干和下身相关分区，按实际槽名排除 DefaultSleeves、SkinArms、SkinHands，也不把本来就隐藏的身体驱动槽恢复到画面里。
- [视角切换前后记录](../../Work/ViperAndGloves_20261219/visibility.json)包含两个穿搭各 5 个状态。第一人称、切回第一人称时，世界手套不对本人显示，第一人称手套显示。进入第三人称、稳定后、再次切入第三人称时则相反。第三人称手套 LOD0 的 7 个分区均打开。网格和材质原件没有改动。
- [UE 后台报告](../../Work/ViperAndGloves_20261219/after/audit_report.json)与[构建记录](../../Work/ViperAndGloves_20261219/build_receipt.json)。检查使用无界面命令行、隔离诊断档及组件/蒙皮数据。没有实机画面验收或多人运行，掉匣依据为动作轨道和生成路径排查。

## 复现

snapshot.py 与 stage.ps1 在独立 UE 工程读取手套、皮肤等副本。正式工程空闲时使用 when_free.ps1 构建 FPSGAMEEditor。仅需按相同问题复查时，以 hands.ps1 -Pass after 调用 ShotgunAttachmentAudit 的 ThirdPersonIdleAndGloves、ViperHands、Body=jason、Mode=gloves 选项，再以 report.py 对照已有 before 记录。
