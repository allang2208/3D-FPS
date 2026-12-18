# HK416 传说枪身改造：液压重锤重工系统（HK416HeavyHydraulic_20261214）

## V16 重穿白蒸汽逐渐消散（2026-12-15）

- [重锤表现组件](../../Source/FPSGAME/Weapons/HK416HeavyHydraulicComponent.cpp) 每次重穿开火仍短喷 0.125 秒。自该次开火起计 5 秒，喷发窗口内新粒子的寿命取当次剩余时间。旧粒子继续按各自的年龄淡出，连续开火不会恢复旧烟的浓度。正常停火后保留粒子更新，最后一股在第 5 秒结束。换下装备、死亡和退出时仍执行原有清理。
- [专用特效制作脚本](../../Tools/HK416HeavyHydraulic_20261214/step19_v16_steam_fade.py) 只写入 `/Game/Weapons/HK416/HeavyHydraulic_20261214/VFX/NS_HH_WhiteSteam`，按粒子年龄控制透明度、扩散和缓慢漂移。复用 V12 的材质和喷口。单独更新白蒸汽用此脚本，完整重建时 V12 导入脚本也会调用该曲线。霜穹和通用烟雾资产保持原样。
- [制作回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V16_SteamFade_20261215/steam_receipt.json) · [原蒸汽与组件源码副本](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V16_SteamFade_20261215/BeforeV16/)。未进行实机验收。

## V15 金色组件辉光（2026-12-15）

- 仅修改 `/Game/Weapons/HK416/HeavyHydraulic_20261214/Materials/` 下的 `M_HK416_HeavyHydraulic_Pistons` 与 `M_HK416_HeavyHydraulic_Armor`。顶部与侧面金色滑环的自发光系数在待机、满层、重穿开火峰值分别为 5.8、10.4、15.8。系数受原有开镜减光和材质参数 `GoldGlow`（默认 1）控制。
- 铜套和金色面板使用现有基础色图集筛选金色区域，边缘亮度高于中心。保留六段指示灯点亮条件和扫光，沿用 V14 前后形态键、原手部姿势与技能数值。V14 记录的拇指相交仍存在，本版未实机验收。
- 在 V14 形态键制作之后执行 [step18_v15_gold_glow.py](../../Tools/HK416HeavyHydraulic_20261214/step18_v15_gold_glow.py)。[保存回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V15_GoldGlow_20261215/glow_receipt.json) · [改动前两份材质](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V15_GoldGlow_20261215/BeforeV15/)。

## V14 导杆轴向伸缩（2026-12-15）

沿用 [V12 Blender 源模型](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V12_Steam_20261215/Blend/HK416_HeavyHydraulic_V12_Steam.blend) 和 V11 的动画曲线。V12 导出的 FBX 只有绑定姿势，旧版游戏内伸缩依赖材质世界坐标偏移。V14 直接在当前 UE 网格的绑定姿势里制作 `HH_ForeAft` 形态键，先沿导杆移动再随骨骼变换。专用活塞材质保留亮环、发光和金属表面，移除几何偏移。

