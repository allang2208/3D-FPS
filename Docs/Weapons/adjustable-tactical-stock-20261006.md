# 可调式战术后托：模型、数值与枪械接入

用户于 2026-10-06 要求使用朴实名称并开始建模。现名为「可调式战术后托」，传说品质、红色卡片身份保留。设计参考为 `SourceAssets/LegendaryStock20261006/Design/concept-02.png`；原图内旧标题作为设计历史保留，当前模型、制作记录和 UE 元数据均使用新名。

## 已制作并保存

- 可编辑源：`SourceAssets/LegendaryStock20261006/Model/TacticalStock_Editable.blend`，内嵌贴图，按托架／接座／贴腮／肩垫／控制件分组。
- 通用交换件：同目录 `TacticalStock_Assembly.glb`。
- FBX：`SourceAssets/LegendaryStock20261006/Exports/` 内完整后托及五个分件，共六个文件。
- 表面：深灰涂层、聚合物、橡胶、香槟金、钢件和暗红饰片六种材质；三组原创 1024×1024 法线／ORM 贴图，共六张。微观表面由程序制作，未复制品牌素材或现成后托网格。
- UE 目标：`/Game/Weapons/LegendaryStock20261006/Models`、`Materials`、`Textures`；本轮通过已运行编辑器的互斥桥执行导入并保存，共六个网格、六种材质、六张贴图。
- 保存回执：`SourceAssets/LegendaryStock20261006/import-receipt.json`，最终状态为 `six_meshes_six_materials_six_textures_saved`。

保留认可图的连续贴腮、三角镂空、窄金属收边和宽橡胶肩垫。镂空由实体拓扑形成；前端接座封闭，肩垫有实体厚度和横向防滑纹。参考图未展示的背面与底面由本次建模补充，不称为已有多视图的精确还原。

## 作者及后续装配约定

Blender 使用米，UE 导入为厘米；前向为 +X，后托沿 -X 延伸。原点位于前端接座的接触面；所有 FBX 使用相同局部坐标，分件重组时不需要再次加偏移。模型含 Mount／Forward／CheekRest／ShoulderContact 作者标记；后两者为后续装配参考点，不代替具体枪械与手臂接触标定。

V3 整体作者网格为 98,454 个三角形；分件为 Body 21,934、Mount 1,976、CheekRest 25,544、ButtPad 41,556、Controls 7,444。新增截面用于肩垫、背板和相邻托架共用的纵向凹弧，避免长直边跨过曲面。V2 为 75,160 个三角形，V1 为 40,020 个三角形。完整件与分件是两种装配选择，不能同时显示造成重复。此为近景模型制作统计，不是性能测量；未自动减面或进行性能测试。

法线源为 OpenGL 方向，UE 导入开启绿色通道翻转；ORM 为线性纹理。材质保留 WeaponWetness 参数，默认干燥。全部实体使用单面不透明材质。

已完成模型、数值及下述九把枪的专用适配、原厂后托替换逻辑和运行时目录接入。贴腮与长度控制件保留几何结构，尚未制作玩家可操作的调节功能或调节动作。

## 数值定义（2026-10-06）

用户授权设置数值，定位为偏重开镜射击的通用传说后托：

| 属性 | 变化 | stats |
| --- | --- | --- |
| 后坐力指数 | 降低 35% | `recoil_mult: 0.65` |
| 枪械稳定性 | 提高 30% | `stability_mult: 1.3` |
| 开镜耗时 | 减少 10% | `ads_percent: -0.1` |
| 腰射散布系数 | 增加 15% | `hip_spread_mult: 1.15` |

原有高性能后托为后坐力降低 20%、稳定性提高 15%、腰射散布减少 30%；本款提高开镜射击的收益，以腰射表现作为取舍。数值按当前 `GunsmithSystem.cpp::Calculate` 口径记录：开镜为耗时百分比，不是固定毫秒；稳定性为倍率，不是额外 30 点，最终仍受现有评分范围限制。伤害、射速、容量、换弹和射程不增加新修正。

