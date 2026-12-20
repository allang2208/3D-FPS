# RSh-12 前握把检视松手与回握 · R1

[制作目录](../../Docs/Production/README.md) · [可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12InspectRelease_20261219/RSH12_InspectRelease_Editable.blend) · [正式配置](../../Content/Weapons/RSH12/Foregrips20261004/Profiles/) · [保存记录](F:/FPSGAMEData/ArtProduction/RSH12InspectRelease_20261219/R1/published.json) · [动作适配数据](F:/FPSGAMEData/ArtProduction/RSH12InspectRelease_20261219/R1/fit.json)

## 动作边界

RSh-12 单持主手的检视仍取 A_DW715_inspect。此次仅重写四套前握把配置中的 inspect 左侧 28 条修正轨道，包含各指、手掌、腕部、肘、上臂、辅助骨、锁骨及左手 IK。保留右手、枪身、机械件、声音、整段时长及非检视动作。无前握把、双持和左手独立持枪各用原动作。

| 配置 | 对应部件 |
|---|---|
| DA_RSH12_vertical | 垂直、战术垂直 |
| DA_RSH12_canted | 侧倾 |
| DA_RSH12_angled | 共振 |
| DA_RSH12_prism | 棱镜止手器 |

原作者在检视时将左掌固定在握把。现在先依次松开手指和拇指，向外撤腕，在镜头坐标系中放下前臂，检视中段保持低位。枪身转正后沿同一条路径反向接近握把，逐渐收指。使用连续肘部弯曲平面保持上下臂长度，辅助骨与骨段一起旋转。没有修改镜头、隐藏网格或缩小手臂。

## 制作与恢复

工作目录为 Work/RSH12InspectRelease_20261219。可编辑源、关节修正、原配置和新配置保存在 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12InspectRelease_20261219。批次为 F:/FPSGAMEData/ArtProduction/RSH12InspectRelease_20261219/R1。游戏包名位于 /Game/Weapons/RSH12/Foregrips20261004/Profiles，工程 Content 联接至 F:/FPSGAMEData/Content。NAS 待备份。

1. source.py 用 Blender 后台读原生 715 采样、RSh 手臂绑定、四组现役握姿和五个实际附件。motion.py 定义放手、回握及肘部运动。clearance.py 构建枪身和握把的空间约束。
2. contact_fit.py 在 CPU 求解松手区间的手指局部旋转和腕部位移，普通及战术垂直握把共用轮廓。归档 Tracks 中的 clearance.npz 是本次使用的修正参数，直接还原时复制对应文件到工作目录并按握把族名改为 *_offsets.npz。author.py 写出 60 Hz、299 个采样的修正曲线。fit_contacts.py 利用蒙皮后的左臂三角面及真实枪身、附件几何定位交叉。master.py 输出可编辑母版。
3. apply.ps1 按当前 UE 状态调用已有桥或后台命令行。save_ue.py 先保留原包，按游戏中当前动作行合并检视修正，保存四个配置包。deliver.py 同步对应制作源及快照。原前握把生成器经过 install_tracks.py 应用同一轮修正。恢复旧状态时按本批 Before 中对应原件恢复，不覆盖后续并行改动。

离线范围为制作模型、默认 16∶9 腰射机位和 60 Hz 的检视样本。统计不涵盖每种运行时手套、披挂、动作中断混合及移动叠加。未启动游戏、PIE 或额外渲染验收。