- 在 V12 网格上运行 [step17_v14_fore_aft.py](../../Tools/HK416HeavyHydraulic_20261214/step17_v14_fore_aft.py)。从四根长导杆两端中心确定轴向，用铜套所在侧确定回缩方向。仅操作 Pistons 分区，保持固定座不动，主滑块、银杆、接头、前环、铜套沿用原有行程比例。四级 LOD 使用专有的重映射设置。若重新导入 V12 网格，最后再执行此步骤。
- [运行时组件](../../Source/FPSGAME/Weapons/HK416HeavyHydraulicComponent.cpp) 将同一个行程值换算为形态键权重。第一人称与手动发布姿势的第三人称共用进度。零层至满层的待机行程为 1.75 至 3.40 厘米，频率为每秒 1 至 2.14 次，开镜待机保留 86%。普通触发行程为 2.40 至 3.90 厘米，满层重穿峰值 4.25 厘米。保留原有后收、短停、前伸、停顿和开火后恢复时序。V13 玩法与 V12 蒸汽、弹道不变。
- 正式包仍为 `/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny`。同目录下的 `DA_HK416_HeavyHydraulic_LODSettings` 和 `Materials/M_HK416_HeavyHydraulic_Pistons` 随模型一起恢复。[制作回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V14_ForeAft_20261215/ue_import_receipt.json) · [改动前副本](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V14_ForeAft_20261215/BeforeV14/)。
- [V14 实机逐帧记录与 GIF](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V14_Eye_20261215/Delivery/index.html) · [第一轮手部相交记录](F:/FPSGAMEData/ArtReviews/HK416HeavyHydraulic_20261214/V14_Eye_20261215/Delivery/contacts_Game.csv) · [第二轮](F:/FPSGAMEData/ArtReviews/HK416HeavyHydraulic_20261214/V14_Eye_20261215/Delivery/contacts_Lit.csv)。独立单机进程在 DayNight_Lighting 运行，使用裸手、60 发弹鼓和默认握把。每轮 576 次状态采样，258 张视口原图。待机、满层开火、重穿最大回缩为 17.5、39.0、42.5 毫米，横向偏移均小于 0.001 毫米。手部与下排滑环组件相交的截图分别为 0/30、21/90、41/138。下排导杆和铜套在三段中均与手部相交。此项未修正。未覆盖其他装备组合、远景 LOD 或联机。
- 录制入口和相交计算脚本位于 `Work/HK416V14EyeReview/`。独立录制副本位于 [EyeReviewHost](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V14_ForeAft_20261215/EyeReviewHost/)，Content 与 Plugins 为共享目录联接。查看逐帧页时保留同批 Game、Lit 原帧目录。

## V13 重穿释放条件与独立削韧（2026-12-15）

- [组件](../../Source/FPSGAME/Weapons/HK416HeavyHydraulicComponent.cpp) 保留 G 槽绑定。液压稳压满 6 层才可预测或正式开启重穿，服务端在更新衰减计时后核对当前装备实例和层数。开启保留 6 层，期间暂停衰减，持续 15 秒，结束后冷却 15 秒。原有连续叠层、切换装备和破韧暴击规则沿用。
- [快捷栏](../../Source/FPSGAME/UI/ColdSteelQuickSlot.cpp) 显示当前层数和上限，未满时使用统一资源不足效果，冷却沿用遮罩。未满时冷却结束不闪烁。达到可用条件后提示就绪，激活时切换金边和剩余秒数。
- [技能参数](../../Source/FPSGAME/Weapons/HK416HeavyHydraulic.h) 与 [命中结算](../../Source/FPSGAME/Skills/ColdSteelSkillModel.cpp) 将生命和削韧分开计算。单机及联机服务端都在命中时取得普通伤害基数（已含弹种、汇聚、距离衰减）。生命通道乘 4，再进入暴击和防御结算。独立削韧基数乘 3，沿用原 6 × 0.5 的强度，之后走目标韧性规则。重穿状态取发射时的记录。
- 正式说明位于 `Content/ColdSteelData` 下的 `gunsmith.json`、`skills.json`、`items.json` 和 `status_effects.json`，与 [配置制作脚本](../../Tools/HK416HeavyHydraulic_20261214/step3_register_heavy_hydraulic_data.py) 同步。模型、蒸汽与熔岩沿用 V12。[调整前副本](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V13_HeavyPierce_20261215/BeforeV13/) 恢复时仅取本功能差异。未进行实机或联机验收。

## V12 后座衔接与白蒸汽（2026-12-15）

