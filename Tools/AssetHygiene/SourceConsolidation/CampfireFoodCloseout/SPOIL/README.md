# CF-SPOIL-R01　腐败食物

以 [输入清单](inputs.json) 登记的 [低面可编辑母版](../../../../../SourceAssets/SpoiledFood20261016/) 和三张正式 PNG 为取用点。从 FPSGAME 根目录使用 Python 3.11、NumPy、Blender 5.1.2 与 UE 5.8 离线解压库运行，选择未使用的工作批次名。须保留 [RACK 共用执行程序](../RACK/) 和 [网格读取程序](../../../WeaponCloseout/) 的相对位置。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/SPOIL/rebuild.py'
python -I -B -X utf8 $tool trial SpoilTrial02
python -I -B -X utf8 $tool official SpoilOfficial02
~~~

- 定稿仅有五个紧凑碎块。保留 `SpoiledFood_GeometryMaster.blend` 的高模、种子 10162026 的程序造型和烘焙脚本、`SpoiledFood_Editable.blend` 的实际拾取面数与 UV、`SpoiledFood_Icon.blend` 的独立布光。三份工程用途不同。
- 每轮重新打开独立拷入的现役编辑工程，仅选中网格并实际导出 `SM_SpoiledFood.fbx`。保留制作槽 `M_SpoiledFood_Author`，UE 中映射为 `M_SpoiledFood`，使用独立 BaseColor、Roughness 和翻转绿通道的 NormalGL。三张正式贴图为保留输入，未重烘焙或重渲染图标。
- 两次均逐值核对八组 FBX 数组和变换，核对三张源图的 UE 导入摘要。独立解包 `/Game/Items/Consumables/SpoiledFood20261016/SM_SpoiledFood` 的编辑层，逐个核对 5,130 个顶点、10,240 个三角形及逐角 UV、法线、材质。未写 UE 或修改腐败时钟和存档。
- `Work/RoastRack-01a2cd38/SPOIL-<批次>/` 内的 `isolated/source-map.json` 描述取用关系，产物见 `isolated/Prepared`，同批 `evidence.json` 记录输入和输出差异。切勿将临时目录登记为正式重导路径。
