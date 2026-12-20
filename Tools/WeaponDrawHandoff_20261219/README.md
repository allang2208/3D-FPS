# 枪组切换与装备首帧 · WeaponDrawHandoff R1

[制作索引](../../Docs/Production/README.md) · [前版左轮动作](../RevolverBasilisk_20261219/README.md) · [源文件与差异](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/WeaponDrawHandoff_20261219/) · [编译记录](F:/FPSGAMEData/ArtProduction/WeaponDrawHandoff_20261219/R1/build_receipt.json)

## 原因与处理

左轮在 UpdateWeaponState 内收枪到末帧，CycleWeapon 可同步更新物品快照、装上下一把枪并启动新动作。同一帧的装备时间为零。之前主手会先将动作权重清零，再按通用 35 毫秒入口从新枪待机姿势混入装备动画。缺少独立装备片段时还有一条 180 毫秒入口。双持的独立手臂也有使用通用入口的分支。

- 主手真实装备动作与偏移起播的备用动作直接采样各自起点。启动时求一次零时间姿势，使用最终枪体、握把和弹鼓绑定，刷新持枪网格骨骼后再绑定外观跟随件。配件选择器继续管理各自的可见性。
- 新枪或装备进入时清除上个动作的冻结姿势。后续打断可以从当前装备动作接续。保留既有装备倍率、音频事件、射击解锁和尾部回握。加速后很短的装备动画只在末段混回待机。
- 双持、独立副手和左手单持使用当前手的装备首帧。保留双持错峰拔枪的延时。双手的装填逻辑与近战回收逻辑未改动。
- 角色出生时，已有装备或恢复装填的状态不再由 BeginPlay 再次启动拔枪。重复滚轮输入发生在左轮尚未拔完时，直接走原有切组入口，避免跳回完整待机再起收枪。正常左轮收枪仍播放原片段。联机等待同时考虑发送中的请求与尚在队列里的目标枪组，保留原超时保护。

## 存放与恢复

工程代码位于 Source/FPSGAME，脚本在 Tools/WeaponDrawHandoff_20261219，工作文件在 Work/WeaponDrawHandoff_20261219。本批仅改源码，未改动画、模型、音效资产或物品存档。使用 build.ps1 构建 FPSGAMEEditor，archive.py 将本批前后源文件和差异写至 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/WeaponDrawHandoff_20261219，回执在 F:/FPSGAMEData/ArtProduction/WeaponDrawHandoff_20261219/R1。恢复按 WeaponDrawHandoff.patch 的对应段合并，保留同期其他修改。NAS 待备份。未运行 PIE 或联机验收。