- [Blender 源文件](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V12_Steam_20261215/Blend/HK416_HeavyHydraulic_V12_Steam.blend) 保留 V11 的同步往复曲线和主滑块峰值。侧面四处端盖收进支座，后段滚花固定，细颈藏在活动铜套下。侧面铭牌边缘收窄，避开活动套筒。
- [Blender 制作脚本](../../Tools/HK416HeavyHydraulic_20261214/step15_v12_fit.py) 读取 V11 源，按原骨架导出绑定姿势。[UE 接入脚本](../../Tools/HK416HeavyHydraulic_20261214/step16_v12_publish.py) 仅合并 Armor 和 Pistons 两个材质分区。正式模型仍用 `/Game/Weapons/HK416/HeavyHydraulic_20261214/SK_HK416_HeavyHydraulic_Manny`，沿用四级 LOD 和手臂材质。
- 重穿熔岩固定保留 0.75 秒，随后用 0.42 秒散开淡出。复用霜穹秘仪的 `NS_M4Frost_CryoSmokeStream` 和 V15 材质，分离为同一重锤包下的 `VFX/NS_HH_WhiteSteam` 与 `VFX/M_HH_WhiteSteam`。霜穹原件保持独立。每发只在开火事件开启 0.125 秒喷发，粒子寿命 0.32 至 0.52 秒。第一人称四处，开镜减淡，第三人称两处，距离 10 到 20 米逐渐隐去。开启模式的动作不触发蒸汽，专用服务器不创建粒子。
- [制作批次](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V12_Steam_20261215/) 含 FBX 和导入回执。[改动前副本](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V12_Steam_20261215/BeforeV12/) 保留原始网格与轨迹材质。回退时只恢复该功能的差异，保留共享文件里其他开发内容。未进行实机验收，NAS 版本待登记。

## V11 同步前后往复（2026-12-15，历史）

- 上方两只滑块和侧面各排共用一次前后行程。整个周期按 42% 后收、5% 短停、50% 前伸和 3% 前端停留分配。固定座和面板不动，套筒、接头、前环保留各自的短行程比例。取消左右相差半周期及开火时的先后延迟。稳压层数对幅度、速度的加成和 ADS 缩放沿用 V10。
- [V11 Blender 编辑源](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V11_Axial_20261215/Blend/HK416_HeavyHydraulic_V11_Axial.blend) 使用独立控制对象 `HH Axial Driver` 的 `HH_Travel`，两个对象的 `HH Fore-Aft` 形态键共用同一曲线。时间轴默认覆盖零层的一个周期。场景保留层数、待机和重穿属性，`HH_Start` 用于设置单次动作起点，`HH_ADS` 调整开镜时的待机行程。[Blender 制作入口](../../Tools/HK416HeavyHydraulic_20261214/step14_v11_axial.py) 以前一版编辑源为输入。
- [UE 组件](../../Source/FPSGAME/Weapons/HK416HeavyHydraulicComponent.cpp) 和 [头文件](../../Source/FPSGAME/Weapons/HK416HeavyHydraulicComponent.h) 对每个视图按当前骨骼的纵轴变换同一距离。现役 V10 材质的两个向量参数同步接收同一世界位移，复用原有网格、顶点色和材质，无需重导 FBX。开火和重穿从上一帧位置后收，返回后恢复待机。编辑器专项入口同步改用两通道位移差以及横向分量判断同步性。
- [V10 代码与制作脚本回退点](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V11_Axial_20261215/BeforeV11/)。V10 源模型和正式 UE 包未覆盖。FPSGAMEEditor 已编译，本轮未实机验收，NAS 版本待登记。

## V10 长行程动画与重穿熔岩（2026-12-15，历史）

[制作方案与退镜诊断](MoltenV10.md) · [V10 批次](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/) · [V9 回退副本](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V10_Molten_20261215/BeforeV10/)。以下为各历史版本的接入资料。

## V9 硬表面与手部适配（2026-12-15）

[方案、现役参考和重建命令](SurfaceV9.md) · [V9 批次](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V9_Surface_20261215/) · [V8 恢复目录](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V9_Surface_20261215/BeforeV9/)。沿用原 UE 挂载点和脚本目录。已编译 FPSGAMEEditor，已保存模型、材质、贴图和图标。UE 无界面导入返回 0 个错误、36 条警告，含 FBX 绑定姿势和未引用顶点提示。V8 拍摄的接触问题是本次修正依据，V9 没有重新开局或拍摄验收。

## V8 待机往复（2026-12-15，历史）

### 2026-12-15 直接取帧与穿插检查

