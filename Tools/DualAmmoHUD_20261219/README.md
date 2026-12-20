# 双持手枪右下角弹药栏 · R1

[制作索引](../../Docs/Production/README.md) · [原双栏布局](../../Docs/UI/dual-pistol-readout-layout-plan-20260915.md) · [界面源码](../../Source/FPSGAME/UI/ColdSteelAmmoReadout.cpp) · [恢复版](F:/FPSGAMEData/ArtProduction/DualAmmoHUD_20261219/R1/)

按当前武器组的主、副手槽（6 和 8 或 9 和 11）决定是否展开双栏。适用于 1911、Pit Viper、沙漠之鹰、G18、Dan-Wesson 715、RSh-12 的同型和混合双枪。主手为空时，单独装备在副手的手枪仍用单栏。

- 主手在上、副手在下，两栏显示枪名、操作键、弹种、换弹状态、当前装弹量与容量、备弹。两手按各自所用弹种读取弹药袋，同弹种共用库存。
- 依次按手别和装备实例读取当前弹量。切换过程中武器组件尚未对应当前槽位时，用该槽物品的装弹记录和改装容量显示，不沿用上一组的手枪数据。
- 360 像素自适应面板，双栏最小高度 246 像素，数字为 24 像素。双枪各自使用独立弹量条和换弹、低弹、空弹提示色。外框按两手更紧急的提示着色。沿用原单持样式和底部避让。
- 仅改动 ColdSteelAmmoReadout.h 和 ColdSteelAmmoReadout.cpp。未更改库存、开火、换弹或联网同步。

开发目标为 FPSGAMEEditor Win64 Development。构建脚本和归档脚本位于本目录，工作文件在 Work/DualAmmoHUD_20261219。恢复版含 Before、After、DualAmmoHUD.patch 和 Build 构建回执。恢复时按改动片段合并，保留后续并行修改。NAS 待备份，未运行游戏，实机显示由用户确认。