唯一作者数值定义为 `SourceAssets/LegendaryStock20261006/attachment-definition.json`，`option` 使用现有枪匠的 id／name／description／effects／stats 结构，由 `install_catalog.py` 写入活动目录 `Content/ColdSteelData/gunsmith.json`。说明只描述造型和结构，增减由 stats 与对应 effects 表达；后续建模重生成会读取此定义，避免丢失已设数值。

当前运行时的 `common_options` 会无条件为全部武器开放对应槽位；本款只写入九把已适配武器的 stock 选项，没有修改公共 stock。手枪及 ASH12 等一体式后托宿主不开放此改造。

## 枪械接入（2026-10-06）

稳定 ID 为 `legendary_adjustable_tactical_stock`；九把枪共用名称、传说红卡身份、属性及图标，各自加载专用网格：

| 枪械 | 武器定义 | Fitted 网格 |
| --- | --- | --- |
| M4A1 | `ue_m4a1` | `SM_TacticalStock_M4` |
| AKM | `ue_akm` | `SM_TacticalStock_AKM` |
| QBZ191 | `ue_qbz191` | `SM_TacticalStock_QBZ191` |
| M16 | `ue_m16a2` | `SM_TacticalStock_M16` |
| A762 | `ue_a762` | `SM_TacticalStock_A762` |
| SVD | `ue_svd` | `SM_TacticalStock_SVD` |
| PKM | `ue_pkm_lowpoly` | `SM_TacticalStock_PKM` |
| LMG201 | `ue_lmg201` | `SM_TacticalStock_LMG201` |
| HK416 | `ue_hk416` | `SM_TacticalStock_HK416` |

九个网格已保存至 `/Game/Weapons/LegendaryStock20261006/Fitted`。从各枪现有可用后托提取前端实际接触接口，保留约 15–20 mm 接口段，截面封口后以约 10 mm 实体过渡接座连接新后托。旧后托后部不保留，新后托主体不按枪械任意缩放；可编辑源及 FBX 在 `SourceAssets/LegendaryStock20261006/Integration/Editable` 和 `Integration/Exports`，具体文件以 `fitted-models.json` 为准。

适配网格使用各枪 `WPN_root` 的物理厘米坐标，运行时挂接根骨并以 0.01 倍抵消这些宿主的 FBX 根骨百倍缩放；HK416 在制作阶段转换其原有参考坐标。选择时隐藏原厂后托材质段，切换其他后托继续使用既有恢复路径。

`SkeletonStockVisual.cpp::SetGunsmithStock` 接入共用装配入口，覆盖持枪、枪匠预览、背包武器图及掉落武器的现有调用链。`LegendaryTacticalStock.h` 集中维护武器与网格映射，`ColdSteelIconResources.cpp` 提前加载对应网格。传说识别加入 `GunsmithModificationTier.h`，沿用现有红卡样式；存档沿用现有部件 ID 数据，不新增存档格式。`DefaultGame.ini` 已加入资产目录的烘焙引用。

配件图标根据实际模型轮廓制作，使用现有灰阶金属方框标准。运行时 PNG 为 `Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/stock_legendary_adjustable_tactical_stock.png`，UE 图标为 `/Game/Weapons/LegendaryStock20261006/Icons/T_TacticalStockIcon`。图标制作源、提示词及回执保存于 Integration。

后台导入已保存九个适配网格和图标，`FPSGAMEEditor` 与 `FPSGAME` Win64 Development 均构建成功。未启动交互编辑器或游戏，未进行游戏测试、验收截图或验收渲染；仅制作配件交付图标。实际持枪、装卸、存档与各视图表现由用户测试，不把构建及导入成功视为游戏验收通过。

交付回执位于 `SourceAssets/LegendaryStock20261006/Integration/`：`fitted-import-receipt.json`、`icon-import-receipt.json`、`catalog-install-receipt.json`、`native-build-receipt.json`。

## V2：按设定图细化线条与橡胶（2026-10-06）

用户指出整体线条和缓冲垫材质与设定图差距明显。本次继续使用 `Design/concept-02.png`，重制贴腮垫前高后收、下缘下沉的楔形截面；承托壳和香槟金收边沿同一条曲线衔接。托架轮廓与三角孔改为收拢的斜向线条，孔口使用实体圆角；后端改为三角饰片，缩小前端调节件，减少侧面的突起。

