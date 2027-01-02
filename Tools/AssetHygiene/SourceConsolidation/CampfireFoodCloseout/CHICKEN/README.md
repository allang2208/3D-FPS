# CF-CHICKEN-R01　生鸡腿与烤鸡腿

使用 [正式输入清单](inputs.json) 及相邻 [RACK 共用工具](../RACK/)。工程根运行 Python 3.11，依赖 NumPy、Blender 5.1.2、UE 5.8 的离线解压库以及 [blocks.py 与 mesh_layers.py](../../../WeaponCloseout/)。每次独立复取时使用新批次名。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/CHICKEN/rebuild.py'
python -I -B -X utf8 $tool trial ChickenTrial02
python -I -B -X utf8 $tool official ChickenOfficial02
~~~

烤鸡腿原导入项为 `Roasted_Chicken_Leg_wd5ffbnaa_High.fbx`。新入口不需要旧 Fab 路径。此处交付的是授权项目内定稿模型的重建能力，不代表恢复原 Fab 下载包或原 FBX 字节。授权与原始制作依据仍见 [生鸡腿制作记录](../../../../../SourceAssets/RawChickenLeg20261014/) 和 [篝火制作记录](../../../../../SourceAssets/CampfireCooking20261014/)。

1. 生鸡腿用 `RawChickenLeg_Editable.blend` 和独立烘焙的三张 PNG，保留 `M_RawChickenLeg`、法线绿通道翻转和细微皮肤起伏。新导出与已保存的生鸡腿 FBX 八组数组全部相同。
2. 从 `Prepared/roasted_chicken_leg_Icon.blend` 取唯一的三维网格和四张内嵌 4K JPEG。重新绑定本地相对地址，保留独立可编辑副本。只导出选中的网格，不导出摄影机、灯光。工作副本沿用引擎原始槽名 `MatID_1`，正式指定材质为 `M_RoastedChickenLeg`。AO 第五张源 JPEG 从现役 `/Game/Items/Consumables/ChickenLeg20261014/Roasted/T_RoastedChickenLeg_AO` 的原始图像数据段提取。该贴图包是登记的必要输入，保留完整源层。烤制版的法线不翻转绿通道。三张 PNG 和五张 JPEG 与对应 UE 导入摘要逐件一致。
3. 成品由两份可编辑母版独立导出，不读取已导入的静态网格作为制作源。导出完毕后离线读取 UE 的编辑源。生熟各 2,505 顶点、5,006 三角面。有向三角索引与材质分配逐面一致。烤鸡腿顶点位置完全相同，UV 最大单分量差 2.99×10⁻⁸，分裂法线经 Blender 自定义法线存储往返后最大夹角 0.04802°。保留现役包，不以此复建结果直接覆盖。
4. 输出位于 `Work/RoastRack-01a2cd38/CHICKEN-<批次>/isolated`。以本次 `source-map.json` 选材质和贴图，几何取 `Prepared`，源图取 `Textures`。上一级 `evidence.json` 保留两种来源、逐角对照和误差。后续重导先按工程规则落到耐久来源并走 UE 统一队列。不要回放依赖旧缓存的导入脚本，也不要将临时路径写入正式包。未运行 UE 或重新渲染图标。
