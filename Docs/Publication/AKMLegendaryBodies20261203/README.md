# AKM 传说枪身收尾

2026-12-03。本批登记「铁鲟·赤脊」与「玄隼」的游戏接入、制作配方和本机恢复位置。两款改造都使用 AKM 的枪身槽。现有存档沿用各自的选项 ID。

## 已接入的版本

- **铁鲟·赤脊**（`iron_sturgeon_red_ridge`）使用 R19 枪身与导轨、R20 镜座和 R21 红色光束。游戏内子弹物理伤害 ×3.5，射程 +25%，后坐力 +50%，攻击间隔 430 ms，单发半自动，暴击伤害 +100%。子弹暴击击杀在目标死亡位置复用玩家当前火球的爆炸与数值。光束保持 0.12 秒后用 0.20 秒淡出。[数值与镜座交付记录](F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R20_ReceiverFit/delivery.json) · [光束交付记录](F:/FPSGAMEData/ArtProduction/AKMIronSturgeon/R21_RedBeam/delivery.json)
- **玄隼**（`black_falcon_chassis`）当前为 **R5**（2026-12-04，照片还原）：哑光黑材质 `matte-black-r5`，防尘盖与机匣按用户原始参考照片重建，护木沿用 R4 已描形的几何，机瞄与数值不变。正式网格仍为 `/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior`，新增 `/Game/Weapons/AKMBlackFalcon/R5/Surface/` 3 套材质实例与 9 张贴图。详见下方「R5 照片还原」。R4 `photo-window-02` 的记录：正式资产曾完成枪匠台与第一人称实拍，1920 × 1080 的准星、照门投影均在画面中心。[R4 发布记录](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R4_Release/published.json) · [R4 交付记录](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R4_Release/delivery.json)

用户试玩项目列在[待办事项](../../Backlog.md)。本次收尾执行了归档与 Git 发布检查。

## 玄隼 R5 照片还原（2026-12-04）

用户要求按[最初参考照片](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R1/Reference/UserReference.png)还原，范围限枪身槽（机匣、防尘盖、护木），保留 R2 原厂派生机瞄。未启动 PIE、未做游戏内实拍。

