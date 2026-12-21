# QJB-201（`ue_lmg201`）4K PBR 材质、CNC 几何与全 4 LOD 升级（`LMG201Upgrade_20261221`）

## 正式产出与目录分配（遵循 D:/F: 双盘存储边界）

- **UE 隔离材质与 4K 纹理包（`DefaultGame.ini` 已加 `+DirectoriesToAlwaysCook`）**：`/Game/Weapons/LMG201Upgrade_20261221/{Textures,Materials}`
  - 12 张 4K PBR 贴图（`Body` / `Furniture` / `ClothBox` / `Aux` × `BaseColor / NormalDX / ORM`）
  - 7 个原生 `WeaponWetness` 自润湿 SM6 材质（已注册至 `WeaponSurfaceStandard.h`）
- **正式替换网格（全 4 级 LOD，零漂移兼容全部骨骼、动画、弹链物理与改造件）**：
  - `/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10`：**`94 → 16` 材质槽（`-83%`）**，`491,267 → 369,103` 三角面（`-24.9%`），`593,694 → 219,611` 蒙皮顶点（`-63.0%`），`4 LOD`，保持 `/Game/Weapons/LMG201/BeltFeed08/SK_LMG201_FeedSkeleton` 100% 原骨架与全部 20 条 AnimSequence 预览绑定
  - 6 个独立辅件全部从 `1 LOD → 4 LOD`（统一 `1` 槽 `M_LMG201_26_Aux`）：`SM_LMG201_FrontSight`（重塑带护耳折叠前准星，准星尖端同轴锁死 `Z=5.00 cm`）、`SM_LMG201_RearSight`（重塑折叠觇孔照门 + 右侧滚花风偏鼓，觇孔中心同轴锁死 `Z=2.93 cm`）、`SM_LMG201_BipodBase`、`SM_LMG201_BipodLegA`、`SM_LMG201_BipodLegB`、`SM_LMG201_LargeDrum`
- **官方库存图标**：`Content/ColdSteelData/Icons/ue_lmg201.png`
- **外置制作源与可编辑母本（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201Upgrade_20261221/`（含 `LMG201_Master_R1.blend`、`LMG201_AuxParts_R1.blend`、`SK_LMG201_Cover10_Upgraded.fbx`、`AuxFBX/*.fbx`、`Textures/*.png`）
- **历史原资产 SHA-256 备份与一键恢复脚本**：`F:/FPSGAMEData/ArtProduction/LMG201Upgrade_20261221/Backup_BeforeReplace/`（`backup_manifest.json` + `restore_legacy_lmg201.ps1`）
- **审查与实机对比图**：`F:/FPSGAMEData/ArtReviews/Weapons/LMG201Upgrade_20261221/`

## 工具链脚本

1. `build_lmg201_aux_parts.py`：Blender 5.1 精修 6 辅件 + 共享 4K Aux Atlas UV0 + 全三角化 MikkTSpace 导出
2. `build_lmg201_master.py`：基于实机 `GeometryScript` 导出重建精准外法线与 100% 原始蒙皮权重，94→16 槽位收敛、重塑 20 式折叠伸缩托/CNC 销钉/快慢机/同轴滚花导气钮/凹槽枪管/优化软布弹袋并展开无重叠 4K UV0（含左右机匣矢量刻字专用正投影区）
3. `bake_lmg201_4k_masks.py`：RTX 3080 Ti OPTIX GPU 烘焙 4 套 4K AO/曲率/区域 ID/世界坐标及 79K→18K 软布高模法线
4. `compose_lmg201_4k_pbr.py`：PKM/M249 对齐低饱和军用哑光 4K PBR 合成 + `industrial_font.py` 工业刻字（`QJB-201 / 5.8X42MM / SN 201-0482 / 0-2`）+ 4K 逐像素 1000D 考杜拉织带双行缝线与金属拉链 + 40 发弹匣分段烟熏黄铜余弹观察窗
5. `render_lmg201_pbr_qa.py`：Blender Cycles 6 视角 + 右侧弹鼓微距实拍质检
6. `backup_legacy_lmg201.ps1` / `import_lmg201_upgrade.py` / `compose_lmg201_delivery_plates.py`：无损 SHA-256 备份、UE 5.8 无头导入与 D3D12 实机交付拼图
