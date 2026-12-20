# S12K · 原厂外观概念 01 与左臂适配 R2

[S12K 全景红点与镜座游戏接入 Game R3](../Weapons/PanoramicRedDot_20261220/S12K_Game_R3/README.md) · 本批仅涉及 S12K，原镜体与镜座可回退。

[EOTH 全息镜当前分级](../Weapons/S12K_ASH12_ViewLOD_20261220/README.md)

[本轮武器联机与 LOD 收尾](../Weapons/WeaponSessionCloseout_20261220/README.md) · [现用双侧短轨及握把 R3](../Weapons/S12KDirectFit_20261220/README.md) · [双侧导轨与前握把排查 R1](../Weapons/S12KTacticalReview_20261220/README.md) · [现用普通与消音开火声 R1](ShotAudio_R1/README.md) · [正式声音包](../../Content/Weapons/Saiga12K/Shots_R1/)

[功能索引](../../Docs/Production/README.md) · [动作母版 R1](../S12K_AKM_20261219/README.md) · [正式动作](../../Content/Weapons/Saiga12K/AKM_R2/) · [R2 恢复版与回执](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/R2/R2.json)

## 现用版本 · Finish13 上盖高光与细纹 · 2026-12-20

[正式上盖材质实例](../../Content/Weapons/Saiga12K/Finish11/MI_Saiga12K_ReceiverCover.uasset) · [参数配方](Finish13/cover.json) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish13/) · [发布清单](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish13/published.json) · [Finish12 原包](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish13/Before/Weapons/Saiga12K/Finish11/MI_Saiga12K_ReceiverCover.uasset)

保留 Finish11 网格和 Finish12 的上盖主材质、底色、金属度及淋湿逻辑。只改 ReceiverCover 实例的五个标量。粗糙度 0.386 → 0.356，镜面反射 0.42 → 0.285，微法线增益 0.242 → 0.292，大尺度变化 0.032 → 0.026，轧制纹理变化 0.041 → 0.055。目标为收窄亮带、增强细纹并限制横斑。未另行截图或实机测试，下方对照页为历史版本。

D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。在 F 盘本批次 Native 内使用 stage.ps1 制作，主工程关闭后由 publish_closed.ps1 互斥发布。Saved 保存本版实例，Before 保留上版。NAS 待备份。回退到 Finish12 时在主编辑器关闭后从项目根执行 `pwsh -NoProfile -File Tools/S12K_GripR2_20261219/Finish13/publish_closed.ps1 -RestoreFinish12`，再退到更早版本时按下方顺序逐级回退。

## Finish12 上机匣 · 2026-12-20

[制作配方](Finish12/cover.json) · [脚本](Finish12/cover.py) · [专用主材质](../../Content/Weapons/Saiga12K/Finish12/M_S12K_StampedCover12.uasset) · [正式上盖实例](../../Content/Weapons/Saiga12K/Finish11/MI_Saiga12K_ReceiverCover.uasset) · [发布记录](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish12/published.json)

本轮用户持枪参考与 [V9 待机图](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game09/UE/S12K_V9_Idle.png) 的 RGB 逐像素一致。上盖引用现有 ReceiverCover 实例，沿用 Finish11 模型、连续弧面、手臂修形和其他分区。以 V9 的 Stamped07 表面和原色为基准，金属度保持 0.79，干燥基础粗糙度从 V9 的 0.349 调到 0.386。保留细颗粒和局部擦痕，大尺度变化仅影响亮带宽度，降低横斑，保留 WeaponWetness。使用 stage.ps1 在独立宿主编译并保存，主工程关闭后经互斥队列由 publish_closed.ps1 发布两个包。[Finish12 上盖同机位对照](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish12/S12K_Compare.html) 采用正式工程离屏截图，左图可切换 V9 与 Finish11。第一人称保留 76.1° 视场，另附同位置 45° [上盖近景](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish12/After/S12K_F12_Crown.png)。[截图脚本](Finish12/capture.ps1) 未启动 PIE。

- [源文件归档](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish12/) · [修改前原包](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish12/Before/Weapons/Saiga12K/Finish11/MI_Saiga12K_ReceiverCover.uasset) · [修改后原包](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish12/Saved/)。沿用 D:/FPS3D/FPSGAME/Content 到 F:/FPSGAMEData/Content 的目录联接，NAS 待备份。
- 运行中的主编辑器以项目桥的 `-PythonScript Tools/S12K_GripR2_20261219/Finish12/restore.py` 恢复 Finish11 原父材质和参数。若要求逐字节回退，在主编辑器关闭后从项目根执行 `pwsh -NoProfile -File Tools/S12K_GripR2_20261219/Finish12/restore_exact.ps1`。继续回退到 Finish10 及更早版本前请先恢复原包。新父材质保留，不覆盖共享材质。

