# 边境复合弓 Apex Bocek R6 游戏实机接入工具（`FrontierBow_Apex_Game_20261222`）

将已审批的离线 R1 动作（`FrontierBow_ApexBocek_20261222`，含剔除箭袋后的 11.00s `inspect`）转换为隔离正式 UE 5.8 资产包 `/Game/Weapons/FrontierBow_Apex_20261222/` 并接入 `bow_frontier_compound` 运行时、联机/专服与服装系统。

## 管线脚本

| 脚本 | 职责 |
|---|---|
| `probe_source_rigs.py` | 探测 `SK_M4_BareArmsV7`（91 根非 WPN Manny 骨骼）与 `SK_Bow_BareArmsV7` 骨架基线，导出 `Work/FrontierBow_Apex_Game_20261222/source_rigs_probe.json` |
| `build_frontier_bow_manny_mesh.py` | Blender 5.1 生成 93 骨裸臂视模 `SK_FrontierBow_Apex_Manny.{blend,fbx}`（91 根 M4 Manny 臂骨 + `bow_grip` 挂 `hand_l` + `bow_nock` 挂 `hand_r`，3 裸肤槽 + 4 套 `CanonicalUV123`） |
| `import_frontier_bow_manny_mesh.py` | UE 5.8 无头导入 `SK_FrontierBow_Apex_Manny`，绑定 `MI_BareSkinV9`、构建 4 级 Non-Nanite LOD（`DA_FactoryWeapon_LOD`），校验与 `SK_M4_FittedSleevesV1` / `SK_M4_FittedFieldGlovesV1` / `SK_KaitlinView_M4` 的 LeaderPose 同构性 |
| `register_modular_outfit.py` | 备份并向 `Content/ColdSteelData/modular_outfits.json` 的 Jason 主表与 `body_variants["kaitlin"]` 注册 `SK_FrontierBow_Apex_Manny`（`rig_profile: "M4"`） |
| `extract_audio.py` | 从离线审片母带音频与原包生成 8 条 48kHz 16-bit PCM WAV（`Draw / Release / Nock / TakeArrow / EquipFirst / Equip / Inspect / Melee`） |
| `author_quick_melee_slash.py` | 原创 V11d 边境复合弓快速近战斜下挥砍解算（38 帧 / `0.6167 s` @ 60Hz，锁肩 `≤8.14 cm`、贴身收肘支点、纯 1-DOF 肘铰链爆甩、9 帧 100% 离屏与零晃动直抬回正），输出 `Work/FrontierBow_Apex_Game_20261222/QuickMeleeSlash/quick_melee_slash.npz` 与 `audit.json` |
| `render_quick_melee_gif.py` / `encode_quick_melee_gif.py` | Blender 5.1 离线 1P 渲染与 `1.0x`/`0.4x` 审片 GIF + 8 宫格 QA 图生成 |
| `convert_tracks.py` | 将 27 条 60Hz V9 动作（含重定标去死尾的 `Draw`/`AdsDraw`、9 条 Bocek 原生 ADS 与 V11d 原创 `QuickCombat`）通过解析 `R_CONV_T` + Manny `ArmHinge55` 双扭骨 + 112° 底边肩部防露边 + 相机对齐 `bow_grip`/`bow_nock` 导出为 UE 轨迹，并生成 `FrontierBowApexAssets.h`（含 `DrawAudioRefSeconds` 限幅调速与 `QuickCombat` 1:1 节拍常量）与 `FrontierBowApexCamera.inl` |
| `import_to_ue.py` | UE 5.8 无头导入 27 条 60Hz `AnimSequence`（`BC_M4Viewmodel`，支持 `FRONTIER_APEX_ONLY_ROLES=QuickCombat` 单条热导）与 8 条 `FORCE_INLINE` `SoundWave`，写出回读回执 `Game_R1/ue_import_receipt.json` |
| `build_frontier_iron_sight.py` | Blender 5.1 生成 Bocek 风格 1× 侧装开放式机械环瞄 `SM_Frontier_ApexIronSight.{blend,fbx}`（宽口径 `4.44 cm` 八角护环 + 青/琥珀三针光纤瞄点 + 底部水平泡 + CNC 镂空侧臂，贴合全部 6 款弓架） |
| `import_iron_sight_ue.py` | UE 5.8 无头导入 `SM_Frontier_ApexIronSight`（3 级 Non-Nanite LOD、零碰撞）与 4 套材质至 `/Game/Weapons/FrontierBow_Apex_20261222/Sight/` |
| `verify_ue_assets.py` | 冷启动 `-NullRHI` 全量加载校验 1 个骨架网格 + 1 个开放机械瞄具 + 27 条动画 + 8 条音频 + `bows.json` + `modular_outfits.json` |

## 正式产出与回滚

- **UE 正式资产**：`/Game/Weapons/FrontierBow_Apex_20261222/`（`SK_FrontierBow_Apex_Manny`、`Sight/SM_Frontier_ApexIronSight` + 4 材质、`Animations/A_FrontierApex_*` × 27、`Audio/S_FrontierApex_*` × 8）
- **外置制作源**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\FrontierBow_ApexBocek_20261222\Game_R1\`
- **回滚备份**：
  - `Work/FrontierBow_Apex_Game_20261222/bows.before_apex.json`
  - `Work/FrontierBow_Apex_Game_20261222/bow-gunsmith.before_iron_sight.json`
  - `Work/FrontierBow_Apex_Game_20261222/modular_outfits.before_frontier_bow.json`
  - 原 `/Game/Weapons/DarkBow20260925/`、`/Game/Weapons/FrontierCompoundBow/RigContactR2/`、`bow_dark`、`bow_woodsteel` 零改动。
