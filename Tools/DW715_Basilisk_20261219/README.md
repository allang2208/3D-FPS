# Dan-Wesson 715 单持动作 · Basilisk R1

[可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R1/DW715_Basilisk_R1.blend) · [动作目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R1/FBX/Animations/) · [源时钟与骨骼映射](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R1/Timeline.json) · [音频事件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R1/Audio/Events.json)

本批只做原厂 715 第一人称单持的指定动作，保留现有枪身、手臂、机械轴和持枪手掌位置。未接入 UE，未制作开火、换弹或双持动作。已按要求渲染离线动作视频，未进行游戏验收。

## 离线预览 R1

[抬高跟随机位](F:/FPSGAMEData/ArtReviews/DW715_Basilisk_20261219/R1/DW715_R1_Follow.mp4) · [母版第一人称](F:/FPSGAMEData/ArtReviews/DW715_Basilisk_20261219/R1/DW715_R1_FirstPerson.mp4)

两版均为 1080p、60 fps、23.92 秒。17.1 秒开始转轮三分之一速，20.37 秒和 22.20 秒开始左右两侧的击锤十二分之一速。第一人称母版可见首次装备及部分近战肩臂遮镜，握持阶段存在双手和枪身的局部交叉。抬高版只改观察位置，动作不变。使用母版网格和项目离线着色，未接入游戏。制作脚本为同目录 film_readback.py、film_stage.py、film.py，批次文件见 [Film](F:/FPSGAMEData/ArtProduction/DW715_Basilisk_20261219/R1/Film/review.json)。

## 母版定位

Blender 5.1 时间线每秒 180 帧。相机 01 为第一人称，02 跟随枪架看击锤和转轮。骨骼和食指表面修正使用各自的 NLA 轨道。段间停留用来区分动作，独立 FBX 没有停留帧。

| 动作 | 母版起止帧 | 原记录 | 独立文件名，省略 A_DW715_ 前缀 |
|---|---|---|---|
| 首次装备 | 1–241 | 76 | draw_first |
| 拔枪 | 307–439 | 75 | draw |
| 收枪 | 505–571 | 74 | holster |
| 击锤预备 · 腰射 | 637–652 | 93 | charge_hip |
| 击锤预备 · 瞄准 | 718–733 | 94 | charge_ads |
| 近战一 · 挥空 / 命中 | 799–1033 / 1099–1333 | 95 / 98 | melee_miss_01 / melee_hit_01 |
| 近战二 · 挥空 / 命中 | 1399–1633 / 1699–1933 | 96 / 99 | melee_miss_02 / melee_hit_02 |
| 近战三 · 挥空 / 命中 | 1999–2233 / 2299–2533 | 97 / 100 | melee_miss_03 / melee_hit_03 |

- 击锤预备取 fire_pre 两个输入。六个样本按 Charge 的 60 Hz 播放，跨度约 83.33 ms，SWEP.Trigger.Time 为 80 ms。保留击锤后压终点，未添加击发。五发源转轮校准为六发 715 的 60° 分度。食指跟随扳机曲面，枪身与右掌保持关联。
- 首次装备的转轮和摆臂原本是同级骨。先分离摆动再传给 715 的父子层级，六组弹药随转轮，退壳杆随轴。摆臂沿用 715 的 78° 行程。第 13 个源帧触发合拢声，源帧从 0 计数。
- 三组近战各保留完整 1.3 秒。前 8/30 秒共用起势，随后两帧转入对应命中轨道。0.6 秒和 0.3 秒是源脚本的 Length 字段。保留完整回收段。上述分支时间是离线动作设计，未改游戏判定。
- 相机骨增量已烘入视模一次。独立 Actions 数据内保留原相机矩阵供后续制作。手臂使用 715 的 Manny 原绑定。材质引用本枪 Detail 结构贴图，UE 的动态铬材质、天气、镜头反馈没有离线复现。
- FBX/SK_DW715_Manny_Contact.fbx 带网格、骨架及三项食指接触形态。FBX/Animations 仅骨骼。形态权重在 Actions 同名 NPZ 的 weights 内，顺序见 Calibration/Contact.npz。完整绑定与混音随母版保存。
- 原声以模型 5004 事件和 SWEP.Trigger.PressedSound 为准。相同动作的旧 357 及 Small 备用 Lua 回调保留在事件表，避免叠响。Audio 中按片段存储 48 kHz 混音及来源、变体、增益、前导和尾裁。没有替换游戏声音。

## 恢复 R1

- 工程脚本位于 Tools/DW715_Basilisk_20261219，D 盘过程文件位于 Work/DW715_Basilisk_20261219。母版和交换源位于 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R1/ 。[批次回执与恢复脚本](F:/FPSGAMEData/ArtProduction/DW715_Basilisk_20261219/R1/R1.json) 已记录本批文件指纹。NAS 待备份。
- 目标输入为 SourceAssets/DanWesson715PalmClearance20260915/DanWesson715_PalmClearance_Editable.blend 和 SourceAssets/DanWesson715Detail20260914/Textures。源为本机 Workshop 4000 下的 3529260905 与 2459720887。mg_iw9_swhiskey 选用 models/zeron/v_swhiskey.mdl。studio48.py 只接受本批 v48 文件指纹，保留全局 v49 工具和 GMA 原包。原素材及派生结果仅在授权项目内使用。
- 在恢复副本中运行本目录 build.ps1，传入 -PythonExe、-BlenderExe、-Workshop 和 -ProductionRoot。Workshop 指向本地 4000 目录，ProductionRoot 应指向新的制作根以保留 R1。Python 3.11 使用 numpy、scipy、soundfile。依次读取动作与 715 绑定，重定向，制作接触曲线、声音、母版和 FBX，再写恢复回执。仅取用成品时直接打开母版即可。