- [原速待机](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V8_Idle_20261215/UEMotion/V8Direct/Idle_25fps.gif) · [手部局部](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V8_Idle_20261215/UEMotion/V8Direct/HandContact_25fps.gif) · [峰值接口慢放](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V8_Idle_20261215/UEMotion/V8Direct/FrontGap_10xSlow.gif) · [逐段数据](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V8_Idle_20261215/UEMotion/V8Direct/contact_summary.json)。
- 使用下方 UE 专项入口并追加 `-IdleGIF`。隔离角色装备 V8，正常世界更新 120 Hz，零层连续 39 帧以 25 fps 播放。检查时保留裸手，近景跟随视模，第一人称使用角色相机。行程、相位和可见性通过，两项接合问题未通过。普通待机手部和左下黄铜套筒 39/39 帧相交，按手部蒙皮点与动态外形估计最深约 5.0 mm。重穿两侧均有银杆与前环短暂脱开，上排第 0–6 帧、下排第 3–9 帧，最大约 1.44 mm。普通满层前环仍有约 1.85 mm 叠合。
- [测量脚本](../../Tools/HK416HeavyHydraulic_20261214/step10_measure_clearances.py) 接受取帧文件夹为参数，读取 LOD0 顶点、手部蒙皮位置和动态材质位移，输出接合估计。检查限定于该配置，未改动正式模型、动作与材质。

- 已编译 `FPSGAMEEditor Win64 Development`，正式 UE 包 [导入回执](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V8_Idle_20261215/ue_import_receipt.json) 记录 `SK_HK416_HeavyHydraulic_Manny` 和 `Materials/M_HK416_HeavyHydraulic_Pistons`。导入返回 0 个错误、36 条警告，含 FBX 绑定姿势提示。沿用正式骨架和现役手臂分区，未运行游戏、未测试待机，NAS 快照待登记。

- [Blender 源文件](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V8_Idle_20261215/Blend/HK416_HeavyHydraulic_V8_Editable.blend) 与 [导出 FBX](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V8_Idle_20261215/Exports/SK_HK416_HeavyHydraulic_Manny.fbx) 已独立存放。V8 以 V7 编辑源和原有 UV 为基础，继续引用 V7 贴图。角色手臂沿用 UE 正式包。V7 的 `BeforeV7` 早于方向修正，回退待机功能请用 [BeforeV8](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V8_Idle_20261215/BeforeV8/) 中的同版网格、活塞材质、组件源码与导入脚本。
- [Blender 分组与动画](../../Tools/HK416HeavyHydraulic_20261214/step8_idle_blender.py) 把滚花接头、前套环和黄铜套筒从固定外壳分到原活塞材质。活塞槽的顶点色 G 区分上下排，B 保留滑环发光，A 为分组。银杆和滑环的 A 为 0，接头为 0.25，前环为 0.50，套筒为 1。对应相对行程分别是 100%、14%、反向 22% 和 54%。外壳原有的刻度编号、面板、螺钉和两端支座保持固定。
- 编辑源中播放时间轴驱动待机，场景属性 `HH_Idle` 控制待机权重，`HH_IdlePeriod` 为基础周期秒数。将 `HH_StrokeMS` 从 0 推到 1000 可编辑从一次冲程到待机的过程。FBX 保持静止基准姿态。游戏通过 [组件](../../Source/FPSGAME/Weapons/HK416HeavyHydraulicComponent.cpp) 的持有状态和材质顶点偏移驱动，不依赖 Blender 时间轴。
- 角色装备期间，零层基础周期 1.56 秒，上下排相差半个周期。满层频率提升 30%。开镜时待机行程降为 48%，不改变开火峰值。开火优先，停火 0.25 秒后逐渐恢复待机，切走或死亡复位。不新增网络消息或组件，专用服务器不计算待机。无角色绑定的静态图标保持原姿势。
- 重建顺序为 Blender 5.1 后台运行 `step8_idle_blender.py`，再以 UE Python commandlet 运行 [step9_import_idle_ue.py](../../Tools/HK416HeavyHydraulic_20261214/step9_import_idle_ue.py)。入口复用 `step2_import_heavy_hydraulic_ue.py` 的网格合并和材质生成函数。直接运行 step2 仍会制作 V7，重建基础外观后需重跑 step8 与 step9。V7 的专项实测只覆盖历史开火表现。

