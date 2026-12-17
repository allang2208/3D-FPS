# ASH-12 双传说 · 2026-12-17 发布与恢复

[制作目录](../../Production/README.md)　[归档统计](cleanup-summary.json)　[共享宿主差异](Integration)

## 交付范围

- 蚀日 · ECLIPSE-X 使用 Signal 枪身和 Solar 弹匣。能量按武器实例保留，15 次普通命中蓄满，可供 20 发爆弹使用。服务端登记爆弹消耗，硬表面由服务端复核，2 米范围额外 225% 伤害。换弹拉柄和确认声走对应的武器动画与命中反馈入口。
- 蔷薇线 · ROSELINE 使用 Slim 08 枪身和独立弹匣，集成枪口。首个弱点暴击触发一条链，10 米内最多两跳，各跳继承完整防御前伤害。回弹药额度归属原始射击。V4 的起跳与结束共用段编号，起跳携带 C 版破空脆响的变体与跳次，射手本地声和远端空间声互斥。
- [武器目录](../../../Content/ColdSteelData/gunsmith.json) 和 [图纸](../../../Content/ColdSteelData/items.json) 仅合入相关选项。三种托腮板按枪身选网格，原厂及两套专属托腮板可互换。两套传说弹匣仅供各自枪身使用。原厂托腮板和蔷薇线上的原厂板内侧经过修正。
- 技能说明见 [枪身与弹射](../../../skills/ue5-weapon-workflow/references/legendary-body-fit-and-ricochets.md)、[手部接触](../../../skills/ue5-fps-arms-animation/references/modular-reload-contact.md) 与 [触发音](../../../skills/ue5-audio-workflow/references/ricochet-trigger.md)。

## 集成边界

本批基于远端主线，仅重放本次差异。本机正在开发的角色、枪匠工单与联机子模块拆分比公开树更新。兼容的开火、声音、手部、镜头与第三人称接入已映射到主线原有文件。Integration 下 13 份补丁对应本机拆分版，包含额外的玩家命中结算、预载、图纸联动和工匠接入。恢复到匹配的宿主时逐份确认上下文，已经在合并版里生效的入口不要重复应用。服务器弹药去重依赖相同的 AccountedFireSequences 账本。公开树未包含其他开发任务的完整宿主，不能把这些补丁当成已运行的联网验证。

已构建的是 D 盘完整宿主的 FPSGAMEEditor。此次发布只做范围、补丁、目录数据和仓库检查，没有在隔离发布树中编译、运行游戏、测试联机或生成 EXE。Git 仅包含源码、配置、文档和可复用的制作配方。未公开 UE 包、原始图像、模型、贴图、图标或音频。正式资产需从获授权的本机制作库恢复。C 版使用已选的三条单声道 48 kHz、24 位 WAV，试听枪声不进入触发音。

## 本地依赖和恢复

- 正式工程入口为 D 盘 FPSGAME，Content 联接到 F:/FPSGAMEData/Content。资产包位于 `/Game/Weapons/ASH12` 下的 `EclipseX_R3`、`RoseLine_R3`、`Signature_20261217`、`CheekRest20260919` 和 `RoseLineFX_20261216`。保留 Glow02 光粒、Glow04 光轨、RicochetC 声音和早期花瓣。图标位于 `/Game/ColdSteelData/AttachmentIcons20260913` 及 FramedFirearms 子目录。
- F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons 下保留 ASH12EclipseX_20261215 的 Signal、Solar 和 R3，ASH12RoseLine_20261215 的 Slim_20261217、Contact_20261216 和 R3，ASH12SignatureParts_20261217 的 Art。主工程 Work 中保留 ASH12EclipseAssetTools 读取的五个二进制输入。大体积原件、纹理和第三方许可不随 Git 分发。
- F:/FPSGAMEData/ArtProduction 下的原生产批次保留正式包副本与变更前记录。ASH12Closeout_20261217/Release 包含两件修正网格、读回数据和哈希。ASH12RoseLine_20261215 下的 RoseFX04_20261217/Release 和 RicochetAudio_20261217/SelectedC 保存流光和音频回执。
- 本批移动文件按各自根目录保留相对路径。D:/FPS3D/FPSGAME/trash/ASH12LegendaryPublish_20261217 与 F:/FPSGAMEData/trash/ASH12LegendaryPublish_20261217 只作本机退役区。旧审片与一次性脚本的历史链接按清单定位。恢复时先核对 SHA-256，只还原需要的文件，若原位已出现其他版本则保留双方。联接目录未搬入退役区。清理没有释放相应磁盘空间。
- 逐件清单位于 F:/FPSGAMEData/ArtProduction/ASH12LegendaryPublish_20261217。NAS 新批次待备份。
