# 战术挂件包边夹座 · Wrap R2

侧视对照（本地历史图） · [Blender 工程](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/Source/) · [正式包](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/published.json) · [最终定位和构建记录](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/release.json) · [正式装配](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/final_fit.json)

| 枪系 | 原厂 | 传说一 | 传说二 | 夹座数 |
|---|---|---|---|---|
| M4A1（本地历史图） | 右侧单挂 | 霜穹秘仪单挂 | 能量加速单挂 | 9 |
| HK416（本地历史图） | 双挂 | 寂静猎手单挂 | 液压重锤底挂 | 12 |
| QBZ-191（本地历史图） | 双挂 | 碳纤维螺旋过热双挂 | 散热鳞甲底挂 | 15 |
| A762（本地历史图） | 双挂 | 电磁加速双挂 | 魔力紫水晶底挂 | 15 |

四枪系、12 个枪身、17 个挂位，按红镭射 RL、赐福镭射 BL、手电 FL 独立匹配。保留各武器的原有槽位及未装配区齿形。AKM 保持暂停。

## 结构与使用

- 夹座由连续承托面、斜切双侧裙边、止动块、压痕与沉头锁销组成。外露齿轨的 45 个版本各有三个横向止动块深入齿槽。A762 电磁款 6 个版本沿用现有五齿转接板，侧裙包住转接板。HK416 手电保留原夹爪，专门在新底座中间让位。挂件沿安装面法向外调约 0.96～1.93 个游戏模型毫米，镜头与发射口作为整体平移。
- [实际装配](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 挂接 WPN_root，设备和夹座均参与第一人称、枪匠与装备模型提取。夹座随设备隐藏、卸下、替换，空槽不加载。继续使用原来的射线、手部、枪身、前握把和装配规则。动态背包图按新版本区分缓存。新增组件无碰撞、投影或独立逐帧逻辑。
- [目录映射](../../../Source/FPSGAME/Weapons/RailLockAssets.h) 和 [定位表](../../../Source/FPSGAME/Weapons/RailLockOffsets.inl) 以已装配的红镭射坐标为基准，每个挂件增加一个独立静态网格部件、一个材质槽，LOD0 为 3196～4052 个三角面，四级 LOD。共用 `/Game/Weapons/QBZ191/TacticalSeat20261219/Materials/M_Q191_Seat` 与 [4K PBR 图集](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Source/Textures/)，没有新增纹理。51 个包合计约 5.82 MiB，单个挂点只装配其中一个。
- D 盘 `Content/` 联接至 `F:/FPSGAMEData/Content/`，新增包位于 `/Game/Weapons/TacticalDevices20260913/RailLock20261219/SM_Lock_<枪系>_<枪身序号>_<槽号>_<设备>`。原模型包保留。编辑源按挂位拆成 17 个 .blend，每个按 RL、BL、FL 分集合，默认显示 RL。参考体只用于装配对齐。

## 批次与恢复

本目录 capture.ps1 通过 WeaponRailSources.cpp 的 RailHardware 模式从 UE 读出 LOD0 装配网格。survey.py、plan.py 采样轨面，form.py、solve.py、masters.py 建模并输出 UE 数据与编辑源。host.ps1 在 [独立宿主](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/Stage/) 内调用 author_ue.py，publish.ps1 只发布新增目录。工作文件在工程 Work/RailLock_20261219。图片使用分色网格投影，蓝绿色用于标示夹座。

[输入](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/Inputs/) 为改造前网格。[发布时清单](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/published.json) 记录资产指纹及首次编译。发布后首轮装配暴露出 HK416 切换设备时的微位移偏差，按读回数据更新了四组偏移。最终以 [校准表](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/calibrated.json)、[收尾回执](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/release.json) 和 [正式装配导出](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/Fitted/) 为准。离线接触以 0.001 mm 内移为判据。未运行游戏，未验收动态手指、各级 LOD 切换与联机表现。

[代码差异](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/Release/RailLock_R2.patch) 和 [修改前文件](F:/FPSGAMEData/ArtProduction/RailLock_20261219/Wrap_R2/Before/) 保存本批依据。按差异逐段合并恢复并重建 FPSGAMEEditor，保留并行修改。新增包可由 Stage/Content 对照 published.json 恢复。NAS 备份待登记。
