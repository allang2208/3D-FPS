# T8 沉眠之庭 · 坐卧姿态 R5

[工程入口](../../../../../Docs/Production/README.md) · [石床](../GameR2/README.md) · [双石凳](../BenchR3/README.md) · [R4 交互规则与原始录像](../RestR4/README.md)

## 接入

- 角色配置 [player_body.json](../../../../../Content/ColdSteelData/player_body.json) 中 Jason 和 Kaitlin 各增加 Rest.CanopySeat 与 Rest.CanopyBed 的 Enter、Idle、Exit 和对应的第一人称眼位。通过 Tools/PlayerBody/config_transaction.py 只提交新增的 24 个字段。
- [T8 独立配置](../../../../../Content/ColdSteelData/hedgemaze_furniture_rest.json) 继续使用原有组件、交互距离、预约、服务器时钟及退出逻辑。两个 HISM 槽点左右位置不变，石凳从两边都能坐。石榻使用一个共享卧位。SAN 仍为坐稳每秒 0.5、躺稳每秒 5。R5 不再配置 cover_lift_cm，避免重复施加 R4 脚部偏移。
- [Jason 成品](../../../../../Content/Characters/JasonPlayer20261003/FurnitureRest20261022/CanopyRestFitR5/) · [Kaitlin 成品](../../../../../Content/Characters/KaitlinPlayer20261023/CanopyRestFitR5/)。这些动画在新加载的角色和世界读取配置后使用。没有改全局静态家具时钟、共享骨架、教堂、村庄和普通床铺。没有新增运行时求解循环。
- 正式角色动作走当前游戏的 Rest 分组。沿用现有服务器阶段同步和主客机镜像流程。双方需要相同的 R5 动作文件和配置。新建的序列不写入存档。

## 设计与接触

- R4 曾套用 Sofa 和 Ward。R5 高凳采用 ChapelPewHangingHandsR3_20261116 的自然垂手及 Bench 放松搭腿指型，保留角色骨长，单侧掌面根据大腿蒙皮与斜率确定姿态。骨盆移向圆角前沿，左右脚错开，胸背轻微前倾，头颈和呼吸保留小幅变化。
- 选用适合高床的 BedFamilyReuse20261025 进出与 BedFamilyReuse20261024 静卧作为供体。该进出版本承接了手掌支撑、侧身转腿、起身的修订。保留原生撑床动作，按 T8 板面、脚跟下方的不同毯面高度处理肩胛、后脑、手指、膝和脚跟。转身步、分次上台阶与支撑换重写进 T8 专用动作。
- 采用游戏导出 FBX，坐面标称高度 66.12 厘米，裸石板约 106.6 厘米。动作根原点保留地面高度，入座定位点局部 X 为 25.4 厘米。以 60 Hz 重采样后精修，两套角色分别输出。入座、循环、起身分别 4.15、4.00、4.25 秒。上床、循环、下床分别 5.30、4.00、5.45 秒。交互组件对齐阶段另计。
- 参考 [第三人称家具姿态规范](../../../../../skills/ue5-fps-arms-animation/references/npc-curved-tool-grip-and-furniture-sit.md) 和 [动作精修](../../../../../skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md)。

## 源与恢复

[原生动作制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyRestFitR5/) · [发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyRestFitR5/published.json) · [UE 保存回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyRestFitR5/assets_saved.json) · [R4 备份](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CanopyRestFitR5/Before/Content/ColdSteelData/)。恢复时以原 T8 配方和 R4 槽位为基准，角色配置按发布回执的新增字段局部处理，不覆盖其他动作。
- 流程按 read_donors.py → contact_surfaces.py → author.py、contact.py → save.py → publish.py。RF_JOB 指向独立制作批次，RF_SRC 指向 R5 制作源。重制时为未发布的新版本选择新输出包，禁止覆写共享供体。压缩目标与制作时钟都设为 60 Hz。
- 本轮仅导入和配置。R4 的录像不可用作 R5 贴合证据，新动作尚未实机或联机验收。

## 2026-12-20 后续第三人称动作预览

[石凳 GIF](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R5/T8_Seat_R5.gif) · [石床 GIF](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R5/T8_Bed_R5.gif) · [入座原速](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R5/T8_Seat_R5.mp4) · [入睡原速](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtReviews/HedgeMaze/T8_FallenCrown_V1/Rest_R5/T8_Bed_R5.mp4) · [采集记录](F:/FPSGAMEData/trash/HedgeMazeCourtsR7_20261220/ArtProduction/HedgeMaze/20261220-CanopyMotionR5/Frames/Main/run.txt)

按用户要求调用 R4 的固定观察相机，使用正式资产、独立存档、游戏种子 73109，游戏时刻 12:39。男角色 E 键实际触发 CanopySeat 和 CanopyBed。原速 1600×900、30 fps。石凳 379 帧，石榻 446 帧。石床在第 425 帧退出休息，旧镜头脚本在站定后触发长度上限，完整保留起身及约 0.7 秒站姿。encode_motion.ps1 按进出阶段和站定时间生成 GIF，未改游戏动作。本次仅为默认角色第三人称预览。
