# 锅具、汤面和计时器

CK-POTS-R01 复建 9 件、27 个 FBX。保留[本组输入清单](entry.json)所列的酒馆建模工具、厨台和器皿脚本、砂锅图集、食物图集及沙漏贴图。食物贴图供原材质函数创建兼容的槽，汤面盖片与碗内成品汤的网格分开处理。成品汤另由 CK-DISH-R01 管理。

在 FPSGAME 工程根使用 Python 3.11、NumPy 与 Blender 5.1.2。每个批次用独立目录。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/CookingCloseout/POTS/rebuild.py'
python -I -B -X utf8 $script trial VesselA
python -I -B -X utf8 $script official VesselB
~~~

- [炖锅、盖和汤面](../../../../CookingWorkbench/author_cooking_props_and_stage.py)从原建模函数重新制作。跳过图标渲染时仍需建立原工序使用的 StudioWorld，将环境色设为原 0.05，对应 FBX 材质的 AmbientColor。
- [砂锅与盖](../../../../CookingWorkbench/author_claypot_and_soup.py)沿用底面归零的网格终结逻辑，保留原始 PBR 图。仅在工作副本移除合成审阅图、配菜和高度图菜肴步骤。
- [沙漏四件](../../../../CookingWorkbench/author_cooking_hourglass.py)保留框架、上层砂、下层砂和砂流的独立轴心与碰撞设置，供转动和砂量变化使用。上、下层不做底面归零。

本目录复用相邻 BENCH 中的 `rebuild.py`、`worker.py`、`compare.py`。正式对照件来自 `F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/Export`。工作输出位于 `Work/CookStove-01a2cd38/<批次>/POTS`。生产结束后核对全部 261 组数值数组、物件连接、slot、碰撞清单和 LOD 三角面数，纹理根按相对路径对应，结果写在 `evidence.json`。不渲染，不运行 UE。
