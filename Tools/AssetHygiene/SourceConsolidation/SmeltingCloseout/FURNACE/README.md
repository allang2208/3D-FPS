# SMT-FURNACE-R01　冶炼高炉和炉口黑烟

高炉的现役制作入口是 [BlastFurnace.blend](../../../../../SourceAssets/BlastFurnace20260923/Authored/BlastFurnace.blend)。炉体和 35 张正式纹理都已封入该工程。由 [inputs.json](inputs.json) 固定可编辑工程、导出脚本和 Blender 版本。工程根执行以下命令，批次名换成未使用的字母数字组合。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/FURNACE/rebuild.py trial Furnace01
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/FURNACE/rebuild.py official Furnace02
~~~

本机使用 Python 3.11、NumPy、Blender 5.1.2 和 UE 5.8 的离线解压库。每轮只将指纹登记的两件输入交给后台 Blender。产物在 `Work/SmeltFurnace-01a2cd38/FURNACE-批次名/isolated/SourceAssets/BlastFurnace20260923/Authored` 内，包含新 FBX 和可复原原图的 Textures 目录。Blender 退出后才读取正式 FBX 和 UE 包。复取时使用同一份正式输入清单并拒绝指纹漂移。两轮均不调用引擎。

## 炉体与材料

- 制作脚本 [author_blast_furnace.py](../../../../../SourceAssets/BlastFurnace20260923/author_blast_furnace.py) 留作设计和修改参考。单独重跑会出现点序、布尔几何及分面差异。需要与已有资产一致时从封装工程导出。
- 炉体占 6 × 5 × 11 个格，120 × 100 × 220 厘米。保留 `CTF_UseComplexAsSimple`、Nanite 和 7 个材质槽。调色板的抽屉分类沿用后续 [drawer-verify.json](../../../../../SourceAssets/BlastFurnace20260923/drawer-verify.json) 的“其他”。两座铁匠炉棚炉体沿用 [HillsBlacksmithYard.cpp](../../../../../Source/FPSGAME/WorldGeneration/HillsBlacksmithYard.cpp) 的砖石槽覆盖。
- 原 FBX 的 26,204 个三角面中有 58 个极小面未写入已保存的 UE 源网格。逐面记录零基序号和面积，保留原 FBX 和 26,146 面的 UE 版本。复建会对照剩余面的方向、UV、法线和材质。重开工程计算的切线和副切线有约 10⁻⁷ 的浮点分量差。
- 沿用 [Normandy 库图取用清单](../../../../../SourceAssets/BlastFurnace20260923/Authored/library-textures.json)。每槽恢复 BaseColor、Normal、AO、Metallic、Roughness，核对原 PNG、UE 导入摘要和材质绑定。7 张 Height 只保留作制作输入，早期程序图配方不覆盖现役库图。

## 黑烟

[三层黑烟](../../../../Fluids/author_furnace_black_smoke.py) 在局部坐标（−18, 0, 208）厘米处起烟，和装料口顶缘 220 厘米有高度差。图集与滚动烟材质沿用 FX-WORLD 的公共输入。复取核对已保存 Niagara 系统、三发射器、热量、点火、加料、雨和近景开关。V4 备份保留作 V5 之前的独立回退，不作为当前入口。

执行留存的 UE 安装脚本需另行按 V4.2 排队。这里不导入、不改正式包，也未运行画面或玩法验收。