## Finish11 前段和材质 · 2026-12-20

[同机位对照与设计图](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/S12K_Compare.html) · [正式模型](../../Content/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset) · [专用材质](../../Content/Weapons/Saiga12K/Finish11/) · [最终发布清单](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish11/published.json) · [上盖修订与回退清单](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish10/published.json)

### 取形和表面

- 上盖原来的长三角面混入了窗口折边的顶点法线。按 Photo09 的曲线重新分段，分开处理弧顶、侧壁和折边。右侧平面选区中，最大法线偏角由 35.62° 降到 0°，见 [几何记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish10/normals.json)。枪托、护木和后握把沿用 V9 的握持位置，取回母版的曲面法线。
- 删除底色与粗糙度叠加的大尺度斑纹。专用材质复用 WeaponSurface 的细颗粒贴图，分别控制钢件、聚合物和橡胶的粗糙度、反射和微法线。保留有实际接触位置的轻微擦痕。
- 前段从 [Photo09 场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo09/S12K_Photo09.blend) 和 [护木母版视图](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Foreend08.png) 取形。圆筒、环口、瞄准条和支撑保留原来的外形位置。连续横纹和支撑恢复倒角与侧壁。按附近实际网格离线求局部遮蔽，写入前段顶点的 UV1.y 负值区。正值区继续供保险弧形磨痕使用。见 [前段数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish11/front.json)。
- 护木两面各保留 641 个菱纹尖端的握持坐标，调整下缘被盖住的部分。压低内衬并分离底面法线，见 [护木记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish11/bed.json)。制作顺序为 `front.py`、`bind.py`、`stage.ps1 materials`、`stage.ps1 model`，保留首轮模型与发布清单到 `RibPass`，再执行 `bed.py` 与 `stage.ps1 model`。`install.ps1` 只接受原有或已登记的发布版本。
- 沿用原有枪身包、手臂 21 组修形、AKM_R2 动作、握点、枪机、防尘挡片、改造挂点和弹匣切换逻辑。未改玩法源码和其他枪械，不需要打包独立 EXE。

### UE 截图

[瞄准条与护木](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/After/S12K_F11_Foreend.png) · [设计图角度](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/After/S12K_F11_Forelight2.png) · [上盖](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/After/S12K_F11_Receiver.png) · [左侧座](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/After/S12K_F11_LeftDetail.png) · [持枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/After/S12K_F11_Idle.png) · [检视角度](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/After/S12K_F11_Inspect.png)

Before 为原 V9 截图，Intermediate 为首次修复的 Finish10，After 为最终版。对照图均为直接输出的 UE 原图。使用原来的 Saiga12KSurfaceReview 和摄影场景脚本，补充的 Forelight2 机位参考 Blender 镜头，隐藏手臂并单独布光。镜头、布光和渲染管线差异使 Blender 与 UE 不会逐像素一致。UE 截图中枪体三角面数由 149,418 增至 181,862。未启动 PIE 或进行玩法、帧率测试。可查阅[同机位亮度记录](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish11/same_view.json)。

### 恢复

D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。D 盘同条目的 [Finish10](Finish10/) 和 [Finish11](Finish11/) 为制作脚本，Work 下同名子目录为临时文件。F 盘 [Finish10 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish10/) 和 [Finish11 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish11/) 分别保留法线与前段数据。ArtProduction 同批次 Before 各保留上一版，Native/Content 为发布源。NAS 待备份。

在工程根目录执行以下命令可逐级回退。主编辑器须未持有该包。脚本会保留各版专用材质和其他并行修改。

1. `pwsh -NoProfile -File Tools/S12K_GripR2_20261219/Finish11/install.ps1 -RestoreFinish10` 回到用户圈出前段时的首次修复版。
2. `pwsh -NoProfile -File Tools/S12K_GripR2_20261219/Finish10/install.ps1 -RestoreV9` 回到修复前的 V9。
3. 如需再退至 V7，才使用下方历史记录中的 Game09 回退命令。重新发布时按版本正序执行相应 install.ps1，不加回退参数。


