# 双持手枪装备及动作检查 · 2026-12-18

1. 从[制作目录与功能索引](../../Docs/Production/README.md)进入本功能，按[存储规则 4.1](../../WORKFLOW.md#41-存储分配与文件操作边界)放置制作源和正式资源。
2. 工作目录为 `Work/PistolPairAudit_20261218`，恢复版本为 [PistolPairAudit_20261218](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolPairAudit_20261218/)。[工作区报告](../../Work/PistolPairAudit_20261218/report.md) 列出已执行的组合与手别。旧的 G18 R2 及 R3 资源保留。
3. 范围为 `ue_m1911`、`ue_pit_viper2011`、`ue_desert_eagle` 和 `ue_g18`。按物品实例判定左右手，覆盖同型号与混搭的 16 种有序组合。6 配 8、9 配 11 两组均参与抽样。未给转轮手枪或其他武器增加双持检视权限。

## 发现与处理

- 普通和空仓拔枪均已有对应资源。原有测试在装备更新后立即清空动作，不能据此证明拔枪实际播放。新入口按正常装备流程创建角色和物品，读取两只手的真实动作、时间、权重与骨骼位移。左手沿用七个 60 Hz 源帧的延迟。第三人称分别发布左右手装备状态与进度。
- 四种双持枪的收枪素材原本没有接到滚轮。新增双手空闲时的短收枪，基准 0.18 秒，按装备倍率限制在 0.11 至 0.26 秒。实际切组沿用原有角色与库存请求。提交前主副手开火或主动换弹可打断。正在换弹、交战、战术冲刺或使用投掷物时优先保留原有切组处理。服务端回执未到时不重复提交。
- G18 双持原快速近战的枪根跟随手腕，丢失了相对转动。按 [R3](../PistolFamily_20261217/README.md) 主攻侧的原始相对旋转和释放曲线映射到 [R2](../G18X13_Game_R2_20261218/README.md) 的扳机护圈和手掌。原厂、带瞄具、长枪口件分别适配，保留 120 Hz 节奏、另一手避让及双手空仓变体。避让和近战首尾接回左右手自己的待机握点。G18 独立臂的拔枪和收枪使用 R2 握点并保留原枪身轨迹。
- 新包位于 `/Game/Weapons/G18/DualActions_20261218/{r,l}/Animations`，共 36 段。只替换独立臂的 equip、holster、yield 和 quickcombat 及相应变体。单持、弹鼓托握、射速、后坐力、弹药结算和双手同时换弹规则不变。
- 双持过渡按各手掌与枪的相对位置混合。末发接空仓换弹识别扩容匣和弹鼓，避免旧弹匣在打断时重新出现。没有枪械模型时延后绑定枪焰及抛壳特效，网格初始化后按每只手真实挂点建立。
- 左键和右键分别开火，双持没有另设双枪 ADS 状态。自然起跳和落地由 [PistolAirCarry](../PistolAirCarry_20261218/README.md) 中的共享惯性与每只手的权重驱动。原包没有独立双持表演，也没有 X13 的独立快慢机切换动画。

## 重建与检查

以工程根为工作目录。使用 Python 3.11 运行 `inventory.py` 和 `fit.py`，Blender 5.1 后台运行 `export.py`。用 `stage.ps1` 在隔离工程中按现用 G18 双持左右骨架导入，`publish.ps1` 通过互斥锁仅添加新包。源码清单见 `runtime_files.txt`，合并时保留同期其他改动，不能将历史快照整文件覆盖生产代码。

按 `when_free.ps1` 等待构建 FPSGAMEEditor。检查由用户明确要求时才运行。使用 `play.ps1 -Revision final` 调用 `-run=ShotgunAttachmentAudit -PistolBody -PairPlayback -PairStow`，随后运行 `summary.py final`。已打开工程时可通过 `objects.ps1` 编译目标文件、`snapshot.ps1` 单独链接副本及 `play.ps1 -Revision final -Snapshot` 做只读检查，副本的链接不能替代正式 DLL。所有样本使用临时审计角色和受控时钟，不操作日常存档。未在联网对局中验收，不以无界面骨架检查代替玩家对画面和听感的判断。