## V7 活塞方向修正与 UE 实测（2026-12-15）

- 修正 [HK416HeavyHydraulicComponent.cpp](../../Source/FPSGAME/Weapons/HK416HeavyHydraulicComponent.cpp) 内的动画位移方向，使两排滑环向黄铜面板运动。该组件的前一版为 [BeforeV7 源码副本](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V7_20261215/BeforeV7/HK416HeavyHydraulicComponent.cpp)。行程、时序和玩法数值未变。
- [UE 5.8 D3D12 专项检查入口](../../Source/FPSGAME/Weapons/HK416HydraulicMotionAudit.inl) 由 `WeaponEquipCameraAuditCommandlet.{h,cpp}` 接入，显式参数 `-run=WeaponEquipCameraAudit -HydraulicMotion -AllowCommandletRendering -RenderOffscreen -D3D12 -Out=<本批审阅目录>`。隔离存档、单机本地角色、主视模，使用正式装备流程、开火事件和每秒 120 次世界更新。近景跟随骨架以消除整枪晃动。未测联机、远端或用户的存档与场景。
- [同机位慢放](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V7_20261215/UEMotion/HydraulicMotion_before_after.gif) 的上排是 [修正前](F:/FPSGAMEData/ArtReviews/HK416HeavyHydraulic_20261214/V7_20261215/UEMotion/DirectV7/motion.csv)，下排是 [修正后](F:/FPSGAMEData/ArtReviews/HK416HeavyHydraulic_20261214/V7_20261215/UEMotion/Corrected/motion.csv)。均取自实际角色，无材质参数注入。首发、满层、重穿的两排峰值分别为 0.84、1.68、1.95 cm。第 30 发叠满 6 层。普通回落到 0，重穿回落到 0.42 cm。初始试拍 GameTick 和单独材质重放 Replay 不用作这组前后对照。

## V7 外观和动效（2026-12-15）

- [V7 源文件](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V7_20261215/Blend/HK416_HeavyHydraulic_V7_Editable.blend) 和 [审阅图](D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/V7_20261215/BlendPreview_1036/) 与 V6 分开。侧面分段凹纹、上方八角窗和深灰配色按原图调整。顶盖的两个细槽增加了六段指示，沿用侧面刻度的材质和稳压状态。内芯热光从中段向两端衰减，单次动作叠加移动亮带。
- [V7 批次目录](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V7_20261215/) 下保留 `Blend/`、`Exports/`、`Bake/`、`Textures/`、`IconsRaw/`、`blender_build_receipt.json` 和 `ue_import_receipt.json`。D 盘同名制作工具已指向 V7。建模、贴图和收尾的顺序见下方 V6 记录，沿用 V5 公共底模和 V6 的三个动画控制，运行时由 UE 材质驱动。导入用当前正式包保留原臂和未改的几何分区，更新五个分区、九套材质和七张贴图。
- 游戏入口为 [装备刷新](../../Source/FPSGAME/FPSGAMECharacterProfile.cpp) 和 [视模初始化](../../Source/FPSGAME/FPSGAMECharacterInitialization.cpp)。角色首次装备时直接选择已安装的液压外观。若缓存记录一致但当前模型与目标不一致，则重新应用。换装日志 `HK416_BODY_APPLIED` 包含选中项、实际模型、液压标记及是否一致。初始化日志和单独加载贴图都不能证明玩家看到的最终模型。
- 图标制作沿用 `step4_render_gunsmith_icon.py` 的 Blender 渲染及 `--compose`，再运行 `ColdSteelWeaponIconCatalog` 离屏制作命令，参数为 `-Definition=ue_hk416 -Parts=body=hk416_heavy_hydraulic_system`，输出至 V7 的 `IconsRaw/ue_hk416_hk416_heavy_hydraulic_system.png`。[图标导入](../../Tools/HK416HeavyHydraulic_20261214/step7_publish_hydraulic_icons.py) 保存三张专属图标并生成 `ui_receipt.json`。G 键技能图标保持不变。
- [V6 恢复副本](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V7_20261215/BeforeV7/) 含同名旧包、配方、图标和涉及的源码快照。恢复共享源码只回退液压重锤相关改动，保留其它功能的更新。尚无本批 NAS 快照。UE 专项实测见上节，未启动交互式 PIE。