肩部缓冲垫改成连续的凸面厚胶体，端部前缘嵌入背板，背面横向防滑沟槽和内圈边界直接写入同一个封闭网格。贴腮垫增加沿下缘的模压接缝。橡胶 UV 改用截面周长与轴向距离展开，保持约 35 mm 的平铺尺度，避免旧逐面主轴投影在曲面转折处切换方向。

橡胶贴图使用原创不规则模压颗粒：约 0.55 mm 单元、细窄沟谷与较宽颗粒表面。法线、粗糙度与少量底色变化共用相同纹理；ORM 的 B 通道在此私有材质中承载底色颗粒系数，金属度由单独参数控制。橡胶为金属度 0、基础粗糙度 0.65、Specular 0.28，保留天气淋湿入口。托架完整涂层保持非金属，香槟金及裸钢饰件为金属度 1；微纹不改为低频脏污。

六个母版网格、六种材质、六张贴图及九个运行时适配网格沿现有资产路径更新；枪型接口、部件 ID、属性、装卸逻辑与存档格式保持原样。无需原生代码构建。共用改造图标以新版实际模型为轮廓，通过内置 imagegen 合成现有灰阶金属方框；制作源、成图和提示词位于 `RefinementV2/`，活动 PNG 键和 Texture2D 路径沿用上文。

V1 的源脚本、可编辑母版、导入记录及 UE 资产备份保存在 `SourceAssets/LegendaryStock20261006/RefinementV2/Before`。本轮模型／材质保存回执为 `RefinementV2/asset-install-receipt.json`，图标回执为 `RefinementV2/icon-import-receipt.json`。未运行游戏测试或验收渲染，视觉效果交由用户体验；图标制作画面不作为实机效果证明。

## V3：肩部接触面的纵向凹弧（2026-10-06）

用户在游戏截图圈出尾部缓冲垫，指出靠肩面应有内凹弧度。V2 的横截面虽已圆润，沿高度的接触线仍近直线；本版重做纵向弧线，中段向枪身方向内收，上下端保留圆润的包肩轮廓。设定图仍为 `Design/concept-02.png`，用户圈注存于 `RefinementV3/user-shoulder-curve-reference.png`。

橡胶肩垫、结构背板、香槟金包边、后端托架和三角饰片使用同一个局部曲率场，前端安装面保持原位。长直边补充沿高度的截面后再形成凹弧，避免弯曲橡胶而让硬背板仍跨成直线。横向防滑沟槽随整片肩垫变形，曲面 UV 的纵向距离重新按弧长展开，肩部接触作者标记同步移动。数值、材质配方、部件 ID 及九把枪的装配坐标不变。

本版继续更新六个母版及九个实装网格，并以新版实际模型更新一张共用灰阶改造图标。V2 源文件及 UE 资产备份在 `RefinementV3/Before`；模型保存与图标保存分别记录于 `RefinementV3/asset-install-receipt.json` 和 `RefinementV3/icon-import-receipt.json`，具体状态以回执为准。图标提示词为 `RefinementV3/icon-prompt.txt`，成图为 `RefinementV3/tactical-stock-framed-icon.png`，使用内置 imagegen 合成既有金属框。

未启动游戏、运行测试或制作验收渲染；图标源图属于交付图标的生产素材，不作为实机观感通过的证据。

## 重建入口

