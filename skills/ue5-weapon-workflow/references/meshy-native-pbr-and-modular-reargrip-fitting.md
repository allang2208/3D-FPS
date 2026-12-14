# Meshy 重拓扑零减面精修与全系枪械模块化后握统一适配规范

**第一条（FPSGAME）　文件位置与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式资产与批次目录；游戏内资产用 `/Game/...` 包名，脚本从工程根或已配置的制作源根解析相对路径。

适用于基于已重拓扑 AI/Meshy GLB 资产二次开发传说枪身（如 `M4EnergyAccelerator_20261213`），以及将单一高精通用配件（如「稳固防滑后握 `StableRearGripV2_20261214`」）适配到全系多款枪械并退役旧配件。

---

## 1. Meshy 已重拓扑 GLB 零减面原生精修红线
- **严禁二次 `Decimate`**：用户已在 Meshy 完成重拓扑的 GLB 模型（如 `Meshy_Silver_Vanguard_Rifle_Source.glb`）绝不可再跑 Blender `Decimate` 修改器，否则极易撕裂薄壁形成尖刺、孔洞与破面；应直接以原生完整几何与原生 4K PBR 为底，仅做精确切割拆分、局部边界缝合、CNC 平面平滑（局部顶点投影平面 + 微划痕法线）、锐边 `EdgeSplit` 与独立精细快慢机零件重构。
- **保留原生贴图恢复锚**：对 Meshy 原生 4K PBR 贴图（`_BC / _N / _ORM`）做局域凹凸/颗粒修复时，同目录保留 `*_NativeOrig.png` 原版副本，禁止覆盖原始贴图无回退；弹夹发光条等特征直接沿原网格灰色突起几何映射独立材质槽（如 `M_M4Energy_MagBar`）驱动实时动态能量格，不另盖粗糙外罩。
- **骨骼与可动配件非 Nanite 多级 LOD**：枪身骨骼网格走 **Rule D**（Non-Nanite + 4 级 LOD，如 `DA_M4Energy_LODSettings` `[1.0, 0.18, 0.08, 0.03]`）；拆出的枪托/弹匣/加长匣/均衡握把/延申片走 **Rule F**（Non-Nanite + 3 级远距 LOD `[1.0, 0.08, 0.03]`，0 碰撞体），保护 640 MiB Nanite 页池。

## 2. 通用后握全系 12 支枪械接口统一适配与旧件退役
- **零显存增量共享材质**：全 12 枪（M4A1/HK416/M16A2/M24 骨架托/AKM/A762/Saiga 12K/QBZ-191/PKM/201 轻机枪/M249/M4 Super90）共享同一 4K PBR 实例 `MI_StableRearGrip_PBR`（+0 MB 显存），各枪接口过渡座统一分配独立深炭灰哑光 `M_StableRearGrip_Hardware`，与任何机匣/传说涂装自然衔接。
- **解析法线变换与逐枪几何适配**：任意非均匀缩放/旋转适配必须用 `(J⁻¹)ᵀ` 解析变换自定义顶点法线，避免切线空间阴影发黑；按机匣实测接口分型处理——原厂燕尾直装（M4A1）、倾角裁切燕尾（HK416 `-4.6°` / M249 `-4.9°`）、平顶直贴（M16A2/M24 骨架/AKM/Saiga）、窄槽收腰加阶梯封口（A762/QBZ-191）、保手位 CNC 渐变增高座（PKM/201 轻机枪）、保留原生弯颈（Super90），严禁误改 M24 传统托包覆件。
- **独立配件退役与老档无损迁移**：合并/删除冗余改造项（如移除独立 `m4a1_energy_accel_reargrip`）必须同步完成 4 处闭环：① 删除 `gunsmith.json` 项与 `items.json` 设计图；② 在 `UGunsmithSystem::Normalize()` 保留 `LegacyRearGripId` 常量将老档无损迁移至 `stable_antislip_reargrip`；③ 清理 `ColdSteelIconResources`、`WeaponOwnershipPreloadSubsystem`、`GunsmithModificationTier.h` 与废弃网格/材质/图标；④ 将旧件连同 SHA-256 清单归档至 `trash/` 并同步重渲通用图标（透明 `1024²` + 圆章 `1254²`）且重导 UE `Texture2D`。

## 3. 辅助衔接件（GripExt）联机与专服硬红线
- **禁止固定名 `NewObject(Owner, TEXT("FixedName"))`**：在 Listen Server 主机或本地 3P 模式下，1P 视模与 3P 身体组件共用同一 `ACharacter` 作为 `Owner`；动态挂载后握延申片等纯视觉辅件必须使用 `NewObject<UStaticMeshComponent>(Owner, NAME_None, RF_Transient)`，避免同名碰撞覆盖旧组件导致 1P/3P 缺件。
- **专服早退与剔除距离**：所有纯视觉衔接辅件入口必须以 `NM_DedicatedServer` / `IsRunningDedicatedServer()` 早退，零网格加载零组件创建，客户端同步设置 `SetCullDistance(4500.f)`。
