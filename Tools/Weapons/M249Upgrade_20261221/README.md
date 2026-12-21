# M249 SAW 写实哑光材质、原厂机械瞄具与拉机柄联动作业升级（M249Upgrade_20261221）

## 1. 目标与核心变更
1. **4K 哑光写实表面与低饱和低对比校准（对标 PKM `PKMUpgrade_20261221`）**
   - 彻底消除旧版高反光水亮镜面黑与过饱和细节；融合未压缩 4K 原贴图 + Cycles OPTIX 4K 曲率/缝隙 AO（烘烤前移除加高导轨避免顶盖假影）与低饱和锰磷酸盐枪钢（`Rgh≈0.55, Met≈0.76`）、哑光聚合物（`Rgh≈0.73, Met≈0.03`）及 USGI 军绿弹箱（`Rgh≈0.76`），剥离多余涂鸦。
   - 新建隔离 UE 包 `/Game/Weapons/M249Upgrade_20261221/`（6 贴图 + 5 自带 `WeaponWetness` 湿面材质：`Main`、`RearIron`、`BeltCase`、`BeltLink`、`BeltCopper`，全开启 `SKELETAL_MESH / STATIC_LIGHTING / ISM` 标记并登记 `DefaultGame.ini` AlwaysCook 与 `WeaponSurfaceStandard.h`）。
   - 同步脚架（`SM_M249_Bipod_{Base,LegA,LegB}`）、抛弃弹箱（`SM_DropMag_m249`）与 30/45 发侧匣（`MI_M249_SideMagazine{30,45}_29`）哑光观感，并统一 `ColdSteelWeaponIcons.cpp` M249 背包图标至标准长枪柔光（`7.5 / 2.0`）。
2. **原厂机械瞄具拆分、CNC 照门与 0.00 mm 共轴校准**
   - 删除原厂冗余内置倍镜死面（`12,014` 三角面：`M249_OpticalHousing` / `MagnifierGlass` / `MagnifierReticle`）。
   - 从 `M249_Factory_Cover` 按 3 组闭合拓扑精准拆分悬臂加高座至独立槽 **`M249_OpticRiser`**（`1,980` 面，绑定 `PKM_Cover`），完整保留下方平直 MIL-STD-1913 皮轨（`974` 面）。
   - 新增 FN M249 SAW / Mk46 CNC 护耳风偏/表尺照门槽 **`M249_Factory_RearIron`**（`2,482` 面，绑定 `PKM_Cover`），与原厂真实准星尖共轴（`42.90 cm` 瞄准基线，`0.000°` 俯仰偏差，1P ADS/弹道/3P 瞄准全链路接入 `M249WeaponAssets::IronRearSight/IronFrontSight`）。
   - 原厂状态显示 `M249_Factory_RearIron` 并隐藏 `M249_OpticRiser`；挂载任意外部瞄具（全息/全景红点/LPVO 等）时自动切换隐藏照门并显示 `M249_OpticRiser`，既有外置瞄具 `0.00 mm` 零漂移严丝合缝，且完整同步 3P `HiddenMaterials` 联机复制。
3. **拉机柄结构拆正与手部跟随往复**
   - 修正 `SK_M249_V7` 权重倒置缺陷：真实右侧镂空拉机柄（`M249_Factory_Tray`）由 `PKM_Tray` 改绑 `PKM_Charge`（100%），下侧冲压防尘盖（`M249_Factory_Handle`）由 `PKM_Charge` 改绑 `WPN_root`（100%），并补齐机匣内槽黑腔挡板防穿空。
   - 同步全部 `A_M249_MW19_*` 动画：`draw_first`（`-11.53 cm` 右手拉栓）、`reload_empty`（`-11.52 cm` 右手挂栓）、`reload_smag_empty`（`-11.46 cm` 左手拉栓，指尖贴合 `0.24 cm`）；`fire` / `fire_ads` / `sprint_loop` 锁定 `0.00 cm`（还原真铁 M249 非随动拉机柄）。

## 2. 脚本与资产索引
- **备份与一键回滚（F 盘）**：`F:\FPSGAMEData\ArtProduction\M249Upgrade_20261221\Backup_BeforeReplace\restore_legacy_m249.ps1`（SHA-256 清单含 13 份替换前旧 `.uasset` 与原图标）。
- **可编辑制作源（F 盘）**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\`（`M249_Master_R1.blend`、`SK_M249_V7_Upgraded.fbx`、`Textures\T_M249_26_*`）。
- **工具脚本（D 盘）**：
  - `backup_legacy_m249.ps1`：替换前无损备份与恢复脚本生成
  - `build_m249_upgrade_mesh.py`：Blender 5.1 拓扑拆分、CNC 照门建模、权重拆正与 FBX 导出
  - `bake_m249_4k_masks_and_reariron.py`：OPTIX 4K AO/曲率/区域 ID 烘烤与 2K 照门贴图烘烤
  - `compose_m249_4k_pbr.py`：PKM 同标低饱和哑光 4K PBR 合成与 DirectX 法线输出
  - `import_m249_upgrade.py` / `reimport_sk_m249_clean26.py` / `polish_belt_copper.py`：UE 5.8 无头导入、纯净 26 槽重导、4 级骨骼 LOD 与动作同步
  - `verify_live_ue_m249_d3d12.py`：冷启资源断言与 UE 5.8 D3D12 实机光效/ADS/拉机柄拍图
  - `compose_m249_delivery_plates.py`：3 张交付对照审图拼版
- **验收图板（F 盘）**：`F:\FPSGAMEData\ArtReviews\Weapons\M249Upgrade_20261221\`