- 建模与导出：`Tools/Weapons/LegendaryStock20261006/author_model.py`，用 Blender 后台执行。
- 导入及保存：`Tools/Weapons/LegendaryStock20261006/import_background.ps1`。已有编辑器时使用现有桥；关闭时使用无界面 commandlet。两条路径共用批次互斥，不启动交互编辑器。
- UE 资产作者脚本：`Tools/Weapons/LegendaryStock20261006/import_model.py`。
- 逐枪适配：先通过 `run_asset_stage.ps1 -ScriptName export_fitting_sources.py` 导出已安装接口，再用 Blender 后台执行 `fit_models.py`，最后运行 `run_asset_stage.ps1 -ScriptName import_fitted.py` 保存新网格。
- 图标：`render_icon_source.py` 制作实际模型图标源，结合已保存提示词与框架参考生成成品；运行 `run_asset_stage.ps1 -ScriptName import_icon.py` 导入现有成品。
- 原生构建：`build_native.ps1` 依次构建 Editor 与 Game，不主动关闭或打开编辑器。
- 活动目录：构建与适配资产保存后执行 `install_catalog.py`，仅修改九个宿主的目标选项；安装前目录备份位于 `Integration/Before/gunsmith.json`。
- 当前 V5 材质、网格与图标更新：依次后台执行 `author_model.py`、`fit_models.py`、`render_icon_source.py`（合成灰阶方框图标并落盘 `Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/stock_legendary_adjustable_tactical_stock.png`），最后运行 `run_asset_stage.ps1 -ScriptName import_refinement.py`，单批次保存全部 28 份 UE 资产（母版表面/网格、九套运行网格与共用图标）；不必重新安装数值目录。

模型源、导出、材质和资产身份记录在 `SourceAssets/LegendaryStock20261006/authoring.json`；逐枪适配记录在 `Integration/fitted-models.json`。既有枪械网格和其他后托资产保持原样，新后托使用独立资产路径。

## HK416 接口位置微调（2026-10-08）

按用户当前游戏截图调整 HK416 的传说后托。旧适配取前端截面的包围范围中心，原装接口下方的定位键使该中心偏低；本次改用原装 `Stock_Stick_low` 缓冲管前端圆截面的轴心。后托主体在 `WPN_root` 的物理坐标中上移约 3.994 mm，横向修正约 0.017 mm；纵向位置、尺寸、原装接口前端保持原位，现有过渡段的后端同步对准后托接座。

`fit_models.py` 的 HK416 分支已使用这一原装轴心，新增 `--family HK416` 可只重建该枪并保留其他枪记录。实际运行网格继续使用 `/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_HK416`；后托母版、材质、数值及其他八把枪均未改动，无 C++ 变更。

备份、源接口测量和本次保存回执位于 `SourceAssets/LegendaryStock20261006/HK416Fit20261008/`；`import-receipt.json` 记录实际保存结果。未运行游戏、测试或验收渲染，微调后的游戏观感交由用户测试。

同日按用户要求对 HK416 非原厂改造件统一表面，本后托的石墨涂层、钢件、聚合物和橡胶接入 HK416 私有材质，香槟金与红色饰片保留。共用母版和其他枪的后托材质不改；标准导入器与本次接口微调导入器均恢复当前 HK416 绑定。制作和保存记录见 [HK416 改造件表面优化](hk416-accessory-finish-20261008.md)。

## V4：按原设计图重构三维体块与造型精修（2026-12-02）

用户反馈 V3 造型仍需改善并确认按原设定图 `Design/concept-02.png` 做忠实精修升级（方案 A）。本轮针对 V3 对比原图的 5 处主要差距完整重制母版网格与表面配方：

1. **收浅尾部肩垫弧度**：将 V3 过深的 17.5 mm C 形内弯改为克制的 `4.4 mm` 解剖学微凹弧（峰值位于肩窝中上段），后端托架、香槟金领圈、暗槽背板与厚实橡胶肩垫共用原生曲面脊线；补全上下圆顶封口并雕刻 17 道横向防滑肋条，消除尖角与顶面压痕。
2. **主体三维体块与双层阶梯镂空**：取消 V3 扁平直挤出板感，主托架按前后宽窄变化与多面倒角雕塑成型，三角镂空改为外圈 45° 大倒角凹槽 + 内圈圆角通孔的双层阶梯结构，并补齐中下腹斜向分模接缝与加厚下斜梁。
3. **前端一体化阶梯接座**：重塑三层阶梯收口与斜切暗灰过渡领圈，移除 V3 侧面外凸旋钮与底部突兀齿块，同时完整保留 `fit_models.py` 前端接口契约（`d=0.4..18.5 mm`、`y=±12.7 mm`、`z=-15.2..9.5 mm`），九枪适配无缝衔接。
4. **水平顶面贴腮与隐形托架**：压平并拉直贴腮垫顶面使其与肩垫顶部齐平，增加下缘车缝压槽与贴合型内嵌衬托，贴紧下方香槟金折线无外露灰框。
5. **连续三维香槟金包边与真内凹暗红铭片**：香槟金升级为跨越前端顶桥（带顶槽）、沿侧腹弯折加粗并在尾部无缝汇入包顶包底的弧形 Y 型领圈；尾部 Y 型领圈直接切削出 1.4 mm 真凹槽，嵌装暗灰衬底与深酒红三角铭片。PBR 材质同步收深石墨灰/橡胶/暗红明度并微调香槟金金属度对比。