- **材质**：R4 把日光下的照片像素（112/124/135）直接写进了反照率，游戏里发浅灰蓝；原枪是哑光黑。R5 改为 Coat 52/55/60、ForeBand 37/39/43、Liner 31/33/36（sRGB），去掉内衬里绘制的反光。[生成脚本](../../../SourceAssets/AKM/BlackFalconR5/Surface/surfaces.py)
- **机匣与防尘盖**：参考照拍的是枪的右侧（-x）。R1–R4 把仿射击选择杆做在左侧，与照片镜像，R5 已移除。防尘盖按照片重建：全长皮卡汀尼导轨座、后端 45° 斜面、肩部倒角、侧面暗槽、带射击选择杆缺口的阶梯接缝；右侧在抛壳口处抬高下沿，露出会动的原厂枪机与拉机柄。照门座两侧加裙板，让导轨线从防尘盖连贯到护木，照门顶部与表尺继续外露。两侧加弹匣导向椭圆压坑与弹匣井加强带。原厂铆钉头与右侧射击选择杆本来就凸出蒙皮，位置与照片相差约 0.6 cm 以内，直接保留。[建模脚本](../../../SourceAssets/AKM/BlackFalconR5/Geometry/build.py)
- **已知偏差**：导轨顶保持在 9.76（光学镜座高度），比照片低约 0.8 cm；照片里的 “PS-1” 圆钮是后装拉机柄，游戏沿用会动的原厂拉机柄，未做静态件；左侧、底面和被镜/灯遮挡的顶部为推断。
- **R5.1（同日，叠加第二张实战照片 [FieldReference.jpg](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R5/Reference/FieldReference.jpg)）**：防尘盖侧面暗带改为贯通的深槽（0.3 cm），在射击选择杆缺口前端 45° 上提并走在抛壳口上方；护木用 R4 配方重建，去掉 R4 把照片遮挡读成的肩线下凹、后部波浪折线和窗内“缎面褶皱”假反光，上斜面变为直线，窗、槽、孔位仍按 R3 标点。网格 65,038 三角形，视线间隙 0.91。新增对照 `R5_1_vs_Photo.jpg`、`R5_1_vs_FieldPhoto.jpg`。
- **正式资产**：当前为 R5.7 发布（stage `206a4bb6`，4 级 LOD：LOD0 `109,647` / LOD1 `49,342` / LOD2 `19,737` / LOD3 `8,771`），槽序与 R4 一致；视线间隙按三角面采样 0.64。
- **R5.5 现代战术枪身（2026-12-04/05）**：枪匠显示名「玄隼」改为「现代战术枪身」（选项 ID 仍为 `black_falcon_chassis`，旧存档不变）；被动 `recoil_mult 0.8 / stability_mult 1.1 / ads_percent -0.15 / range_mult 1.15`（后坐力-20%、稳定性+10%、开镜耗时-15%、有效射程+15%），由现有通用数值管线读取。模型新增护木下方整条皮卡汀尼导轨（y 23–47，齿面 z 0.76）与右侧短导轨（y 38–46，齿面 x −3.09）。代码：AKM 两个战术槽（`tactical` / `tactical_secondary`）仿 M24 先进枪机改为「需先安装现代战术枪身」才可选，换下枪身时自动卸下并提示，旧存档无此枪身时规范化剥离；装上后主战术槽挂下导轨前段、副战术槽挂右侧导轨，改用平面夹座的 M4 DualFit 灯/激光/祝福激光网格，激光发射点与 AimGuide 随挂件旋转、射线仍沿瞄准轴，腰射/ADS 归零、激光优先级、第三人称与联机沿用同一挂点。改动文件与挂点数值见 [modern-chassis-code-changes.md](modern-chassis-code-changes.md)。
- **R5.6 前握把贴轨与左手整臂适配（2026-12-05）**：原厂 4 款带木护木转接导轨的前握把（`vertical / tactical_vertical / canted / prism`）另建黑隼专属贴轨网格 `/Game/Weapons/AKMBlackFalcon/R5/Grips/SM_AKM_BF_*`（精确去除 324 三角形木护木转接座并下移 `-1.10 cm` 直接夹紧/贴齐 `LowerRailFaceZ=0.76`，保留材质与 3 级 LOD），`angled`（`SM_ResonanceGrip`）无转接座由 `FitForegrip` 下移 `-2.14 cm` 贴齐 z 0.76；原厂握把与已认可动画/配置零改动。同步生成 4 份黑隼专属 120 Hz 左手整臂配置 `/Game/Weapons/AKMBlackFalcon/R5/GripProfiles/DA_BF_{vertical,canted,prism,angled}`（`ArmHinge55` 整臂求解，距握点 `0.5–8.0 cm` 淡出保留弹匣/弹鼓/枪机/冲刺循环接触；52 条动作肩位移 `0`、骨长差 `0`、指骨差 `0`、导轨穿模顶点 `0`），在 `WeaponGripProfileFor` 按黑隼安装态自动切换（覆盖 1P、冲刺、近战与 3P 复制）；裸护木 `base/drum` 实拍已贴合未改。`FPSGAMEEditor` 编译通过（`build-editor-r5.log`）；UE 5.8 D3D12 离屏实拍 6 组×3 视角核对见 [R5_6_GripsAndHands](F:/FPSGAMEData/ArtReviews/AKMBlackFalcon/R5_PhotoMatch/R5_6_GripsAndHands/)；安装回执与 SHA-256 见 [ue_install.json](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R5_Grips/Receipts/ue_install.json)（作者脚本 [Grips](../../../SourceAssets/AKM/BlackFalconR5/Grips/)；NAS 待备份）。未测：PIE 实机改造台锁定/卸件提示、旧档剥离、四类换弹/冲刺/近战连续播放、灯/激光归零、3P/联机、武器图标。
- **R5.7 联机与性能收口（2026-12-05）**：补齐 `FPSPlayerBodyEquipment` AKM 部件稳定排序与卸载清 `StaticMesh`（修复联机远端看不到激光与 3P 残影风险）、`SetGunsmithTactical` AKM `MountReady` 兜底、图标预加载 M4 战术件材质、3P 子附件 RT/Lumen/DF 剔除、远端 3P 手电去动态 VSM 阴影、`DA_BF_*` 按需懒加载，并为 `SM_AKM_BlackFalcon_Exterior` 隔离发布 4 级距离 LOD（stage `206a4bb6`，SHA-256 `4ff11114...`），同步刷新 `local-assets.json`；`FPSGAMEEditor` 编译通过（`build-editor-r57.log`）。详情见 [modern-chassis-code-changes.md](modern-chassis-code-changes.md)。
- **R5.7 收尾归档（2026-12-05）**：本轮一次性工作文件、构建日志、检测截图（167 PNG / 22 JPG / 0 GIF）、11 个退役导入批次及现役批次隔离宿主/日志共 **1,229 个文件（793,179,736 B）** 经逐文件 SHA-256 校验移入 D/F 盘 `trash/AKMModernChassisCloseout20261205/`（0 联接）；恢复指南与逐文件清单见 [RESTORE.md](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261205/RESTORE.md) · [summary.json](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261205/summary.json) · [all-files.jsonl.gz](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261205/all-files.jsonl.gz)。经验已沉淀至 `ue5-weapon-workflow`、`ue5-fps-arms-animation`、`ue5-multiplayer-netcode` 与 `ue5-performance-packaging`。
- **R5.4 护木上方圆弧流线结构（同日）**：上斜带与顶冠改为笔直平行（R4 在 u 240–258 把上带收窄到 1.48，并按照片 1 被瞄具、战术灯遮挡处起伏顶线），前端只保留一段从 u 352 开始的圆滑收头（原从 u 317 起坡）；上带、肩台、顶冠、前端面统一为护木阳极铝（R4 用较暗的缎面带色，与侧面不同材质）；护木与防尘盖导轨的圆润“鳞片”齿换成 1.0 cm 节距、平顶 45° 倒角的皮卡汀尼齿，防尘盖齿顶仍为 9.76（光学镜座高度）。对比图 `R5_3_handguard_*_before.png` / `R5_4_handguard_*.png`。
- **R5.3 材质与散热孔（同日）**：材质 `r5.3-procedural-black` 改为程序化、可平铺的分族微表面，不烘焙光照——机匣/防尘盖 `BF_Coat` 哑光陶瓷涂层细颗粒（粗糙度 0.62）；护木改用 `BF_Steel` 槽（R5 覆盖 `MI_BF_Steel_R5`，R1 共享实例不动）做黑色硬质阳极铝（金属、沿枪轴极细加工纹、粗糙度 0.40）；导轨/槽壁 `BF_ForeBand` 缎面 0.46；孔后衬与槽底 `BF_Liner` 暗钢 0.36。散热孔：护木壁厚由 0.15–0.17 cm 加到 0.22–0.30 cm，每个 M-LOK 窗、下排长槽、圆孔加约 0.6 mm 45° 倒角和直壁；孔后衬由 R4 手绘反光改为正对窗排的圆管凸起（真实光照下读成枪管/活塞）；机匣部件贴图密度与护木统一（×2.6），椭圆压坑与选择杆缺口底改用暗钢衬。自检中发现并修正：R4 配方里 70 个外皮三角面朝内（游戏中是小破洞），以及长扇形三角在 UE 中产生的放射状暗纹——改为均匀加点三角化并全部按解析曲面写法线。UE 5.8 D3D12 复拍：[ue5_d3d12_r53](F:/FPSGAMEData/ArtReviews/AKMBlackFalcon/R5_PhotoMatch/ue5_d3d12_r53/)。代价：三角形由 6.5 万增至 10.4 万。
- **R5.2 自检修正（同日）**：用「原厂枪红 / 外壳灰」可见性渲染逐面核对，发现并修正三处：① 外壳侧板 2.07 低于原厂机匣上沿 2.131，原厂表面从侧板和防尘盖槽底透出 → 侧板外推到 2.15、防尘盖半宽 2.22、槽底起点抬到原厂防尘盖收窄处（Z 7.48）；② 防尘盖底面横跨抛壳口，挡住原厂枪机 → 底面改在抛壳口上沿闭合；③ 右侧照门座裙板遮住原厂拉机柄（Y 16.5–19.5）→ 右裙板从 Y 19.7 开始。被侧板盖住的扳机销铆钉改为外壳自带。修正后左侧只露出原厂铆钉，右侧露出保险杆、抛壳口内枪机与拉机柄。UE 5.8 D3D12 离屏实拍（空场景，原厂 AKM 按 WPN_root 对位）确认材质绑定、哑光黑与无破面：[ue5_d3d12](F:/FPSGAMEData/ArtReviews/AKMBlackFalcon/R5_PhotoMatch/ue5_d3d12/)。未测：枪匠台瞄具上导轨的贴合、开火时枪机运动、联机与 PIE。[发布回执](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R5_Release/published.json) · [网格检查](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R5_Release/mesh-check.json) · [图标回执](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R5_Release/icon.json)。发布前的 R4 网格与图标备份在 [R5_Release/Before](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R5_Release/Before/)，回退时把该网格拷回原包路径即可（R4 材质包未删除）。
- **制作源与审查图**：母版、FBX、GLB、贴图在[R5 制作目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R5)；导入与发布脚本在 [BlackFalconR5](../../../SourceAssets/AKM/BlackFalconR5)；照片同尺度对照在 [ArtReviews/AKMBlackFalcon/R5_PhotoMatch](F:/FPSGAMEData/ArtReviews/AKMBlackFalcon/R5_PhotoMatch/)（Blender 渲染，非游戏实拍；NAS 待备份）。

