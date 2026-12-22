# M870 Tactical MW19 Model 680 + 认可 M4 Manny 手臂切换（`ue_m870`）

- **目标资产包（隔离无损）**：`/Game/Weapons/M870_MW19_20261222/`（`64` 个 `.uasset`：103 骨 `SK_M870_MW19_Manny` + `SK_M870_MW19_Manny_Skeleton`〔4 级 Non-Nanite LOD，`DA_FactoryWeapon_LOD`〕+ 27 条 60Hz `AnimSequence` + 4 套锚定 `WPN_bolt` 前握把参考姿态 `angled/vertical/canted/prism` + 31 条 48kHz PCM `FORCE_INLINE` 机械 Foley `SoundWave`）。
- **可编辑正式制作源（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/MannyRig/SK_M870_MW19_Manny.{blend,fbx}`。
- **回滚保留（原封不动）**：`/Game/Weapons/M870/Tactical20261015/`（含旧 68 骨 `SK_M870_V7`）、`/Game/Weapons/M870/Speedloader20261016/` 及 `Work/M870_MW19_Game_20261222/MannyBuild/modular_outfits.before_manny.json`。
- **实拍验收目录**：`F:/FPSGAMEData/ArtReviews/Weapons/M870_MW19_20261222/Game_R5_MannyRig/`（含 `M870_Manny_SprintAndForegrips_D3D12.png`、`M870_Manny_IdleGrips_Speedloader_Outfits_D3D12.png`）。

## 脚本清单

- `build_m870_manny_mesh.py` / `import_m870_manny_mesh.py`：Blender 5.1 无损拼装 `M4_BareArmsV7` 103 骨 `55.02 cm` 认可手臂 + `SK_M870_V7` 枪身/4 材质槽，后台导入 `SK_M870_MW19_Manny` 并生成 4 级 Non-Nanite LOD。
- `solve_all4_m870_grips_manny.py`：在 `M4_BareArmsV7` 左手实模上按认可方案（`HRX-8M` `Route0` 四指穿环 + `VGR-90S/SVF-4K` / `KAG-45M` / `PRX-7H`）求解 4 套前握把参考姿态。
- `register_modular_outfit.py`：在 `Content/ColdSteelData/modular_outfits.json` 为男女体型（`jason` + `kaitlin`）登记 `SK_M870_MW19_Manny`（`rig_profile="M4"`，全 26/26 件衣物手套无缝共用）。
- `extract_audio.py`：从本地 GMA `3258297368` 提取 31 条 MW19 Model 680 / MW Base 近战 48kHz WAV 并生成 `Source/FPSGAME/Weapons/M870MW19Assets.h`。
- `convert_tracks.py`：103 骨解析 V9→Manny 重定向（54 骨 `0.00009 cm / 0.0006°`）、Manny `ArmHinge55` 扭转分配、R5 同轴快装器、4 套前握把参考姿态及 `FGripPoseLayer` Manny 全量回归。
- `import_to_ue.py` / `verify_ue_assets.py`：UE 5.8 无头批量导入（`BC_M4Viewmodel`）与冷启回读审计。
- `render_d3d12_manny_verify.py`：UE 5.8 D3D12 SM6 棚拍实机验收（裸手、四握把待机/奔跑、R5 快装器同轴 `SK_Super90_LoaderProps` 及 M4 长袖+手套+全配件实装）。