V4 母版整体减至 80,326 个三角形（V3 为 98,454；分件 Body 2,955、Mount 1,775、CheekRest 31,500、ButtPad 41,236、Controls 2,860）。通过 `fit_models.py` 重建全部 9 把枪（`M4/AKM/QBZ191/M16/A762/SVD/PKM/LMG201/HK416`，保留 HK416 2026-10-08 原装缓冲管轴心校准与私有材质绑定），并按新版模型正交灰阶图更新共用金属方框图标。无 C++ 代码或属性数值变更，无需编译。

V3 完整源文件、脚本、旧图标及 28 份旧 UE 资产备份于 `SourceAssets/LegendaryStock20261006/RefinementV4/Before/`；一次性离线四视角检查图已归档至 `trash/SessionCleanup20261203/`，UE 后台资产保存回执与图标导入回执分别位于 `RefinementV4/asset-install-receipt.json` 与 `RefinementV4/icon-import-receipt.json`。未启动交互式 UE 编辑器、PIE 或实机测试（`runtime_tested=false`），游戏内实装观感交由用户验收。

## V5：全新写实特种紧凑骨架快调型重设（2026-12-02）

用户确认原设计图 `concept-02.png` 本身造型偏平滑科幻、缺乏真实机械可调结构感，重新生成三款写实战术/精密机械候选方案后，用户拍板采用 **方案 B · 特种紧凑骨架快调型**（正稿归档于 `Design/concept-v5-B.jpg`，未入选候选已迁入 `trash/SessionCleanup20261203/`），要求尽可能 100% 还原结构细节与材质处理。

本轮在 Blender 5.1 中从零高精度重建整套母版与程序 PBR 表面（完整保留 6 个既有材质槽名及 `fit_models.py` 前端接口契约，无 C++/数值变更）：

1. **前端快拆接座与螺纹螺母（`Mount`）**：八角倒角哑黑快锁接座、侧置 S 型快拆拨杆、亮钢下铰链销、6 道横纹深酒红阳极氧化保险锁片、4 槽扳手口城堡螺母与 5 圈 V 型缓冲管细螺纹；内嵌封闭接座基准芯无缝承接全部九把枪的过渡颈。
2. **丝绒阳极氧化缓冲管与外露钢齿窗（`Body`）**：`27.4 mm` 圆柱主轴、双侧浅铣平面与深药丸形调节视窗，窗内嵌装 6 齿拉丝精钢棘齿条；后端平滑过渡至带椭圆形防滑纹滑锁开关、顶部微槽与亮钢横销的斜切后壳。
3. **5 轴 CNC 熏铜钛合金镂空下骨架与快调拨柄（`Body` / `Controls`）**：按原稿逐点还原全套 CNC 阶梯倒角轻量化结构——前三角镂空、大型主弧形镂空、下斜梁双药丸长孔、后立柱竖向药丸孔、后上带暗衬套减重环、嵌入式不锈钢 QD 枪背带座、下缘副手托钩、3 颗沉头六角螺栓，以及主窗内带 6 道指腹防滑齿的铰接快调拨柄。
4. **一体成型颗粒聚合物贴腮垫（`CheekRest`）**：宽顶平滑拱面无缝包覆缓冲管双侧，切削贯通竖向高度调节槽（内见导轨条）、两侧双沉头内六角锁紧螺栓与正下方微雕深酒红竖向刻度线。
5. **人体工学横纹橡胶肩垫（`ButtPad`）**：暗灰阳极氧化铝合金背板 + 暗缝垫圈 + 厚实圆顶封口橡胶肩垫，带 `3.0 mm` 柔和解剖学肩窝微凹弧与 18 道横向防滑肋条。
6. **材质处理**：`Coating` 改为极细丝绒喷砂微法线消除橘皮感；`Rubber` 采用 `0.52 mm` 战术颗粒模压纹理；`Metal` 强化横向拉丝法线与粗糙度变化，呈现深熏铜钛青铜（`Stock_Champagne`）与亮拉丝精钢（`Stock_Steel`）的高对比军工质感；HK416 私有表面绑定由 `import_fitted.py` 自动恢复。

