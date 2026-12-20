# M16A2 · 底部单挂与一体式夹爪 R3

2026-12-20。承接 三枪身导轨排查（本机资料），保留原厂、晨曦裁决、星陨仪轨各自的单一底挂和原枪匠物品 ID。

| 枪身 | 安装面与前握把 | 可编辑源 |
|---|---|---|
| 原厂 | 原护木前段增加 10 齿短轨，两侧承托面随护木收窄。导轨直接绑定 WPN_root。握把留在后段，顶座贴合纵向凸缘。 | [Factory](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/Source/M16_Factory.blend) |
| 晨曦裁决 | 使用原长底轨，挂件与握把按长轨齿距分别制作侧包边和止动块，保留侧面散热孔。 | [Dawn Verdict](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/Source/M16_DawnVerdict.blend) |
| 星陨仪轨 | 保留短底轨，调整下框七处原有构件的内侧折边、侧甲和中央脊线。人体工学握把上部后缘收短，手指抓握区和握持坐标保留。 | [Astral Orrery](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/Source/M16_AstralOrrery.blend) |

## 装配

- 每款枪身各有 RL-01、BL-01、FL-01 三件挂件及人体工学、45° 侧倾、垂直、战术垂直、棱镜阻手器五件前握把。每件使用一份完整静态网格和四级 LOD。替换旧夹脚，在本体上形成 U 形包边、内侧止动块、倒角及两侧内凹锁销。空余轨齿正常露出。
- 挂件保留现役外壳、光学材质与原 UV。Emitter 与 AimGuide 随灯体或镭射外壳作同量平移。新增金属面使用 [共用 4K 金属图集](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures/) 和现有 M_Q191_Seat。Blender 中按集合切换设备和握把，外壳与局部枪身是对位参考，正式表面、光学插槽和骨架由 UE 源包提供。
- [装配选择](../../../Source/FPSGAME/Weapons/M16DirectFit.h) 使用现有枪身 ID 及实际视模。挂件走 RedLaserAssets 的已装备分支。前握把走 M16Attachments 和 M4HandstopVisual。更新枪匠图标缓存与持有预载。人体工学握把仅切换 [R2 数据表](../../../Source/FPSGAME/Weapons/ResonanceData.inl) 的模型字段，沿用四指、前臂扭转及回握关键姿势。
- [制作约束](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/Source/mount_limits.json) 以 WPN_root 空间的模型毫米计。前后间距取挂件最后端与前握把最前端沿枪身轴线的差。三枪身分别最小约 39.21、38.24、41.24 mm。以球核在枪上时三环、球核与拖尾到轴心的最大半径 31.32 mm 作为预留球，安装状态下调整后的下框与该球面保留约 6.61 mm。按原动作源的手心握点从第 24 帧到第 85 帧每 1/4 帧采样，[取放路径](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/Source/swap_path.json) 与下框的最小采样余量约 2.28 mm，位于第 84.5 帧。未改球核轴心、环体资产、取放轨迹、弹匣动画或事件时间。
- 本批是后台制作与接入。上述余量来自模型与换核动作源的离线采样。未运行游戏或 PIE，未验收动态换弹、球核取放、换装、联机或第一人称高光表现。

## 正式入口与恢复

- [发布清单](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/published.json) 包含相对于 Content 的路径和 SHA-256。24 份新网格位于 `/Game/Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/`，原设备及握把包保留。
- 原厂 `/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny` 与星陨仪轨 `/Game/Weapons/M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny` 使用现有包名。晨曦裁决沿用现有骨骼网格。原厂保持原有 1 级枪身 LOD，星陨仪轨保持 4 级。
- [制作批次](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/) 下 Source 为模型与装配输入，Stage 为挂件与握把隔离宿主，Frame 为枪身隔离宿主，Release 为回执和代码。D 盘脚本在当前目录，临时文件在 `Work/M16DirectFit_20261220`。M16SeatTool 只在隔离宿主制作枪身时使用，游戏运行无此插件依赖。
- [变更前备份](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/Before/) 按工程相对目录保存原件。回退时先核对当前包和清单，保留后续修改，仅恢复两份对应的枪身包。按 [源码补丁](F:/FPSGAMEData/ArtProduction/M16DirectFit_20261220/Game_R3/Release/M16.patch) 逆向合并本批改动，重新编译 FPSGAMEEditor。
