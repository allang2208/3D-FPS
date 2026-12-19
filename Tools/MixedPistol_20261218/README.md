# 主手手枪配单手斧、弯刀、匕首和魔法书

[制作索引](../../Docs/Production/README.md) · [枪刀定稿](../PistolBlade_20261218/README.md) · [1911 与 Pit Viper 三段冲刺](../PistolTactical_20261218/README.md)

## 混搭冲刺

[角色更新](../../Source/FPSGAME/FPSGAMECharacter.cpp) 在相机和视模采样前推进一次[冲刺时钟](../../Source/FPSGAME/Weapons/PistolTacticalSprint.cpp)。双手分持时，1911 和 Pit Viper 使用已有 R5 起步、循环和退出，含空仓版本。沙鹰和其他没有三段素材的手枪保留本枪的循环，按秒采样，在尾端交接首帧。脚步相位继续供行走和音效使用。

[姿态采样](../../Source/FPSGAME/FPSGAMECharacterActionPose.cpp)和[移动权重](../../Source/FPSGAME/Weapons/FPSGAMECharacterPistolLocomotion.cpp)共用副手让位进度。近战副手在抬枪过程中松开横臂，独立低位摆臂。急停再起沿用进度。双手各持一把手枪仍走独立的双枪动作。

## 单手斧

[枪腕曲线](../../Source/FPSGAME/Weapons/Kukri/PistolBladePresentation.h) 和[斧臂解算](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriComponent.cpp) 接入原有左斧片段。右枪后撤至右下，在斧头下劈及拔出时保持让位，随后先抬枪再回握。肩肘带动左手走向中线，使用原骨长、原生指节和刀柄挂点。接触、音效、裂隙及攻击倍率沿用原始时钟。

[快速近战](../../Source/FPSGAME/Weapons/Kukri/OffhandKukriStrike.cpp) 将单侧发力的偏航和倾斜叠在原有纵向下劈上，挥空不停顿，实际接触使用原有卡肉或硬物回震。长杖配斧、双斧和单独主手斧的动作未切换到此路径。

## 魔法书

[书臂和右手](../../Source/FPSGAME/Weapons/Spellbook/SpellbookPistolSupport.cpp) 以本帧右腕为定位点，沿用枪刀的腰射倾角。按书脊厚度给手腕和封面留出空间。进入 ADS 时从下方转正，沿用原有瞄准终点和 V5 拇指。闭合书本的四指保持原握姿，读书和施法由各自动作控制。[书本推击](../../Source/FPSGAME/Weapons/Spellbook/SpellbookComponent.cpp) 的右手后撤跟随已有的推击时钟和命中停顿。未修改书本资产、伤害数值、装备槽或弹药事务。

## 版本与恢复

[构建入口](when_free.ps1) · [正式构建回执](../../Work/MixedPistol_20261218/build_receipt.json) · [源码和恢复清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/MixedPistol_20261218/Files.json)

本批仅修改 C++ 表现层，复用项目原有网格和动作。工作文件在 D:/FPS3D/FPSGAME/Work/MixedPistol_20261218。恢复时按 Before 与 Release 的差异合入对应源码，保留其他并行改动并重建 FPSGAMEEditor。没有启动游戏、录制或进行实机验收。