V5 母版整体为 122,074 个三角形（分件 `Body 28,552 / Mount 11,698 / CheekRest 36,712 / ButtPad 40,468 / Controls 4,644`），九枪适配网格 `124,202–127,408` 面（保留 HK416 原装缓冲管轴心校准），同步更新 1254×1254 RGBA 灰阶金属方框图标。全部 28 份 UE5 资产单批次无错保存，V4 全套源文件与 28 份旧 UE 资产备份于 `SourceAssets/LegendaryStock20261006/RefinementV5/Before/`，一次性离线 5 视角微距核形图已归档至 `trash/SessionCleanup20261203/`，保存回执见 `RefinementV5/asset-install-receipt.json` 与 `RefinementV5/icon-import-receipt.json`。未启动游戏测试或实机验收（`runtime_tested=false`）。

### V5 实装尺寸等比放大（`1.20×`，2026-12-02）

用户实机反馈 V5 后托模型偏小。对照实盘测量发现 V5 原版（`27.00 × 4.30 × 11.69 cm`）较 V3 原版（`27.98 × 4.79 × 13.09 cm`）、`qr_performance`（高 `13.96 cm`）、`core_stock`（高 `14.72 cm`）及 HK416 原厂后托（高 `~14.2 cm`）明显偏矮且缓冲管偏细。

本轮在 `author_model.py` 中以接座基准芯轴心 `(0, 0, -3.0 mm)` 为中心对 V5 母版执行 **`1.20×` 均匀等比放大**（保持 `Mount=(0,0,0)` 与全部圆孔/螺栓/棘齿比例零畸变，并同步放大曲面 UV 保持物理纹理颗粒尺寸），并在 `fit_models.py` 中将过渡颈截面按 `1.20×` 对齐至 `30.0 × 28.8 mm`、收紧过渡颈 `10 mm → 7 mm`，九把枪前端机匣接触面零偏移。通过新增轻量纯网格导入器 `Tools/Weapons/LegendaryStock20261006/import_meshes_only.py` 单批重导并保存全部 6 份母版网格与 9 份适配网格（保留既有 6 材质/6 贴图/图标及 HK416 私有材质绑定，无 C++ 或数值改动）：UE5 实盘包围盒验证母版 `32.40 × 5.16 × 14.03 cm`，九枪实装 `5.16 × 34.60–35.10 × 14.03 cm`。放大前清单备份于 `RefinementV5/Scale120_Before/`，最新保存与实盘包围盒回执更新于 `import-receipt.json`、`Integration/fitted-import-receipt.json` 与 `RefinementV5/asset-install-receipt.json`（`runtime_tested=false`）。

### V5 四级静态网格 LOD 优化（2026-12-03）

针对 V5 12 万面单 LOD 在 1P 渲染与高倍镜 PiP/3P 远处造成多余几何开销的问题，新增无头脚本 `Tools/Weapons/LegendaryStock20261006/add_stock_lods.py`，为 `SM_TacticalStock_Assembly` 及全部 9 套枪械适配后托统一生成 **4 级 LOD**（`100% / 35% / 12% / 4%`，约 `120k–123k → 4.8k–4.9k` 面，1P 近距零画质损失，中远距几何面数下降 65%–96%）。改前 10 份单 LOD `.uasset` 备份于 `F:/FPSGAMEData/ArtProduction/LegendaryStock20261006/BeforeLODs_20261203/`，更新回执位于 `SourceAssets/LegendaryStock20261006/RefinementV5/lod-update-receipt.json`。
