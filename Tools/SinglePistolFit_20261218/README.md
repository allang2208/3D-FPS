# 单持手枪冲刺握点与背包图标 · 2026-12-18

[项目入口](../../Docs/Production/README.md) · [Game R3](../PistolFamily_20261217/README.md) · [Viper V2](../PitViperV2_20261218/README.md) · [发布清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SinglePistolFit_20261218/published.json)

## 单持

[动画实例](../../Source/FPSGAME/Weapons/FPSGunplayAnimInstance.cpp) 的单持分支限定为 R5/Single、R3/M1911/Left、R3/PitViper2011/Single 和 Left。按两个源姿势中 WPN_root 相对惯用手的变换混合，转换回原父骨空间。枪根比例与各活动件原通道不变。支撑手仅在两端相对枪身的位置差小于 0.22 厘米且旋转差小于 0.025 弧度时参与无拉伸双骨 IK。松手动作和双持独立轨道沿用各自控制。

[原路径单持网格](../../Content/Weapons/PitViper2011/Integrated20261002/Single/) 保留 Viper V2 枪身、机械分件、枪根、V2 材质和原骨架，手臂从旧版基姿切换到夜鹰定稿的 V9 蒙皮。主手 24 个接触修形，左主握另有镜像基姿和修形。1911 [左手单持](../../Content/Weapons/PistolFamily/R3/M1911/Left/) 增加镜像修形，右主握保留已导入的 R5 修形。修改的是动画曲线，原有动作时钟、枪身运动、声音及手枪物品定义不变。装备覆片沿用原槽位，三块纹理覆盖区按夜鹰两块木握片及框架前沿重新贴合。

## 图标

[背包抓取](../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp) 排除隐藏手臂和停在视野外的备用弹匣。仅两款手枪的游戏内动态缓存键和灯光单独更新。1911 菜单文件名沿用 ue_nightjar_n9，ue_m1911 同步更新。Viper 更新 ue_pit_viper2011。目录图与游戏动态配件抓取独立。[握把资源选择](../../Source/FPSGAME/UI/ColdSteelIconGrip.h) 让后台目录抓取和游戏内装配使用同一条枪匠配方。无玩家实例时，从枪匠目录只读加载对应武器，避免访问未初始化的子系统。图标和原生资产位于 [ColdSteelData/Icons](../../Content/ColdSteelData/Icons/)。

## 恢复和制作

- [制作归档](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SinglePistolFit_20261218/Files.json) 包含本批 Before、Release、Recipe、Export、采样输出与构建回执。按 published.json 的相对路径逐项恢复资源，代码按本批差异合并，保留并行修改并重建 FPSGAMEEditor。动作库及骨架的曲线元数据、单持网格和图标应一起恢复。
- 工作目录为 Work/SinglePistolFit_20261218，独立宿主为 F:/FPSGAMEData/ArtProduction/SinglePistolFit_20261218 下的 Stage 和 Edit。Stage 持有原始包副本，Edit 只保存这批编辑。重做用新目录，避免复用已有进度或覆盖旧版。
- 依赖 Work/Nightjar_Game_20261217、Work/PistolFamily_20261217、Work/NightjarN9_20261217、Work/PitViperV2_20261218 和 F 盘两款枪定稿制作源。Python 执行 curves.py，Blender 5.1 后台执行 arms.py、overlay.py、icons.py 和 icons.py -- --viper。edit.ps1 -Task install 在独立工程导入，publish.ps1 走互斥并核对原包指纹，archive.py 归档。正式内容一律从工程 Content 入口发布。
- 此次按用户要求检查单持。stage.ps1 和 edit.ps1 的 read_pose 从 UE 压缩动作读回骨骼与蒙皮。compare.py 输出离线姿态图。native.ps1 通过 [单持检查分支](../../Source/FPSGAME/Weapons/SinglePistolSprintReview.h) 调用实际动画实例，无存档和游戏场景。inventory.ps1 用项目背包生成流程输出默认图与指定配件图。未运行 PIE。[原生测量](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SinglePistolFit_20261218/native.json) 记录每种组合 8 个步态位置、每个位置来回 41 个混合样本，误差是实际握点与按两端源动作用手掌空间插值得到的握点之差，不代表每个手指顶点到枪的表面间距。