## 2026-12-04 设计优化评审

仅出概念图与建议，未改正式网格、材质或数值。现状图用 Blender 5.1 Cycles 渲染 R19 / R4 的 GLB 母版，脚本与日志在 [Work/AKMLegendaryDesignReview20261204](../../../Work/AKMLegendaryDesignReview20261204/)；对照表、现状渲染与两张优化概念图归入 [ArtReviews/AKMLegendaryBodies/DesignReview20261204](F:/FPSGAMEData/ArtReviews/AKMLegendaryBodies/DesignReview20261204/)（NAS 待备份）。

## 本机资产与恢复

[资产清单](local-assets.json)记录项目 `Content/` 下两款枪身的专属 UE 包和物品图标，含相对路径、字节数和 SHA-256。还原游戏外观时需同时保留项目已有的原厂枪械、镜具、握把与特效等共享依赖。

- 玄隼的可编辑母版、最终 FBX、内嵌 PBR 的 GLB 和纹理保存在[制作目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R4)。R4 发布回执记录各材质及替换前的网格，图标恢复对应[图标回执](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/R4_Release/icon.json)。
- 赤脊的制作源分别在 [R19 枪身](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R19_RailFit)和 [R20 镜座](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R20_ReceiverFit/PSO)。材质用到的概念源图、制作所需的中间母版与授权资产保留在本机。

