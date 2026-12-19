# Pit Viper 2011 V2 · 2026-12-18

[制作目录](../../Docs/Production/README.md) · [存储边界](../../WORKFLOW.md#41-存储分配与文件操作边界) · [上版动作与接入](../PistolFamily_20261217/README.md)

## 正式资产

保留原有物品、握点、骨架、配件路径与 Game R3 动作。V2 沿用 `/Game/Weapons/PitViper2011` 下的三个持枪网格和两款握把覆片。原骨架包和动画包不在本批写入范围内。单持左右主手共用 Single，双持分别走 Dual/r、Dual/l。手臂沿用 V9 材质和原四组 UV，补偿器、标准弹匣两槽和准星独立保留。其余可换配件沿用原模型与材质。

| 模块 | 三角面 | 贴图 |
| --- | ---: | --- |
| Upper 套筒、枪管、原厂补偿器与瞄具 | 30,976 | 4K |
| Lower 下机匣和握把主体 | 24,520 | 4K |
| Controls 控制件、标准弹匣与随动零件 | 14,905 | 4K |
| 普通覆片 / 蝮蛇纹覆片 | 12,400 / 16,500 | 保留四种既有可选表面 |

枪体 70,401 三角面，含任一覆片最多 86,901，均按制作源统计，未计手臂或额外挂件。主体按 46 个可编辑零件保留，导出时临时合并并继承原骨骼权重。

[V2 材质与贴图](../../Content/Weapons/PitViper2011/V2_20261218/) 共 16 个包。WS1 私有母材质继承动态湿润，用 ORM 的 G、B 分别驱动粗糙度与金属度。WS1 遮罩的 RGBA 依次为边沿、凹槽、AO、接触区域，B 与 ORM 的 R 同源。Blender 读 NormalGL，UE 读 NormalDX。Height 为 16 位，编码范围 ±0.125 mm，细节已转法线。独立 AO、Roughness、Metallic、Height 和 GL 法线保留为制作源。三套图各 9 张。旧款预设及可选握把材质没有改写。

## 制作与回退

[完整版本](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperV2_20261218/) 含 Export/Rigs、Export/Grips、Export/Maps、MotionSource、Recipe、Release/Content 和 Before/Content。[文件清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperV2_20261218/Files.json) · [UE 保存记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperV2_20261218/ue_import.json) · [落盘范围](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperV2_20261218/published.json)

- 回到 R3 外观时，按 published.json 中 before 非空的五个相对路径从 Before/Content 恢复原包。操作前保留后续编辑，遇到哈希变化先合并。V2 独立材质目录可保留。恢复本版可直接使用 Release/Content，保持原相对路径。新旧网格 UV 不同，不能只替换材质。
- 工作目录为工程下 Work/PitViperV2_20261218。制作依赖 SourceAssets/PitViper2011Integration20261002 的原始绑定、grip.py 中列出的两套原覆片和 Work/PistolFamily_20261217/PitViper2011 的动作缓存，后者可从 MotionSource 恢复。
- 按顺序用 Blender 5.1 后台执行 source.py、shape.py、unwrap.py、grip.py，Python 3.11 执行 fields.py、bake.py，再用 Blender 后台执行 author.py。只做表面迭代时可直接从归档的三个 npz、layout.json 和 Wrapped.blend 开始。UE 5.8 独立制作工程和原始五包备份位于 F:/FPSGAMEData/ArtProduction/PitViperV2_20261218。
- stage.ps1 在独立工程导入，publish.ps1 走批次互斥并按发布清单替换，archive.py 保存版本。制作新版本使用新批次、宿主和新清单，避免复用已保存的导入进度。旧版整枪导入脚本不会自动生成 V2 UV。
- 本次只导入资产并落盘。未打开主工程、运行游戏、渲染或进行实机验收。
