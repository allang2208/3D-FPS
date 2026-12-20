# 全枪械物理残留弹匣与共享双 4K PBR 跨步枪弹鼓规范（2026-12-18）

[武器工作流](../SKILL.md)

## 1. 全枪械换弹物理残留弹匣（`WeaponMagazineDrop`，`+0.0 MB` 额外贴图显存）

适用范围：所有弹匣/弹箱供弹枪械（单持、双持/独左手枪、原厂/扩容/透明/大弹鼓/弹箱/布袋弹箱及全部传说枪身涂装）。

1. **骨局部无缩放脱骨提取**：从每支枪原厂骨骼网格按真实供弹骨（`WPN_SOCKET_Magazine` / `WPN_Magazine` 等）剥离并烘焙为独立静态网格 `/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_<Key>`，保持 `0.0 cm` 尺寸误差与全部原始材质槽；面数 `≥15k` 自动启用 Nanite，低中模保持 Non-Nanite。
2. **零新增贴图显存（实时材质继承）**：落匣生成时直接按 `MaterialSlotName`（回退槽位索引）从当前持握武器与改装弹匣复制实时材质（含传说涂装与雨湿态），`+0.0 MB` 额外纹理占用；改装扩容/弹鼓/侧插匣等独立静态网格时直接复用该改装网格，不重复建资产。
3. **纯客户端物理与联机安全**：`NM_DedicatedServer` 零开销早退、`bUseCCD=true`、仅阻挡 `ECC_WorldStatic`（绝不阻挡角色/怪物/弹道）、阻尼 `0.25/0.45`、单人环形池上限 `24` 个、`15 s` 驻留、防帧卡地下穿隧保护、3P 手枪与 `FPSPlayerBodyPistolMagazine` 互斥防双落。

源码与工具：`Source/FPSGAME/Weapons/WeaponMagazineDrop.{h,cpp}`、`M4DrumVisual.cpp`、`PistolDualWieldCombat.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`、`Tools/DroppedMagazines_20261218/`。

## 2. 共享双 4K PBR 跨步枪模块化弹鼓（`DrumV2_MW19`）

1. **单一闭环母版 + 共享双 4K 非 VT PBR 贴图**：Blender 5.1 构建闭环高精母版（约 `58k` 面、双套高效 UV、无锯齿圆形中锁与微雕压印），OptiX 烘焙两套 4K 非 VT 贴图配干/湿 SM6 材质，覆盖 M4A1 / HK416 / QBZ-191 / AKM / A762 / M16A2 全部 6 支步枪，`+0.0 MB` 跨枪贴图增量。
2. **分枪弹匣井接口适配**：共享鼓体不变，仅按每支枪实际 `WPN_SOCKET_Magazine` 深度、宽度与倾角微调供弹塔（A762 `0°` 竖直衔接）；替换前在 `Before/` 保留原 6 份 `.uasset`。
3. **枪匠属性与换弹动画 `1.00×` 对齐**：大弹鼓延长换弹时间（`+75%`）同步核对 `GunsmithSystem.cpp` 属性乘区与动画源时长。

## 甩匣的动作与物理交接

遇到旧匣刚离手便直落，先沿用动画源时间查看交接前的轨迹、世界变换与速度方向，再排查碰撞。M16A2 和 M4、HK416、QBZ-191 的非空仓换弹要优先匹配专用脱离分支，防止通用逻辑先接管，或相机距离保护把已经甩出的旧匣拉回。普通匣、扩容匣、大弹鼓和空仓片段分别保留脱离时点。S12K 的弹鼓须保留原有手握段，外观件交接不改变弹药事务。