## V6 外观和动效（2026-12-15，历史）

- [Concept F 原图](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/Reference/ConceptF_ValkyrieHeavyIndustry.jpg) 提供侧视和俯视。未画出的另一侧黄铜组件按对称处理。保留 V5 基础轮廓和装配位置。
- [V6 制作批次](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V6_20261215/) 下的 `Blend/HK416_HeavyHydraulic_V6_Editable.blend` 为当前可编辑源。可给场景自定义属性 `HH_Stacks`（0 至 6 层）、`HH_StrokeMS`（本次动作第 0 至 200 毫秒，200 为复位）和 `HH_Heavy`（0 或 1）插关键帧。上下两排分别使用 `HH Upper` 和 `HH Lower` 形态键。编辑控制在 FBX 导出后添加，游戏由材质顶点偏移驱动。Blender 发光供配色与摆姿，沿孔内前移的亮带使用 UE 材质。
- [D 盘制作脚本](../../Tools/HK416HeavyHydraulic_20261214/) 的重建顺序为 Blender 5.1 后台执行 `step1b_build_heavy_hydraulic_blender.py -- --phase=build`，外部 Python 执行 `step1a_generate_pbr_textures.py`，再以 `--phase=finish` 执行同一 Blender 脚本并保存。输入为上级目录下的 V5 源 `Blend/HK416_HeavyHydraulic_V1_Editable.blend`，V6 批次内保留 `Exports/SK_HK416_HeavyHydraulic_Manny.fbx`、`Bake/`、`Textures/` 和 `blender_build_receipt.json`。
- [UE 导入](../../Tools/HK416HeavyHydraulic_20261214/step2_import_heavy_hydraulic_ue.py) 用正式工程的无界面 Python commandlet。按槽名合入 Armor、FactoryMuzzle、Pistons、ThermalBarrel、ThermalCore 五个分区，前两项共用外壳材质。临时导入的 FBX 不单独保存。现役骨架、裸臂、其余外观槽和 LOD 策略均取自正式网格。重建时请保留现役包，直接整件导入旧臂会覆盖 BareSkinV9。
- `HK416HeavyHydraulicComponent` 使用已有的本机和远端动作事件，按已复制的稳压层数控制六段表、双排错时回弹、滑环和内芯热光。顶点色 R 保存遮蔽，G 区分上下排，B 标出滑环或刻度，A 是刻度序号除以 8。材质向量 `HydraulicPulse` 的四通道依次为层数比例、光带进度、脉冲强度和开镜亮度系数。动作只读原有状态。
- 恢复时使用 [BeforeV6](F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/V6_20261215/BeforeV6/) 中 `HeavyHydraulic_20261214/` 下对应包、`Tools/` 和 `HK416HeavyHydraulicComponent.{h,cpp}` 的同版副本。V5 主源和贴图仍在原位。未登记本次 NAS 版本。旧版审片不代表 V6 效果。

