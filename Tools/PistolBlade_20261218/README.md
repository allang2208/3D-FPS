# 手枪配弯刀与匕首 · Viper 握把内架

[制作索引](../../Docs/Production/README.md) · [Viper 套筒修订](../ViperSlideRear_20261218/README.md) · [双持 V5 绑定](../PairSprintV5_20261218/README.md)

## 枪刀待机和快速近战

主手手枪配副手反握弯刀或晶牙匕首，沿用 6/8、9/11 两组装备选择。[装备和手臂](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriComponent.cpp) 使用原掌指握点和肘部解算。1911、Pit Viper 与沙鹰按已有原生待机重算偏移。左前臂横过腕下，匕首单独调节托腕位置。ADS 使用当前枪械瞄准进度，保留瞄具终点。斧头、长杖和双枪使用原有动作。

[第一人称动作曲线](../../Source/FPSGAME/Weapons/Kukri/PistolBladePresentation.h) 在[原始控制点](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriAuthoredStrike.h)上分开处理枪手和刀手。右腕带枪向右下让位，左臂在相机坐标中发力。仅起手和回位使用当前右腕偏移，避免枪型差异在刀尖接触时放大。枪先回到瞄准方向，刀手随后收回腕下。短刃与弯刀分别设置发力前的蓄势和肩、肘、腕前送量。

参考用户提供的 60 fps 录屏，约 2.97 秒为腰射，3–6 秒有三次出刀，6.2 秒附近进入瞄准。[背景跟踪](reference.py) 输入原始 MP4 路径，输出[相对运动数据](../../Work/PistolBlade_20261218/screen_motion.json)。用前三次摆动的中位趋势制作镜头曲线，俯仰、偏航和视场变化为透视估计值，回程归零。录屏没有命中目标，卡肉反馈沿用项目触点规则。

[快速近战](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriStrike.cpp) 以动作时间 0.250 秒为单次触点，0.633 秒为基础时长。挥空保留惯性，不再冻结。命中目标约停 120 毫秒，硬表面约停 80 毫秒。按真实时间叠加手臂回缩和镜头回震。客机对本地有效阻挡接触预测阻力，伤害、击退及击杀经验走原有结算。实际命中查询取当前刀身的接触段。

## Viper 握把

[Blender 配方](author.py) 使用 ViperSlideRear_20261218 的单持、双持左右和混搭左手，以及 PairSprintV5_20261218 的 V9 右手母版。在 WPN_root 局部坐标中把叠在握把外壳下面的内架两侧各收进最多 0.56 mm，渐变过渡到上框架，保留可换覆片、原 UV、材质槽和握把外轮廓。处理了[正式目录](../../Content/Weapons/PitViper2011/)下 Integrated20261002、Mixed20261218 与 PairSprintV5_20261218 的五个骨骼网格。

- D 盘工作目录为 [Work/PistolBlade_20261218](../../Work/PistolBlade_20261218/)，独立导入宿主为 F:/FPSGAMEData/ArtProduction/PistolBlade_20261218/Stage。使用 stage.ps1 导入，when_idle.ps1 在工程空闲时按原包摘要更换指定网格。
- [UE 导入](../../Work/PistolBlade_20261218/ue_import.json) · [正式网格发布](../../Work/PistolBlade_20261218/published.json) · [隔离编译记录](../../Work/PistolBlade_20261218/Native/link.json) · [后台构建入口](when_free.ps1) · [FPSGAMEEditor 正式构建成功](../../Work/PistolBlade_20261218/build_receipt.json) · [版本清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolBlade_20261218/Files.json)
- 清单含可编辑 Blender 源、FBX、制作脚本、数值曲线、正式网格和修改前备份。恢复时只按 Before 和 Release 的对应差异还原源码与五个包。新加的 PistolBladePresentation.h 与调用处成套恢复，随后编译 FPSGAMEEditor。未启动游戏或进行实机验收。
