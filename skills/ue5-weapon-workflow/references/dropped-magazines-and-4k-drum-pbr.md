# 全枪械物理残留弹匣与共享双 4K PBR 跨步枪弹鼓规范（2026-12-18）

[武器工作流](../SKILL.md) · [制作目录与功能索引](../../../Docs/Production/README.md)

## 1. 全枪械换弹物理残留弹匣（`WeaponMagazineDrop`，`+0.0 MB` 额外贴图显存）

适用范围：所有弹匣/弹箱供弹枪械（单持、双持/独左手枪、原厂/扩容/透明/大弹鼓/弹箱/布袋弹箱及全部传说枪身涂装）。

1. **骨局部无缩放脱骨提取**：从每支枪原厂骨骼网格按真实供弹骨（`WPN_SOCKET_Magazine` / `WPN_Magazine` 等）剥离并烘焙为独立静态网格 `/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_<Key>`，保持 `0.0 cm` 尺寸误差与全部原始材质槽；面数 `≥15k` 自动启用 Nanite，低中模保持 Non-Nanite。
2. **零新增贴图显存（实时材质继承）**：落匣生成时直接按 `MaterialSlotName`（回退槽位索引）从当前持握武器与改装弹匣复制实时材质（含传说涂装与雨湿态），`+0.0 MB` 额外纹理占用；改装着扩容/弹鼓/侧插匣等独立静态网格时直接复用该改装网格，不重复建资产。
3. **纯客户端物理与联机安全**：
   - `NM_DedicatedServer` 零开销早退（纯表现物理，不占用服务器模拟与带宽）。
   - `bUseCCD = true`、碰撞响应仅阻挡 `ECC_WorldStatic`（绝不阻挡角色、怪物或弹道）。
   - 阻尼 `LinearDamping=0.25 / AngularDamping=0.45`，单人环形池上限 `24` 个、驻留 `15 s` 自动回收；加入防帧卡地下瞬移/穿透保护。
   - 双持与 3P 手枪必须与既有 `FPSPlayerBodyPistolMagazine` 互斥，避免单次换弹同时掉出两个弹匣。

源码与工具入口：`Source/FPSGAME/Weapons/WeaponMagazineDrop.{h,cpp}`、`M4DrumVisual.cpp`、`PistolDualWieldCombat.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`、`Tools/DroppedMagazines_20261218/`。

## 2. 共享双 4K PBR 跨步枪模块化弹鼓（`DrumV2_MW19`）

1. **单一闭环母版 + 共享双 4K 非 VT PBR 贴图**：Blender 5.1 构建闭环高精母版（约 `58k` 面、零重叠高效双套 UV、无锯齿圆形中锁与微雕压印），OptiX 烘焙两套 4K 非 VT 贴图（`Set01_Polymer` + `Set02_SteelAmmo`）配干/湿双套 SM6 材质，覆盖 M4A1 / HK416 / QBZ-191 / AKM / A762 / M16A2 全部 6 支步枪，`+0.0 MB` 跨枪贴图增量。
2. **分枪弹匣井接口适配**：共享鼓体不变，仅按每支枪实际 `WPN_SOCKET_Magazine` 深度、宽度与倾角微调上供弹塔（如 A762 校准为与其他步枪一致的 `0°` 竖直衔接）；替换前在 `F:/FPSGAMEData/ArtProduction/.../Before/` 保留原 6 份 `.uasset` 以便随时回滚。
3. **枪匠属性与换弹动画严格对齐**：大弹鼓延长换弹时间（如 `+75%`）须同时核对 `GunsmithSystem.cpp` 属性乘区与动画源时长，保证实机按 `1.00×` 播放即匹配面板标称换弹秒数。

源码与工具入口：`Tools/M4A1_MW19_Game_20261218/{drum_v2_decals,build_drum_v2_mw19,export_drum_v2_fbxs,export_drum_v2_other_rifles,import_drum_v2_ue,import_drum_v2_other_rifles_ue}.py`。
