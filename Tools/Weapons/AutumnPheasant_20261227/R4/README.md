# 秋林飞雉 · R4 锁相微雕

[整枪母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/R4/AutumnPheasant.blend) · [独立高度置换样件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/R4/02_Relief/Pheasant_High.blend) · [渲染与实拍视口](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/R4/) · [上版 R3](../README.md)

## R4 的范围

2026-12-28，使用 Blender 5.1。整枪保留 R3 的折开骨骼、接口和主体比例，撤下卡通式金鸟、银叶、旧边框及正面铆钉装饰。双面雕花采用同一套飞雉与莨苕卷草母图，托底和护木改用素面木纹与细金属包边。以较深木纹、柔蜡光、独立握区细菱格、钢件定向拉丝和凹处留色区分材料。图案与胡桃木源图均由内置 ImageGen 生成，原图在 01_Images。未把生成图当成实物采集或原生 4K 摄影素材。

## 锁相方案

[硬表面 v3.2](../../../../skills/_shared/ue5-hard-surface-relief-v32/SKILL.md) 的同源配准结合[武器混合 V4](../../../../skills/_shared/ue5-weapon-cad-relief-workflow/references/hybrid-v4-streamline-pom-and-mp-guard.md)。单块装饰使用两面独立的 UV0 区域，避开地砖哈希和场景世界坐标。用一张 2021 × 778 的带材质分区雕刻图，同时推导高低频高度、纯金区域、法线、留色、粗糙度及遮蔽。每一面使用 4096 × 2048 图集区域，背面修正 U 与切线法线红通道。单源没有第二张异构图需要移动对齐，Relief.json 中 ECC 只记录浮点高度和 16 位导出回读的差异。

- 整枪 `AP  /  Chase` 材质使用可调节的 Blender 节点组 `V3.2 / Fixed engraving`。一张线性高度图用于 12 次前进、4 次二分及四点接触阴影。色彩、粗糙度、金属度、法线、蜡层和 AO 共用同一偏移坐标。高度图 32 方位地平线遮蔽与五金、木件 24 射线半球 AO 分开处理。
- 高模样件使用同一张 4K 高度、Simple 细分和 Displace 修改器。整块采用单一素色材质，关闭颜色纹理、微视差和法线贴图，便于判断实际起伏。独立文件不增加整枪网格量。
- 三档网格为 54,800 / 26,280 / 15,024 三角面。三套 UV0 的 4K 采样覆盖为 95.46%、85.60%、85.26%，各自检查未发现重叠像素。每套有 11 张 4K 贴图。整枪打包了实际使用的 13 张材质贴图。所有数据图均按线性读取，基础色为 sRGB，ORM 的顺序为 AO、粗糙度、金属度。
- 已按 R3 的相同基准抽查 MW22、MW19 普通换弹基础轨道的起始、最大折开和回位，检查 M870、Super90 枪根与扳机对位。没有合成手臂叠加层、实测手指接触、制作 UE 材质实例或测量运行帧耗。Blender 节点不会随 FBX 自动转成 UE 着色器。

## 恢复

保留 R3 的制作目录和本机环境。在 `Work/AutumnPheasant_20261227/R4/Master/01_Images/` 放入原始 Pheasant.png 和 Walnut.png。使用 R3 的绑定和临时姿态输入。Python 3.11 依次运行 `contact.py`、`relief.py`、`material.py`。Blender 后台运行 `assemble.py` 保存整枪。以新母版为输入分别运行 `review.py -- check pose final`、`high.py`，独立样件运行 `high_check.py`。Python 运行 `layout.py` 统计实际 UV，按需用 `viewport.ps1` 获取真实 Blender 截图，`record.py` 收集贴图与回执并打包。`publish.ps1` 向新的 R4 目录写入，拒绝覆盖原件。