## 历史游戏版本 · S12K V9 · 2026-12-20

[正式骨骼网格](../../Content/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset) · [11 个分区材质实例](../../Content/Weapons/Saiga12K/Photo09/) · [Game09 发布清单](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game09/published.json) · [V7 原包](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game09/Before/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset) · [制作与回退入口](Game09/install.ps1)

用户确认 V9 外观并要求替换现用 V7，保留回退版本。正式包仍使用 /Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny。D:/FPS3D/FPSGAME/Content 联接到 F:/FPSGAMEData/Content。原 AKM_R2 的六套 192 段动作、弹匣与弹鼓、枪机和防尘挡片、配件选择和挂点均沿用。保留 21 组手臂修形和原有材质槽。仅发布模型与 11 个新实例，沿用已修正的 ReceiverSM6 母材质。制作宿主在 DX12 SM6 下编译材质并保存模型，未修改玩法代码或编译独立游戏。未运行 PIE、游戏、联机或视觉验收。

从 [Photo09 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo09/S12K_Photo09.blend) 提取左右机匣、侧座、上盖、护木、后握把、后托和枪管外观。压缩细小紧固件、刻字和重复压纹，保留侧座主体轮廓、圆弧和中央凹孔。按上一版已保存的左臂姿势生成护木接触约束。导出替换区共 104,978 个三角面，不含保留的手臂和活动件。材质与细节为游戏用近似表现，前一批 Blender 图片只展示母版。

### V9 正式模型截图 · 2026-12-20

[左侧座](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game09/UE/S12K_V9_LeftDetail.png) · [左侧全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game09/UE/S12K_V9_LeftStudio.png) · [右侧全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game09/UE/S12K_V9_RightStudio.png) · [持枪视角](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game09/UE/S12K_V9_Idle.png) · [枪匠布光机匣](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game09/UE/S12K_V9_Receiver.png) · [枪匠布光护木](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game09/UE/S12K_V9_Foreend.png)

Saiga12KSurfaceReview 使用枪匠灯光，[临时摄影场景](Game09/screenshots.py) 提供补光近照和持枪构图。均取自 UE 正式模型，不代表 PIE 画面。输出位于上面的 Game09/UE，日志在 Work/S12K_GripR2_20261219/Game09/UE，未改动正式资产。

### 恢复和制作

- 在主编辑器关闭且没有加载正式包的任务时，于工程根目录运行 `pwsh -NoProfile -File Tools/S12K_GripR2_20261219/Game09/install.ps1 -RestoreV7`，恢复 V7 原模型。V7 的母材质、实例和动作均保留在原处。省略 `-RestoreV7` 可重新接入本次 V9。发布程序遇到其他版本会中止，不会覆盖后续修改。
- [独立制作宿主与回执](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game09/) 下的 Before 存放原包，Native/Content 保留本次输出。材料编译和网格保存记录分别见 materials.log 与 model.log。制作源、接触调整后的数据与脚本快照保存在 [Game09 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Game09/)。D 盘脚本入口为 Tools/S12K_GripR2_20261219/Game09，临时工作目录为 Work/S12K_GripR2_20261219/Game09。NAS 待备份。

以下照片、动作采样和实机版本说明按各历史批次留存。

## V9 左侧机匣侧座 · 2026-12-20

[同机位滑动对照](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo09/S12K_Compare_V8_V9.html) · [第一人称检视](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo09/S12K_Inspect09.png) · [正侧面](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo09/S12K_Side09.png) · [斜下方](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo09/S12K_Close09.png) · [左机匣](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo09/S12K_Detail09.png) · [全枪左侧](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo09/S12K_Left09.png)

