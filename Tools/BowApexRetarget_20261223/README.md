# 三弓统一 Apex Bocek R6 动作复用与长弓重定向管线（`BowApexRetarget_20261223`）

将已定稿的边境复合弓 27 条 60Hz 动作（含重定标拉弓曲线、9 条动态 ADS 与 V11d 原创快速近战斜下挥砍）复用并精确重定向至：
- **猎手长弓（`bow_dark`，141.8 cm 反曲弓）** → `/Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_*`（27 条）
- **高地长弓（`bow_woodsteel`，180.0 cm 长弓）** → `/Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_*`（27 条）

三把弓共用同一套 93 骨裸臂视模 `/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny`（Jason 与 Kaitlin 服装绑定零重复），各自保留原装弓体/改造部件/11 骨弯臂物理与原生木弓拉放音效，旧包 `/Game/Weapons/DarkBow20260925/` 与 `/Game/Weapons/WoodSteelLongbow20261026/` 零改动（NPC 与旧审计不受影响）。

## 管线脚本

| 脚本 | 职责 |
|---|---|
| `retarget_longbows.py` | 按每把弓真实握把中心（`bow_dark +1.311 cm` / `bow_woodsteel +1.337 cm` 沿弓局部 `+X` 贴掌零滑移）、真实弦挂点与拉距（`bow_dark` `-24.08→-52.58 cm, Z=1.5`；`bow_woodsteel` `-17.37→-52.58 cm, Z=9.33` + 左手 2-Bone IK 微收回 `4.5 cm` 防止浅弓档锁肘）、锁骨自然前伸 + 右臂解析 2-Bone IK + Manny `ArmHinge55` 双扭骨 + 15 cm 左肩防露边，导出 54 条 60Hz 轨迹与 `Work/BowApexRetarget_20261223/retarget_manifest.json` |
| `import_longbows_to_ue.py` | UE 5.8 无头批量导入 54 条 60Hz `AnimSequence`（共用 `SK_FrontierBow_Apex_Manny_Skeleton` + `BC_M4Viewmodel`），全量回读门禁（`rot ≤ 0.35°, pos ≤ 0.05 m`），写出回执至 `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BowApexRetarget_20261223\ue_import_receipt.json` |
| `verify_all_three_bows.py` | 冷启动 `-NullRHI` 全量验证三把弓全部 81 条动画、共享视模骨架、全部音效、`bows.json` 与 `modular_outfits.json`，写出 `Work/BowApexRetarget_20261223/all_three_bows_verify.json` |

## 正式产出与回滚

- **UE 正式资产**：
  - `/Game/Weapons/BowApexRetarget_20261223/Dark/`（`A_DarkApex_*` × 27）
  - `/Game/Weapons/BowApexRetarget_20261223/WoodSteel/`（`A_WoodSteelApex_*` × 27）
- **外置回执**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BowApexRetarget_20261223\ue_import_receipt.json`
- **回滚备份**：`Work/BowApexRetarget_20261223/bows.before_all_apex.json`（恢复该文件即可将 `bow_dark` / `bow_woodsteel` 一键退回旧 `SK_Bow_BareArmsV7` 动作）。