## 公开仓库

两款游戏枪身的枪匠选项、装配与外观消费者，以及赤脊的数值、开火表现和火球触发改动按功能发布。公开版的角色宿主仍使用合并文件，接入点和专用服宿主的补丁前置见[运行时清单与接入说明](Integration/README.md)。

制作配方从[玄隼 R4](../../../SourceAssets/AKM/BlackFalconR4)、[赤脊 R19](../../../SourceAssets/AKM/IronSturgeonR19)与[R20 镜座](../../../SourceAssets/AKM/IronSturgeonR20/PSO)进入，随附所需的前版制作模块。重建需要本机作者母版、原始参考与授权游戏资产、Blender 和 UE 工具链。参考照片、模型、纹理、图标、隔离宿主和检测画面在本机保存。

两处 SKILL 记录了局部参考图有遮挡时的外形判断，以及用同一机位区分轮廓、漆面和内衬问题的方法。[模型制作](../../../skills/_shared/asset-model-workflow/references/blender-hardsurface-checklist.md) · [武器外观](../../../skills/_shared/ue5-weapon-workflow/references/weapon-finish.md)

## 退役材料与截图

两款枪身的迭代产物共 65,422 个普通文件，逻辑大小 26,691,316,415 字节。其中包括 396 张 PNG、45 张 JPG（含五张退役设计图）、被替代的导出和隔离构建宿主。本批 GIF 数量为 0。1,743 个目录联接另存为可重建的目标记录。D、F 盘分别使用本卷的 `trash/AKMLegendaryBodiesCloseout20261203/`，保留原相对路径。文件移动前后已校验 SHA-256。

历史交付回执保留拍摄当时的路径。需要取回某张截图时，用本机逐文件清单定位，按散列恢复；正式模型和图标继续从制作索引访问。[恢复说明](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261203/RESTORE.md) · [逐文件清单](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261203/all-files.jsonl.gz) · [归档回执](F:/FPSGAMEData/ArtProduction/AKMBlackFalcon/ConversationCloseout20261203/summary.json)