在 V8 可编辑场景的独立副本上，参照 [Saiga-12K 机匣实拍](https://tempgun.ru/upload/iblock/301/whh7kpb9izere1yyh8m9p11uu25cx6r4.jpg) 重塑左侧座。原有四片及其亮线改成一个主体，配合两端圆头、中央内凹暗面和下方两处浅圆印。轮廓和深度依据照片推定，仅作游戏外观。V8 检视、机匣和全枪左侧使用相同相机和布光，另设正侧面与低角度镜头。检视为 Blender 固定姿势渲染。未更改 UE 资产或动作，未进行游戏测试。

[制作脚本](Photo09/photo09.py) 从 Photo08 读取场景，使用 Blender 5.1 后台运行，参数为 `-- Inspect Side Close Detail Left`。工作文件在 D 盘 Work/S12K_GripR2_20261219/Photo09。F 盘存放 [V9 可编辑场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo09/S12K_Photo09.blend) 和 [恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo09/Photo09.json)。当前游戏沿用 V7 和 ReceiverSM6，NAS 待备份。

## V8 可编辑外观与双面预览 · 2026-12-20

[八张模型预览](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Review08.html) · [可编辑场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo08/S12K_Photo08.blend) · [版本记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo08/Photo08.json) · [建模与拍摄脚本](Photo08/photo08.py) · [姿势提取](Photo08/pose.py)

目前游戏继续使用 V7 和 ReceiverSM6 修复版。本次仅做独立 Blender 美术预览。以 V7 为位置和外形基准，保留保险拨杆、拉机柄、滑动挡片、扳机组和弯弹匣。重建机匣左右侧板、上盖、侧座、护木、顶部瞄准条、前段外壳、握把和枪托。高光和磨损使用独立的 Blender 材质。参考照片包含不同配置，保持项目的长护木、既有弯匣和拨杆下置姿态。标识、表面磨损和不可见部分为美术拟合。

- [左侧全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Left08.png) · [右侧全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Right08.png) 为 3840 × 1512，同焦距镜像布光。
- [持枪待机](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Idle08.png) · [检视左面](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Inspect08.png) · [检视右面](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Return08.png) 为 2880 × 1620。取此前导出的 V9 手臂和 AKM_R2 无握把待机及检视压缩姿势，固定帧摆拍。镜头、环境、手部材质与景深按展示需要设置，未加载游戏中的整套手臂修形或运行时叠加。
- [左机匣](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Detail08.png) · [右机匣](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_ReverseDetail08.png) · [护木](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo08/S12K_Foreend08.png) 分别展示两侧的独立造型、纹理和材质。

参考采用[左侧近照](https://tempgun.ru/upload/iblock/301/whh7kpb9izere1yyh8m9p11uu25cx6r4.jpg)、[左视轮廓](https://i3.guns.ru/forums/icons/forum_pictures/034250/34250628_15724.jpg)、[右视轮廓](https://i3.guns.ru/forums/icons/forum_pictures/034250/34250628_15706.jpg)和[右侧局部](https://i3.guns.ru/forums/icons/forum_pictures/034250/34250628_15741.jpg)。沿用的基础模型部件来源于 TastyTony 的 [Low-Poly Saiga 12k](https://sketchfab.com/3d-models/low-poly-saiga-12k-e9887136eaf14be396bdbea54f76ff3d)，采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。改动与范围见上文和[项目署名](../../SourceAssets/Saiga12K20261017/LICENSE-ATTRIBUTION.txt)。

制作脚本保存在 D 盘 Tools/S12K_GripR2_20261219/Photo08 下。临时文件在 Work/S12K_GripR2_20261219/Photo08。F 盘 Photo08 制作源保留所选姿势矩阵、脚本、日志和打包的 Blender 文件，打开默认展示左侧。建模脚本读取 Photo07，不回写旧版。用 Blender 5.1 后台执行 photo08.py，传入 -- Left Right Idle Inspect Return Detail ReverseDetail Foreend 可重出全部图。看图页与 PNG 放在同一目录。没有替换正式包、烘焙游戏贴图、更新运行骨架或进行 UE 运行验收。NAS 待备份。

## 已接入游戏 · V7 原厂模型与 AKM 全套动作 · 2026-12-19

[可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo07/S12K_Photo07.blend) · [游戏制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Game07/) · [游戏网格](../../Content/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset) · [材质](../../Content/Weapons/Saiga12K/Photo07/) · [原厂掉落弹匣](../../Content/Weapons/DroppedMagazines_20261218/SM_DropMag_saiga12k.uasset) · [动作](../../Content/Weapons/Saiga12K/AKM_R2/) · [游戏接入脚本](Game07/) · [弹匣交接](../../Source/FPSGAME/Weapons/M4DrumVisual.cpp)

用户选定 Photo07。保留现役枪械包名、骨架、现有附件槽和 V9 双臂 21 组修形。整合新版护木双面纹理、弯匣、机匣、保险拨杆、拉机柄及随动挡片。展示用高密度曲面已减面，Cycles 着色器按 UE 的枪械颗粒贴图和局部坐标重做。沿用现役枪管、枪托、后握把及扩容匣和弹鼓。枪机与挡片依照既有 WPN_bolt 轨道联动，保留原机匣根、击发、视角和开火节奏。

现役 AKM 动作以 S12K 的 AKM_R2 为入口，无握把、共振斜握、垂直、战术垂直、侧倾和棱镜各 32 段。91 段按 V7 重写，保留另 101 段。无握把重算掌指、松手与回握。8 发和 12 发独立握持锚点，空仓和非空仓按原时点交接，调整空仓拉栓拇指和侧向脱离。20 发弹鼓沿用原有双道具轨迹，保留第 45 帧交接。

### V7 母材质修复 · ReceiverSM6

[正式母材质](../../Content/Weapons/Saiga12K/Photo07/M_S12K_Stamped07.uasset) · [恢复回执](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07/ReceiverSM6/published.json) · [DX12 编译记录](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07/ReceiverSM6/compile_receiver_sm6.log) · [原包](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07/ReceiverSM6/Before/Weapons/Saiga12K/Photo07/M_S12K_Stamped07.uasset)

游戏日志显示 PCD3D_SM6 编译弧形磨痕节点时将 line 解析成 HLSL 修饰符，导致游戏回退到默认材质。已将这个变量及两处引用改为 arcDistance。保留共享 T_WS_Grain、八个材质实例、几何与动作。母材质和八个实例已用 DX12 SM6 完成编译，只发布了母材质，未运行实机验收。修复后的 [生成脚本](Game07/model.py) 在 [制作宿主](Game07/stage.ps1) 的 model 阶段启用 SM6。独立批次使用 [修复脚本](Game07/repair_receiver_sm6.py)、[材质编译](Game07/compile_receiver_sm6.py) 和 [单包发布](Game07/publish_receiver_sm6.ps1)。临时文件在 Work/S12K_GripR2_20261219/Game07/ReceiverSM6，F 盘制作源保留 Tools 和 ReceiverSM6 副本。NAS 待备份。

### 游戏动作排查范围

[压缩动作及接触](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game07/contact_final.json) · [冲刺混合](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game07/sprint_skin.json) · [取消与握鼓](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Game07/handoff.json)

UE 压缩动画以 120 Hz 取样。待机和瞄准持姿取首帧。重点动作按 10,238 个左手及手臂蒙皮顶点测量，其他动作使用间隔采样。接触数据里的几何距离以毫米计，正值表示有间隙。冲刺混合表的 depth_mm 符号相反。组合网格采用距离场估计，精度受离散网格和采样间隔限制。六套共 192 段在所测时点及部位未检出穿入。战术冲刺三档步幅、24 个循环相位，另测 8 个中止时点与 8 个步相，反向接续起点手腕位移为零。20 发非空仓和空仓新鼓握持段，左手相对弹鼓挂点的最大位置漂移小于 0.01 毫米。未实测 PIE、多人、各款手套与帧间画面。

### 本批制作和恢复

D 盘 Work/S12K_GripR2_20261219/Game07 为临时工作区。F 盘 [独立宿主及回执](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07/) 内 Native/Content 保留同包名制作副本。以 [发布清单](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07/published.json) 指定的 102 个包为准。回退按清单选取 Before/Weapons 下的原包及 Before/Source 内相应代码段，保留后来改动。After/Source 为本次源码快照。D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。已构建 [FPSGAMEEditor](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07/build_receipt.json)。NAS 待备份。

Game07 下的 export、bind 使用 V7 和采集到的正式姿势。stage.ps1 在独立宿主调用 capture、morph、model、sequences 和 readback，take_morphs 提取 FBX 修形，surfaces、anchors、box_fit、release 和 reseat 生成接触与动画。最终掉落网格使用 basis 和 drop 生成的显式切线。refresh、recheck 仅覆盖空仓退手和慢跑循环的增量。install.ps1 在互斥内发布。下方各轮概念图和 R2 数值为历史记录。

## 写实外观提案 07 · 拨片折边与机匣压印

[同机位滑动对照](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo07/S12K_Lever_V6_V7.html) · [枪机后退](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo07/S12K_Lever07.png) · [折边低角度](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo07/S12K_Fold07.png) · [闭合视角](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo07/S12K_Closed07.png) · [4K 全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo07/S12K_Factory07.png) · [可编辑场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo07/S12K_Photo07.blend) · [恢复记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo07/Photo07.json)

参照 [机匣局部实拍](https://www.rangersport.at/upload/20241218160758-6466-1200-675.webp) 和 [右侧全貌](https://sayga.kz/images/thumbnails/1624/1329/detailed/47/4.jpg)，把 V6 单独叠放的下沿和拨杆主片改成一张连续网格，调整前端浅压印和长压筋。机匣使用深色颗粒漆面、弧形擦痕、浅圆印、前排圆头铆钉和暗色标识。近照中可见的 SAIGA-12K 字样仅用于展示，保留游戏下置姿态。用同一动画父节点带动圆角拉机柄外观，保留原枪机和防尘挡片曲线。各参考照片为不同配置，遮挡处外形、厚度和材质均为目测拟合。

[场景制作脚本](photo07.py) 读取 Photo06 的独立副本，输出到 F 盘 Photo07 制作源和审阅目录。[对照页脚本](lever07_review.py) 封装第 65 帧的两张原始渲染。临时文件在 D 盘 Work/S12K_GripR2_20261219/Photo07。恢复时直接打开打包的场景即可。仅用于美术评审，未替换 UE 资产，未进行游戏测试。

## 写实外观提案 06 · 右侧保险拨杆

[滑动对照](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo06/S12K_Lever_V5_V6.html) · [调整前](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo06/S12K_Lever05.png) · [调整后](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo06/S12K_Lever06.png) · [折边斜视](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo06/S12K_Fold06.png) · [枪机闭合](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo06/S12K_Closed06.png) · [4K 全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo06/S12K_Factory06.png) · [可编辑模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo06/S12K_Photo06.blend)

在 Photo05 的独立场景副本中重做红圈区域。根据 [Saiga-12K 实物右侧](https://sayga.kz/images/thumbnails/1624/1329/detailed/47/4.jpg) 和 [Saiga-12 机匣斜视](https://image.invaluable.com/housePhotos/bradfordsauction/35/715335/H22021-L275864846.jpg) 的可见外形，保留项目的下置展示姿态。原有两套重叠轴头、厚片、装饰齿和高亮垫圈在 V6 中停用。以连续的压筋曲面、圆形轴头、外翻拨片、压印以及低反光圆头铆钉表现冲压件的层次。重新分隔原有 S12K 型号文字和保险标记。新旧两次渲染使用相同相机、光线、画幅和第 65 帧姿势。

[重建脚本](photo06.py) 从 Photo05 开始，仅调整 V6 展示件。版本间切换使用 [对照页脚本](lever_review.py) 封装两张原始渲染图。以照片估计外形和相对比例，未增加保险操作、未修改枪机或防尘挡片曲线。未替换 UE 游戏资产，未实机测试。D 盘 Work/S12K_GripR2_20261219/Photo06 保留临时文件，F 盘 Photo06 目录保留制作源与渲染。NAS 待备份。

## 写实外观提案 05 · 机匣窗口与随动挡片

[4K 全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo05/S12K_Factory05.png) · [挡片近景](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo05/S12K_Shade05.png) · [闭合](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo05/S12K_Closed05.png) · [拉栓后退](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo05/S12K_Open05.png) · [开火复进](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo05/S12K_Returning05.png) · [局部动作演示](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo05/S12K_Motion05.mp4) · [可编辑 Blender 场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo05/S12K_Photo05.blend) · [恢复回执](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Photo05/Receipts/Photo05.json)

沿用 Photo04 的护木、弹匣、全枪机位和桌面，分离旧模型上的静态填充件，按可见区域重建蓝钢挡片、枪机表面、拉机柄根部、窗口内壁、折边和阴影。用于游戏概念图的可见结构，内部层次和挡片跟随幅度由美术拟合。镜头固定在机匣，视频依次展示首次装备拉栓、开火慢放和两个原速循环，未加入手臂、枪身后坐、枪口火焰、音频或弹壳。时间线用标记区分六组动作。

### 动作与检查范围

- 从 /Game/Weapons/Saiga12K/AKM_R2 的正式压缩动画按 240 Hz 读取六种握持配置的待机基准及 draw_first、fire、fire_ads、reload_empty、reload_empty_ext、reload_empty_drum 的 WPN_bolt 本地轨道。对照每组曲线，以无握把版本作为三维场景的公共播放轨道。保留原回弹，不用新计时器。
- 按共享动画轴遍历 18,612 个采样，按位置去重并加入均匀插值点后，共 1,278 个位置。对 Blender 求值后的活动枪机组、挡片组、窗口静态件执行三角面相交检查。没有检出这三组之间的相交。结果见 [sweep.json](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Photo05/Receipts/sweep.json)。
- 从原截图的 217 个黑区位置投射视线。闭合时 211 个命中挡片及折边，另外 6 个命中衬层和机匣本身，无背景命中。见 [closed_projection.json](F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Photo05/Receipts/closed_projection.json)。
- 本批只更新独立场景和审图文件，未覆盖 UE 游戏模型或动画。未运行 PIE、手部与配件全身碰撞检查或联机验收。原 Photo04 独立保留，NAS 待备份。

## 写实外观提案 04 · Saiga-12K 八发弹匣

[全枪 · 3840 × 2160](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo04/S12K_Factory04.png) · [弹匣侧视](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo04/S12K_Magazine04.png) · [后缘纹路特写](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo04/S12K_Ribs04.png) · [Blender 场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo04/S12K_Photo04.blend) · [场景重建脚本](photo04.py)

参考 [Saiga-12 装枪侧面照片](https://pragueranger.cz/guns/saiga-12/) 和 [Saiga-12K 短匣及备用八发弹匣照片](https://www.alamy.com/stock-photo-russian-semi-auto-shotgun-saiga-12k-with-5-round-magazine-and-spare-76930765.html)。照片仅作造型参考。保留 Photo03 的护木和整枪机位，重做可见匣身，取消上版的菱形贴面和白色标牌。上部有三道长筋，后缘布置渐收的短横纹，两侧纵棱顺着弧线落到底边。前半部保留黑色注塑表面。纹路和外形比例由参考照片及项目枪身估算。

仅为游戏美术外观提案。外壳没有内部机构。未修改现役 UE 模型、12 发扩容匣、弹鼓或动作。现有 R2 接触结果对应旧枪身和旧弹匣，不能据此判断概念版长匣的抓握。原 Photo03 与本版独立留存。

## 写实外观提案 03 · 护木和原厂弹匣防滑纹

[同机位全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo03/S12K_Factory03.png) · [护木特写](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo03/S12K_Foreend03.png) · [原厂弹匣特写](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo03/S12K_Magazine03.png) · [可编辑场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo03/S12K_Photo03.blend) · [重建脚本](photo03.py)

基于 Photo02 的独立 Blender 场景副本制作，两侧护木和原厂短弹匣分别建模。保留原枪轮廓及主相机，去除旧细筋和断开的纵向装饰线。护木嵌入低矮斜筋与错列菱纹，弹匣侧面按弧度重排横筋与密纹区。凸台、压纹、沟槽和聚合物边缘分别调整粗糙度和颗粒。近景增加一道窄反光，方便观察层次。未替换 UE 正式模型、配件及动作。外观待定稿。恢复目录为同功能制作源下的 Photo03，原 Photo02 仍保留。

## 写实外观提案 02 · 2026-12-19

[全枪 · 3840 × 2160](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo02/S12K_Factory02.png) · [机匣近景](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo02/S12K_Receiver02.png) · [护木近景](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Photo02/S12K_Foreend02.png) · [可编辑场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Photo02/S12K_Photo02.blend) · [制作脚本](photo.py)

照片风格的三维概念渲染，待用户选定外观。使用原厂封闭模型 Saiga12K_ClosedShell.blend 与同批枪身法线、边缘及遮蔽贴图，保留枪托、护木和弹匣轮廓。钢件分区处理棱边磨损、擦痕与粗糙度，聚合物、橡胶、握把压纹及桌面场景独立着色。木材引用 SourceAssets/ArcaneWorkbenchV6_20261107/Input/UE_Textures，室内环境光取自 Blender 自带 interior.exr。三机位在 Blender 5.1 Cycles 渲染。未改 UE 资产、动作、数值或构建产物。

## 外观待用户选定

[原厂概念全枪](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Concept01/S12K_01.png) · [细节近景](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Concept01/S12K_01_Close.png) · [独立 Blender 概念场景](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Concept01/S12K_Concept01.blend)

输入为 SourceAssets/Saiga12KClosure20261018/Authoring/Saiga12K_ClosedShell.blend。外观保留长护木和固定枪托，加入深色钢件、聚合物纹理、压筋、橙色标记与握持区域的分层。未替换正式模型。当前接触测量采用 /Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny 和其现役附件。若后续采用改变表面的概念版，需以最终表面重新贴合。

## 游戏动作

现役 AKM 源动作、右手、瞄具和相机时钟继承 S12K_AKM_20261219。按无握把、共振斜握、垂直、战术垂直、侧倾、棱镜六种配置分别制作左手、指骨、肩、肘及前臂扭转骨，每组 32 个片段。装备、切枪与更换下挂按当前配置选择整套动作，旧版的单帧握把修正层退出本枪，避免松手时重复收指。两种垂直握把分开取形。预加载只取当前配置。开火继续使用原有 S12K 枪根标定。其他枪沿用原有动作与配件。

- 战术冲刺沿用普通跑的步相，经过专用抬枪轨道进入高位循环。松指和回握沿实装轮廓避让。抬枪未完成就取消或回落时再次冲刺，沿当前片段反向衔接。
- 20 发弹鼓普通换弹与空仓换弹按各自的时钟操作。握紧期间让手掌相对弹鼓保持稳定，使用弹鼓中心平滑携带轨迹，空仓新鼓第 45 帧切换挂点。原有入位、拉栓及弹药结算时间不变。
- 60 Hz 母版中，战术冲刺进入、退出与两段换鼓使用 240 Hz 局部重算，另有 10 个进出及接触动作按 120 Hz 制作。加密采样不改变动作时长。

## 制作与排查

工作目录为 Work/S12K_GripR2_20261219，制作资料及修改前后文件在 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219。使用 stage.ps1 的 capture、publish、playback、save_more、read_more 在独立制作宿主读写。Resampled 为完整母批，DetailFinal 更新每组 10 个片段。原始临时建帧的帧率警告已通过按目标帧率整除 30 的初始化长度修复。正式发布只取新宿主保存的动画。published.json 记录最终正式包，初始宿主保留供恢复。

[压缩动画接触数据](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Motion/live_measure.json) · [冲刺混合与换鼓衔接](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Motion/handoff.json) · [其他动作接触记录](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Motion/detail.json)

按当前蒙皮权重变形左臂表面，采用网格体素距离场。护木和握把间距 0.5 毫米，鼓体 0.66 毫米，机匣组合 1.1 毫米。live_measure 的几何项依次记录最大侵入估计毫米值、超过 0.5 毫米的样本帧数、峰值采样号。负值表示间隙。六组各 8 项包括待机与瞄准持姿、普通冲刺循环、战术冲刺进入、循环、退出和两段换鼓，动态样本为 120 Hz。其他动作对护木和握把隔点取样。冲刺混合按 3 个步幅和 24 个起始相位重建，抬枪取消按 8 个时点与 8 个步相另算。相对位移只代表对应骨骼与道具挂点，不能作为表面距离测量精度。

未启动交互式 UE 或游戏，未做实机、联机或各款手套的独立视觉验收。NAS 待备份。

## 排查结果

以下为 UE 压缩动画离线采样。无握把测护木，其他配置测握把。旧版握把数据取自原先使用的参考姿势，未模拟旧版运行层的每帧修正。

| 配置 | 原持姿最大穿入估计 | R2 持姿最大穿入估计 | R2 距接触面 1.5 毫米内的手部顶点 |
|---|---:|---:|---:|
| 无握把 | 11.5 mm | 0.0 mm | 92 |
| 共振斜握 | 12.4 mm | 0.0 mm | 83 |
| 垂直 | 7.0 mm | 0.0 mm | 79 |
| 战术垂直 | 10.6 mm | 0.0 mm | 97 |
| 侧倾 | 10.1 mm | 0.0 mm | 55 |
| 棱镜 | 8.1 mm | 0.0 mm | 29 |

- 48 组关键动作中，采样范围内没有检出手臂表面穿入所测部件。另 60 组进出、换弹与交互动作隔点测量，修正斜握把小指后，检测范围内没有再出现护木和握把穿入。
- 20 发弹鼓在非空仓换弹的握持阶段和空仓新鼓交接后的握持阶段，掌骨相对鼓体的位移误差均小于 0.01 毫米。非空仓换鼓的前臂最大相邻采样转角从 20.41° 降至 4.59°，空仓从 16.54° 降至 7.33°。
- [上抬混合时的蒙皮距离](F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Motion/sprint_skin.json)使用普通冲刺与专用松手段、专用松手段与高举循环两段重建。握把区域按完整左手和前臂顶点、脱离后按每八个顶点取一处，未检出所测表面穿入。取消转折的第一帧相对原动作的手腕位置连续。
- 以上数据描述所测骨骼、网格和时点。未测帧间、不同视角和手套仍可能产生可见差异。
