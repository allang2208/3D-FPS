# 三弓原厂 1× 机械环瞄与全套图标统一交付管线（`BowFactorySights_20261223`）

为**猎手长弓（`bow_dark`）**与**高地长弓（`bow_woodsteel`）**制作出厂标配 1× 开放式机械环瞄（全面替代旧木环与裸弓沿箭瞄，1P ADS 视距与准星归中与边境复合弓 100% 对齐），并补齐全部三把弓的改造台卡片图标（`FramedBows`）与官方背包整弓图（`Icons/bow_*.png` + `.uasset`）。

## 正式产出

| 武器 | 正式资产路径 | 材质与贴图标准 | 几何与 LOD 门禁 | 瞄准锚点（UE cm）与 1P ADS 实测误差 |
| :--- | :--- | :--- | :--- | :--- |
| **猎手长弓** `bow_dark` | `/Game/Weapons/BowFactorySights_20261223/Dark/SM_DarkBow_HunterIronSight` | 3 槽：`M_DarkSight_Body`（2K Cycles 烘焙 `BaseColor/NormalDX/ORM`，深胡桃木/锤纹古铜/滚花黄铜/浸蜡麻绳）+ `PinMain`（暖琥珀主点）+ `PinSub`（两枚苍翠测距点） | `12,616` tris · Non-Nanite · 3 级 LOD（`100/48/20%`）· `NoCollision` · 4 款弓体贴合 `0.003 cm` | `(-3.5, -7.8, 16.5)` · 视距 `56 cm` · `FOV 0.84×`<br>实拍中心误差 **`[0.00, 0.00] px`** |
| **高地长弓** `bow_woodsteel` | `/Game/Weapons/BowFactorySights_20261223/WoodSteel/SM_WoodSteel_HighlandIronSight` | 4 槽：`M_WoodSteelSight_Body`（2K Cycles 烘焙 `BaseColor/NormalDX/ORM`，暗锻钢/拉丝银钢/滚花黄铜/胡桃木嵌片）+ `PinGreen`（翡翠绿主点）+ `PinAmber`（两枚远射琥珀点）+ `Level`（绿水平泡） | `7,212` tris · Non-Nanite · 3 级 LOD（`100/48/20%`）· `NoCollision` · 6 款弓体（含远峰/穿云）贴合 `0.031 cm` | `(-0.4, -7.5, 17.6)` · 视距 `56 cm` · `FOV 0.84×`<br>实拍中心误差 **`[0.00, 0.00] px`** |
| **三弓图标全补齐** | `FramedBows/{bow_dark_sight_false, bow_woodsteel_sight_false, bow_frontier_compound_sight_false_r4}` 与 `Icons/{bow_dark, bow_woodsteel, bow_frontier_compound}` | `StandardEmptyFrame.png` 银灰浮雕改造卡（`1024×1024`）+ `ColdSteelWeaponIconCatalog` 官方 D3D12 透明背包图 | 同步保存 `.png` 与 UE UI `.uasset`（`TEXTUREGROUP_UI / TC_EDITOR_ICON / TMGS_NO_MIPMAPS`） | — |

## 管线脚本

| 脚本 | 职责 |
| :--- | :--- |
| `probe_bow_risers.py` | UE 5.8 无头导出全部 10 款现役弓体（猎手 4 款 + 高地 6 款）与参考瞄具至 `Work/BowFactorySights_20261223/Probe/` |
| `build_factory_sights.py` | Blender 5.1 程序化精模 + BVHTree 贴合 + 2K Cycles 烘焙 PBR（`BaseColor / NormalDX / ORM`）+ 10 款弓体贴合审计 + 三弓 `FramedBows` 银灰浮雕图标渲染 |
| `import_sights_and_icons_ue.py` | UE 5.8 无头导入两款瞄具（Non-Nanite + 3 LOD + 零碰撞）、6 张 2K PBR 贴图、7 套 SM6 材质及 3 张 `FramedBows` UI 纹理 |
| `update_bow_configs.py` | 备份并更新 `bows.json`（升至 `bow_presentation_revision: 40`，自动迁移旧存档）与 `bow-gunsmith.json` |
| `import_inventory_icons_ue.py` | 将 `ColdSteelWeaponIconCatalog` 拍摄的 3 张官方背包整弓图同步导入为 UE UI Texture2D |
| `qa_d3d12_and_cold_audit.py` / `stitch_qa_boards.py` | UE 5.8 D3D12 真引擎 6 视图 + 1P ADS（`AnimPoseExtensions` 实骨驱动）+ 10 款弓体挂载实拍与全量冷加载校验 |

## 审查图与恢复基线

- **可编辑制作源**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BowFactorySights_20261223\`（`.blend` / `.fbx` / 2K PBR PNG / `ue_import_receipt.json`）
- **D3D12 实拍拼图**：`F:\FPSGAMEData\ArtReviews\Weapons\BowFactorySights_20261223\`（`DarkBow_FactorySight_D3D12_QA.png`、`WoodSteel_FactorySight_D3D12_QA.png`、`All10Risers_Mount_D3D12_QA.png`）
- **回滚备份**：`Work/BowFactorySights_20261223/Before/`（旧 `WoodBracketV19` 包零改动保留；`DefaultGame.ini` 已登记 `/Game/Weapons/BowFactorySights_20261223` 与 `/Game/Weapons/BowApexRetarget_20261223`）。
