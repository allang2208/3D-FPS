# Dan-Wesson 715 单持 R2 动作接入 · Game R1

[动作母版与机位](../R2/README.md) · [单颗入弹 WAV](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/GameR1/Audio/S_DW715_SingleSeat.wav) · [UE 导入回执](F:/FPSGAMEData/ArtProduction/DW715_Basilisk_20261219/GameR1/ue_import.json) · [恢复目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/GameR1/)

## 使用范围

使用本机 GMod Workshop 3529260905 的 mg_iw9_swhiskey 动作和专属机械声。FPSGAME 中的目标定义为 ue_dan_wesson715。只替换 715 现有单持第一人称的指定动作。保留原厂 Chrome 网格和它绑定的 Integrated 骨架，保留瞄具、配件、弹数可见性、既有开火声、装填和检视动作。双持和独立副手保留原动作，715 的逐发入弹声也供按手装填路线使用。RSh-12 不选用这批动作与声音。

| 入口 | R2 来源 | 行为 |
|---|---|---|
| 首次装备 | draw_first | 按武器实例区分，抬枪和合轮声分开，合轮为 13/30 秒 |
| 再次拔枪 | draw | 重用现有装备速度和动作加速倍率 |
| 滚轮切换 | holster | 收枪后提交原有武器组切换，客户端等装备回执。背包直接换装和高优先级打断沿用原流程 |
| 击锤预备 | charge_hip、charge_ads | 源为 5/60 秒，按 SWEP.Trigger.Time 在 80 毫秒触发，腰射与机瞄根据当前瞄准权重混合。短按完成一次，优先级取消或旧实例失效时丢弃待击发。扣弹、联网、开火声和弹道仍走 FireShot。原开火段保留后坐和击锤落下，避免再次分度 |
| 快速近战 | melee_miss_01 至 03、melee_hit_01 至 03 | 已接受的动作按序轮换。使用 8/30 秒的接触采样，命中切同组收势，挥空保持原片段。保留原有游戏近战反馈和伤害结算 |

11 个动作按 180 Hz 绑定给现役骨架。同名食指形态权重保存在序列曲线里，实际形变取决于现役手模是否有对应形态目标。本次不覆盖角色皮肤和原手模，未导入审片混音，未移植 GMod 装填或检视动作。

## 单颗入弹

源取自 reload_1 的模型 5004 事件 p26_pi_swhiskey_reload_1_bulletin。以原包独立 OGG 中 0.468–0.748 秒的最终入位段制成 48 kHz、24-bit WAV，保留约 5 毫秒起音。去掉前面的拿取声，避免每发重复播整段装填。记录见 [source.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/GameR1/Audio/source.json)。

沿用 SingleSeatTime 和变速映射。按源时钟，非空仓首发为 1.24 秒，空仓为 2.14 秒，后续每发间隔 1.10 秒。只替换入位事件声音。实际干扣扳机、开轮、退壳、合轮与快速装填器使用原资源。

## 文件与重建

- 工程入口为 [动作](../../../Content/Weapons/DanWesson715/BasiliskR2/Animations/) 和 [声音](../../../Content/Weapons/DanWesson715/BasiliskR2/Audio/)。UE 包根为 /Game/Weapons/DanWesson715/BasiliskR2，物理位置为 F:/FPSGAMEData/Content/Weapons/DanWesson715/BasiliskR2。沿用原有 DanWesson715 烹饪目录。
- 工程脚本位于 Tools/DW715_Basilisk_20261219/GameR1，临时文件位于 Work/DW715_Basilisk_20261219/GameR1。独立命令行宿主和回执位于 F:/FPSGAMEData/ArtProduction/DW715_Basilisk_20261219/GameR1。外置制作源、前后代码快照与正式包副本位于 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/GameR1。NAS 待备份。
- 按原工作区配置 FPS_GMOD_PISTOLS 指向 3529260905/gmpublisher.gma，依次使用 prepare.py、stage.ps1 和 publish.py。只发布导入回执内的新增包。已有同名异版文件应另建版本目录。build.ps1 仅构建 FPSGAMEEditor，archive.py 记录版本与恢复入口。恢复时仅按本批变更合并，不要用整份历史源码覆盖并行修改。
- 未启动交互编辑器，未运行游戏或联机验收。编译结果和日志见 [构建回执](F:/FPSGAMEData/ArtProduction/DW715_Basilisk_20261219/GameR1/build_receipt.json)。
