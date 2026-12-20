# QBZ-191 导轨与握把 · Contact R1

2026-12-19 已写入正式工程，FPSGAMEEditor 已构建。前期尺寸依据见排查记录（本机资料）。

三款装配投影（本地历史图） · 夹座接触面（本地历史图） · 过载抬升（本地历史图） · [最终资产清单](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/final.json)

| 枪身 | 导轨和槽位 | UE 正式包 |
|---|---|---|
| 原厂 | 沿用护木前段两侧原有短轨，保留双挂 | 原厂枪身未替换 |
| 碳纤维螺旋过热 | 左右固定框各加一段短轨，保留双挂。新增 3912 个 LOD0 三角面 | `/Game/Weapons/QBZ191/Obsidian20261216/SK_QBZ191_Obsidian_Manny` |
| 散热鳞甲 | 固定前后端之间增加连续长底轨，后段装握把，前段单挂。新增 5268 个 LOD0 三角面 | `/Game/Weapons/QBZ191/Argent20261217/SK_QBZ191_Argent_Manny` |

两款传说保留四级 LOD，共用 `/Game/Weapons/QBZ191/TacticalSeat20261219` 下的 M_Q191_Seat 材质、4K BC、ORM 和 N_DX。每款传说新增一个材质槽。左右手电位于 `/Game/Weapons/TacticalDevices20260913/DualFit20261008/QBZ191/SM_flashlight_1` 和 `SM_flashlight_2`，更换夹座，沿用 Emitter 与 AimGuide。两款镭射按所属系列调用已有 QBZ191_argent_1 平底网格，五个挂点独立定位。原镭射导入清单保留。

[装配](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) · [握把](../../../Source/FPSGAME/Weapons/QBZ191Attachments.h) · [改枪规则](../../../Source/FPSGAME/Weapons/GunsmithSystem.cpp) · [源码差异](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Release/QBZ191_Contact.patch)

散热鳞甲关闭副槽，优先保留主槽。只有副槽有设备时迁入主槽，保留解锁。改枪台、工匠界面、图标与资源预加载同步调整。五类握把分别按枪身和夹座定位，普通垂直和战术垂直保留原动作。

## 制作与恢复

- [制作源](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Source/) 中 ObsidianTwin.blend、ArgentBridge.blend、QBZ191_Light_1.blend、QBZ191_Light_2.blend 对应双轨、长底轨和左右手电。Textures 同时保存 Blender 与 UE 法线。原枪身和握把取自[既有 UE 静态帧导出](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Rails/)，镭射输入保存在 [Inputs](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Inputs/)。
- 工程内本目录的 finish.py、form.py、solve.py、contact.py 生成材质、几何和初始挂点。stage.py 与 host.ps1 在独立 Stage 中调用 author_ue.py，publish.ps1 仅交换两款枪身、左右手电并新增四个材质相关包。finish_lights.ps1 使用正式工程的原生命令行工具补齐左右手电切线。中间文件在 `Work/QBZ191TacticalSeat_20261219`。已发布批次不可原地重跑。
- [替换前](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Before/) 中 Replaced_ 文件是正式包原件。[首次发布](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/published.json) 记录导入版，[最终回执](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/final.json) 记录手电切线处理后的哈希。恢复 R1 时枪身与四个新增包取自 [Stage/Content](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Stage/Content/)，两只手电取自 [Release](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Release/)。只使用清单列出的包。回退时先核对现用包与回执哈希，保留后续改动，按源码差异逐段反向合并。RedLaserAssets.h 的旧版按本次新增的装备分支还原，其他工作不整体覆盖。新增材质及贴图需保留至无引用。NAS 备份未确认。

## 贴合范围

[离线接触结果](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/saved_contact.json) · [七片鳞甲运动采样](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/saved_motion.json) · [构建记录](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Release/build-20261219-193142.log) · [切线处理](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Release/finish_lights.log)

readback.py、saved_contact.py 和 saved_motion.py 使用 UE 保存后回读的导轨、手电和七片鳞甲，组合既有枪身、握把与镭射 LOD0。15 处设备夹座和 15 处握把在目标位置未检出交叉，沿接触方向内移 0.00035 mm 均检出交叉。此值是计算容差。75 组设备与握把、18 组双挂未检出交叉。按材质位移公式重放 1 至 5 层过载，腰射和开镜各取 57 个相位，共 570 组，甲片与轨道、设备、握把未检出相交。图为离线模型分色投影。

隔离项目只读 Python 命令在完整导出四组数据后有两次退出异常，日志见 [首次](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/readback_first.log) 和 [第二次](F:/FPSGAMEData/ArtProduction/QBZ191TacticalSeat_20261219/Contact_R1/Release/contact.log)。独立的资产保存、项目编译及原生手电切线处理成功。没有开启交互编辑器或运行游戏。手部动作、切换 LOD、换弹、联机表现留待实机确认。
