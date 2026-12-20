# T8 沉眠之庭 · 坐卧交互 R4

[工程索引](../../../../../Docs/Production/README.md) · [R3 石凳](../BenchR3/README.md) · [R2 石榻](../GameR2/README.md) · [家具槽位和恢复参数](../../../../../Content/ColdSteelData/hedgemaze_furniture_rest.json)

## 玩家操作

瞄准座面或床沿按 E。石凳每张两个座位，按命中点选择，最近位置有人时沿用原有空位选择。两张石凳共四座。古树石榻只有一个位置，可从任一长边进入，头靠树干。坐稳或躺稳后再按 E 起身，受伤沿用原有离开逻辑。没有修改昼夜时间或复活点。

## 动作和范围

家具库按世界加载 T8 的独立 JSON，沿用现有动作、相机、镜像、占用、就位、离开与动画时钟。判定同时使用网格包名、HISM 池名、实例索引与放置缩放。生成器重新布置时沿用原组件的失效处理。没有给树、台阶或花圃新增交互。
- SM_CR3_OakSeat 使用 1.14 倍预设，座面世界高度 66.12 cm。复用 Rest.Sofa 的 65 cm 高坐姿，靠近时沿局部 X 选择朝向，两侧映射到同一槽位。左右位置在原始局部 Y ±47 cm，物理间距 107.16 cm。
- SM_CR2_Rest 采用 1.12 倍和 -1.7 cm 埋深。石板局部 Z 96.7 cm，对应离地约 106.6 cm。用 Rest.Ward 高床的 88 cm 参考面校准，进出床沿台阶过渡。动作上床后按绒毯起伏使用 15.5 cm 脚部修正，并沿床面向上弯膝。床的树干和基座与床身共享网格，通过局部命中框限制可用区域，禁用整棵树的交互描边。

## SAN 与网络

静态家具交互由服务器重新计算瞄准、距离、占用与出口。复用 FFurnitureRestState 的阶段复制，新增 CoverLiftCm 同步脚部修正。服务端从当前家具配方读取净恢复值。客户端不上传恢复量。坐稳后石凳每秒净恢复 0.5，躺稳后石床每秒净恢复 5，按服务器游戏秒计算，沿用 MaxSanity 上限。T8 两种家具的净值替换休息期间的被动地牢损耗和普通床恢复，不叠加两份收益，受击和事件结算独立。起身时仅补计上一个生存结算周期内实际处于静止休息的那一段。其他地点和马车保持原先的倍率。
- [家具组件](../../../../../Source/FPSGAME/Movement/FPSFurnitureRestComponent.cpp) · [组件声明](../../../../../Source/FPSGAME/Movement/FPSFurnitureRestComponent.h) · [SAN 结算](../../../../../Source/FPSGAME/Survival/FPSSurvivalComponent.cpp)
- [动作采样](../../../../../Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.cpp) · [动画状态](../../../../../Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.h) · [脚部 IK](../../../../../Source/FPSGAME/Characters/FPSBodyFurnitureLayer.inl)
- [修改前版本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyRestGameplayR4/Before/) 保留本批次原件。恢复请按当前差异仅合并上述源文件中 R4 对应修改，保留后续并行改动。交互 JSON 为 R4 新增，通过 Content/ColdSteelData 的 UFS 目录纳入项目。使用相同构建的主客机。未启动游戏，动作与多人表现待实际体验。

## 后续新增的第三人称实机录像

[入座](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R4/T8_Seat_Player.mp4) · [入睡](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R4/T8_Bed_Player.mp4) · [座面侧视](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R4/T8_Seat_Side.mp4) · [床面侧视](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R4/T8_Bed_Side.mp4)

用户随后单独要求动作预览。用已构建的 FPSGAMEEditor 模块副本，正式 Content，独立存档，在 L_HedgeMaze_Subject 单机游戏模式下使用种子 73109。镜头采集使用第三人称、E 键及 30 帧固定步长，输出 1600 × 900 MP4 和 800 × 450 GIF。[主机位记录](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtProduction/HedgeMaze/20261220-CanopyMotionR4/Frames/Main/run.txt) · [侧机位记录](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtProduction/HedgeMaze/20261220-CanopyMotionR4/Frames/SideA/run.txt)。两段进入、停留、起身均能播放，坐姿脚部悬空，卧姿身体与床面有可见间隙。本次仅采集，未修改动作，未检查 SAN 或多人模式。最初 Take1 存在角色加载占位，交付以 Player 和 Side 为准。