## 1. 资产入口与路径索引
- **改枪 ID / 槽位 / 档位**：`ue_hk416` / `body` / `hk416_heavy_hydraulic_system`（`EGunsmithModificationTier::Legendary`）
- **设计图物品 ID**：`mod_plan_ue_hk416_body_hk416_heavy_hydraulic_system`
- **UE 正式资产包**：`/Game/Weapons/HK416/HeavyHydraulic_20261214/`
  - 骨骼网格：`SK_HK416_HeavyHydraulic_Manny`（共享 `SK_HK416_Manny_Skeleton`，4 级远距安全 LOD `DA_HK416_HeavyHydraulic_LODSettings`，16-bit 切线，全精度 UV，Non-Nanite Class F）
  - 重穿高动能光束静态网格：`SM_HK416_HeavyHydraulic_Beam`（Non-Nanite，Additive Unlit）
  - 材质目录：`Materials/M_HK416_HeavyHydraulic_{Armor,Pistons,ThermalBarrel,ThermalCore,Beam,UpperBillet,LowerBlack,Stock,RearGrip,Magazine}`
  - 贴图目录：`Textures/T_HK416_HeavyHydraulic_{BC,ORM,N}`（4K）与 `Textures/T_HK416_HeavyHydraulic_Thermal_{BC,ORM,N,Mask}`（2K，`NeverStream=False`）
- **图标输出**：
  - 改枪台奖章：`Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_hk416_receiver_hk416_heavy_hydraulic_system.png`（`1254×1254`）与 `512×512` 透明图标
  - G 键冷钢技能图标：`Content/ColdSteelData/Skills/hk416_heavy_pierce_cold_steel.png`（`1254×1254` RGBA 银边冷钢徽章）
  - 背包武器目录图鉴：`Content/ColdSteelData/Icons/ue_hk416_hk416_heavy_hydraulic_system.png`
- **F 盘外置制作源与回执**：`F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/`
- **F 盘渲染验收与审阅图**：`D:/FPS3D/FPSGAME/trash/WeaponMagazineRelease_20261218/F/ArtReviews/HK416HeavyHydraulic_20261214/`
- **制作脚本**：`D:/FPS3D/FPSGAME/Tools/HK416HeavyHydraulic_20261214/`

## 2. 玩法数值与机制摘要
- **基础数值**：物理伤害 `+30%`（`physical_damage_mult: 1.30`）、护甲穿透 `+15%`（`physical_armor_penetration: 0.15`）、换弹速度 `+15%`（`reload_mult/empty_reload_mult: 0.869565`）。
- **槽位兼容性**：锁定并隐藏护木侧挂件槽位（`tactical`、`tactical_secondary`）；**保留枪口槽位开放**（裸枪默认 CNC 双腔重型制退器绑定 `M_HK416_FactoryMuzzle`，装配任意消音器/制退器自动隐藏替换）；复用无衔接块直连可调式战术后托 `SM_HK416_SH_LegendaryTacticalStock`，全系瞄具、前握把、后握把、弹匣/弹鼓完全兼容。
- **核心被动 · 液压稳压（`hk416HydraulicStabilize`）**：每连续发射 5 发叠加 1 层（上限 6 层，停火 5 秒逐层衰减），每层后坐力 `-5%`、护甲穿透 `+5%`（满层后坐力 `-30%`、护甲穿透 `+30%`）；枪管内芯随层数升温发光，4 根独立镀铬液压杆逐发产生 WPO 后坐冲程动画。
- **专属 G 键 · 重穿模式（`hk416HeavyPierce`，持续 15 秒，结束后冷却 15 秒）**：
  - 期间「液压稳压」不衰减；双联液压杆切换高冲程重击拍击（V6 动画峰值 `1.95 cm`）；
  - 射速锁定 `300` 发/分钟（`0.20 s`）；伤害 `+500%`（`6.0×`）；
  - 高动能穿甲热弹：加粗熔金光束特效（1P + 3P 联机同步）、穿透 `5` 名目标（客户端弹道 + 服务端命中速率桶全同步）、每发造成武器伤害 `50%` 韧性伤害、命中已破韧目标暴击伤害 `+50%`、命中目标触发近战重击音效反馈（2D 本机 + 3D 联机广播）。

## 3. 联机与性能边界
- 权威状态由 `UHK416HeavyHydraulicComponent` 与 `AColdSteelPlayerState`（`FGenericLaunch::bHK416HeavyPierce`）服务端托管，客户端 0ms 预测 + 失败回滚；
- 专用服（DS）零 Tick 视觉/材质/光束/音频开销；所有光束与非投影点光均对象池复用且零阴影。
