# 溺亡修女 Visual R12 · 正式角色衣料与水体

[制作索引](../../../../Docs/Production/README.md) · [存储规则 4.1](../../../../WORKFLOW.md#41-存储分配与文件操作边界) · [交付与恢复](../../../../SourceAssets/DrownedNun/Final_R16.md)

## 生产

1. 使用独立工作批次和已保护的原件。历史母版与审片按最终清单恢复。
2. 由工程根的 GarmentLab 环境设置 DN_BASE 为 F 盘 ArtProduction/SourceAssets/Monsters/DrownedNun，DN_GAME 为其 Game_R11，DN_ART 为其 Visual_R12，DN_WORK 为工程 Work/Monsters/DrownedNun/20261222-VisualR12。Blender 5.1 后台载入 Attacks_R10/Author/DrownedNun_R10.blend，运行 [cages.py](cages.py)。只输出物理面，保留最终褶皱、材质 UV、原始显示顶点和角色骨架。模拟层去掉卷边返回面。
3. 在 GarmentLab drape 环境运行 [water.py](water.py) 生成 DNW2.bin。所有动作共用角色局部坐标和同一时钟，缓存保留相邻两帧的对应点和八面体编码法线。裁去完全不显示的面，保留正在进入或离开画面的顶点。服务端不加载缓存，伤害判定数据不变。
4. 对正式工程依次调用 [run.ps1](run.ps1) 的 Build、Cloth 和 Surface。若只调整水面参数，使用 Optics，仅保存专用水材质和实例。Cloth 首次导入修女专用导向网格，后续沿用已导入版本。Surface 使用石像鬼喷泉的 M_HM_GF_BasinWater 在修女目录建立独立父材质，关闭固定水池的顶点偏移，改由杯骨和液面骨驱动。 [optics.py](optics.py) 和 [water.ush](water.ush) 对外部水流和水弹使用受光透射、相位扰动、视角反射与近接淡出。共享喷泉不改写。
5. 正式包恢复应成套使用 R12 的资产和代码。R11 的 DNW.bin 只包含亮度，没有 R12 的形体法线与下一采样位置，不能用作新格式。需要恢复 R11 时先保护现行版本，再按同盘 trash 记录恢复原代码及对应旧包。不要将初始导入宿主当成最终绑定版。

## 仅在要求检查时

[panels.py](panels.py) 按统一米制坐标读取母版和 FBX，附加 --fitted 选择 R12。 [sources.py](sources.py) 比对原始 4K 纹理。Before / After 为 [scene.py](scene.py) 的 D3D12 离屏检查批次，在命令行临时场景逐镜建立独立角色并定位到指定姿势，逐步等待 Chaos 模拟完成，只导出视图和数据，不保存关卡。 [archive.ps1](archive.ps1) 按最终材质读回、六块布面和检查视图生成回执。
