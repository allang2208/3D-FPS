# A762V2 Magazines (`A762MagsV2_20261209`) 制作源索引

- **生产根目录（F 盘）**：`F:/FPSGAMEData/ArtProduction/A762MagsV2_20261209/`
  - `Before/`：升级前原件不可变备份与 `backup_manifest.json`
  - `Contracts/a762_mags_exact_specs.json`：原件在 `WPN_SOCKET_Magazine` 局部坐标系下的毫米级包络、弹匣井衔接面与装填手部接触测量契约
  - `Source/`：Blender 5.1 精雕 `.blend` 源文件（40 发扩容瓦楞/半透视窗弹匣、60 发冲压钢加固大弹鼓、工作台 30 发标准弹匣）
  - `Bake/`：Cycles float32 世界位置/法线/PartID/AO+Edge+Cavity 烘焙图
  - `Textures/`：2K/4K PBR 流送贴图源图（与 `M_WeaponSurface` 1:1 兼容）
  - `Exports/`：UE 坐标精确导出 `.bin` 网格与 `manifest.json`
- **审查图板（F 盘）**：`F:/FPSGAMEData/ArtReviews/A762MagsV2_20261209/`
- **脚本目录（D 盘）**：`D:/FPS3D/FPSGAME/Tools/A762MagsV2_20261209/`
- **UE 正式资产**：
  - `/Game/Weapons/A762/Accessories05/Meshes/SM_A762_ext_mag`（40 发扩容弹匣）
  - `/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum`（60 发大弹鼓）
  - `/Game/Building/GunAssemblyCatalog20260928/a762/SM_GA_a762_magazine`（工作台组装 30 发弹匣）
  - `/Game/Weapons/A762/V2_20261209/{Textures,Materials}/`（已有 `DefaultGame.ini` 常驻 Cook 覆盖）
