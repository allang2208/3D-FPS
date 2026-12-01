# 装备详情、全局字体与复合弓光弦

本批覆盖 11 月 25 日至 12 月 1 日的字体统一、装备效果图集、固定详情三页、当前武器组换装及复合弓光弦。正式项目使用 `FPSGAMEEditor`。字体、UE 包与美术二进制保存在本地；[资产恢复清单](asset-recovery.json)记录各制作版本的最后发布散列。

## 制作入口

- 装备缩略卡沿用原布局；[固定装备详情](../../../Source/FPSGAME/UI/ColdSteelPinnedEquipment.cpp)负责概览、战斗参数和装备说明。当前组的对比与快捷穿戴共用 [ActiveWeaponTarget](../../../Source/FPSGAME/UI/ColdSteelProfileItems.cpp)。
- 共享字体为 Noto Sans SC 400、600、700，符号和 Emoji 按码位回退。[字体来源与许可](../../../Content/UI/GunsmithWorkbench/Fonts/provenance.json)记录具体文件。场景字体、Canvas 字体和标牌贴图见 `F:/FPSGAMEData/ArtProduction/ColdSteelUI/GlobalTypography-20261125/published.json`。设施氛围贴图的作者脚本在远端缺少基线，其字体改动见[定向补丁](Integration/GlobalTypography-20261125.patch)。员工区导视字形的逐项尺寸由 [author_typography_v6.py](../../../SourceAssets/DungeonStaffLiving20261002/Scripts/author_typography_v6.py) 生成；本机 `WallInsetV6/Authored/typography-audit.json` 供导入器读取。
- 脉冲效果使用制作源 `SourceAssets/EquipmentTooltipPulse20261125/T_EquipmentEffectPulse.png` 和游戏资产 `/Game/UI/GunsmithWorkbench/EquipmentTooltip/T_EquipmentEffectPulse`。60 帧动画输入为评审目录 `EquipmentPopupDesign-20261125/ArrowPulse` 下的两张 PNG，图集制作脚本为制作批次 `EquipmentTooltipPulse-20261125/bake_atlas.py`。
- 复合弓使用 [BowArmsMeshComponent](../../../Source/FPSGAME/Weapons/Bow/BowArmsMeshComponent.cpp) 处理搭箭后的握点缩放。光柱弓弦配四倍镜的原始修复及姿态回执位于 `F:/FPSGAMEData/ArtProduction/FrontierCompoundBow/BeamStringBraceSpaceR2_20261125/published.json`。

## 已知问题和复查范围

1. 客机替换第 2 套后，若在收到服务器的新库存版本之前切到第 1 套再换装，界面会先提示已保存，随后回滚。实测三件物品都在；等库存版本同步后，再换装和正常重连均能恢复。复现使用独立档案、本机监听主机和客机两进程。此次整理未修改同步逻辑。
2. 盾牌公式的 `⌊ ⌋`、工坊提示的 `✗`、捏脸与对话用的 `▾ ▸` 尚未映射到含对应字形的符号字体。
3. 上轮复查覆盖了装备浮窗八种控件状态、附魔与改造的展开链接、套装箭头和弓弦的 260 个姿态。网络采样检查了第一人称和旁观者弓弦几何。未评估公网丢包、专用服务器或最终像素。详见本地 `F:/FPSGAMEData/ArtReviews/ColdSteelUI/ConversationAudit-20261201/审计结果.md`。

## 清理与恢复

本批将 3,431 个已退役文件移入各自磁盘的 `trash/TooltipBowCloseout-20261201/`。本机清单 `F:/FPSGAMEData/ArtProduction/ColdSteelUI/TooltipBowCloseout-20261201/cleanup-files.json` 逐文件登记原位置、目的地、字节数、SHA-256、原因和保留替代物。历史发布回执中指向已归档的评审截图或旧构建脚本，可按原路径查询此清单。正式资产、Before/Published 快照、审批通过的设计及未修问题的关键记录继续保留。此次未创建 NAS 快照。
