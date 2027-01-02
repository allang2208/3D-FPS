# 《炼金手记》V2 制作与复取

对应 `BK-ALCHEMY-R01`。正式物品为 `alchemy_manual`，资产位于 `/Game/Building/AlchemyManual20261221`。[输入清单](entry.json)按 SHA-256 登记 31 份材料与脚本。每次在 FPSGAME 工程根使用新的批次名。

```powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/BookCloseout/ALCHEMY/rebuild.py'
python -B -X utf8 $tool trial AlchemyTrial02
python -B -X utf8 $tool official AlchemyOfficial02
```

- 使用 Python 3.11、NumPy 2.4.6、Pillow 12.3.0、OpenCV 5.0.0、Playwright 1.65.1、Edge 159 和 Blender 5.1.2。当前 Playwright 位于用户安装的 Python 模块目录，启动时需允许其导入。排版器只允许工作区内本地资源，使用临时独立浏览器配置。运行前须能启动无界面 Edge 及后台 Blender。
- 每轮仅在 `Work/BookAlch-01a2cd38/<批次>/` 下生成工作文件。复取先读输入清单。若模型、图源、工具或配置版本改变，重新核定版次，禁止自动替换记录。生产进程不读取上次输出、私有绘图目录、退役卷或历史素材库。比较阶段在生产进程结束后单独读取定稿。
- 在 [V2 可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221/)直接执行原书模脚本中的网格处理和 FBX 导出。历史来源为《主厨手记》的装订造型，本轮以已经完成对象及材质改名的炼金版为准。四个旧魔法书未打包图像数据块均为零用户，仅在内存副本剔除，保留原版。核对闭册、装订、书签的三角面、材质槽、UV、单位、变换、对象连接与所有数值数组。时间标记及内部 ID 不作为 FBX 字节级保证。共用翻页骨架另见 `BK-LEAF-R01`。
- [原制作工具](../../../../AlchemyManual/)中的贴图算法按函数提取，原画固定为 `RawIllustrations` 的 6 份项目内 JPG。沿用设计图册的 `Vellum.png` 与主厨手记的两份字体。14 张装订纹理、1 张纸面、8 张装饰、17 张版画和 11 张药剂图合计 51 张。定神熏香油取正式图标，圣泉白鸢尾由 `SpringIrisEtching` 中颜色、明暗、法线和深度四份预合成输入重新制版，补齐 53 张。[定稿目录](F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures/)为对照依据。旧 `Etchings` 中九份同名图片内容不同，不作为替代输入。
- `evidence.json` 逐件记录导入摘要、图像与网格比对，以及生产资料访问情况。FBX 数组严格逐值比较，52 张插画、装订和装饰贴图要求文件字节一致。3K 纸面使用 Edge 做羊皮纸与边框的正片叠底，试制中同一像素曾出现两个通道各差一级。纸面单列记录精确散列及通道偏差，只允许 21,233,664 个 RGB 通道中至多 16 个发生不超过 1/255 的舍入差。始终保留正式发布图，不从参考图回填像素。
- 未重渲染背包图标，不运行 UE 或游戏。复取副本不得直接写回正式库或登记为 UE 长期导入路径。
