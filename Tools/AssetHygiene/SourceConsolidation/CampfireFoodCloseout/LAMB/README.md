# 生熟大羊排 · CF-LAMB-R01

[本批输入清单](inputs.json)列出 [LargeLamb20261014](../../../../../SourceAssets/LargeLamb20261014/) 的生熟可编辑母版、三份生肉贴图、独立环境遮蔽图和导出标定。生、熟版本有相同的几何和不同的材质。正式生肉三张贴图均须匹配 [骨面更新回执](../../../../../SourceAssets/LargeLamb20261014/raw-bone-fix-saved.json) 中的 SHA-256。原工程 Blender 世界 Y −0.035 至 −0.065 米处对应 UE 的 +Y 骨端。保留这次修订，禁止从 `BeforeRawBoneMask` 回退。双手与烤叉挂点另按现役动作和配方使用。

## 离线取用

从 FPSGAME 工程根使用 Python 3.11、NumPy 和本机 Blender 5.1.2。每次选择未使用的批次名。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/LAMB/rebuild.py'
python -B -I -X utf8 $tool trial FirstRecipe01
python -B -I -X utf8 $tool official FormalRead01
~~~

工作副本位于 `Work/RoastPairs-01a2cd38/LAMB-<批次>/product/`。两轮分别从空目录取材。仅将已登记输入提供给无界面 Blender，禁用自动脚本和网络。场景使用已打包图像，导出器不访问 Fab 缓存、退役卷、其他工作批次或 UE 文件。Blender 退出后另用本机的 UE 5.8 解压库及 FBX 读取器对照正式包。原模型、旧回执、正式包及背包图标均不覆盖，不启动 UE 或运行游戏。

| 阶段 | 可编辑母版 | 新生成分件 | 现役材质 |
|---|---|---|---|
| 生 | `RawLargeLamb_Editable.blend` | `Raw/SM_RawLargeLamb.fbx` | `M_RawLargeLamb` |
| 熟 | `RoastedLargeLamb_Editable.blend` | `Roasted/SM_RoastedLargeLamb.fbx` | `M_RoastedLargeLamb` |

- 旧导入记录指向 `wktpfaks.fbx`，记录的 MD5 为 `9d73851fde4f06cfc1474d5e86177d23`。新 FBX 由 Blender 独立重导，属于可复建发行分件。制作清单不声称恢复原 Fab 文件字节。
- [八张纹理的取用](inputs.json)按 `product/reimport.json` 的阶段和通道对应。生肉采用本地 2K PNG，法线为 OpenGL 格式，按原导入步骤翻转绿色通道。熟肉的底色、粗糙度、法线和高光为母版中打包的 4K JPG。母版未嵌入的 AO 已单独从 UE 来源图的完整载荷取回并登记在 [恢复记录](ao-source.json)，全部八份图像逐一对应各自 UE 导入摘要。保留材质参数及图标工程。后续授权重导前，先将选定分件与纹理发布到稳定生产位置，沿用 `/Game/Items/Consumables/LargeLamb20261014/{Raw,Roasted}` 的各自物品包、`MatID_1` 和一份 NDOP26 碰撞。不要把工作目录写成正式导入源，不直接回放旧缓存脚本。
- 导出保留厘米原点和顶点序。每阶段 12,106 个顶点、24,208 个有向三角面均和 UE 的 MeshDescription 逐值对应。比较先读取 FBX 的单位、上轴及模型旋转，以厘米坐标映射 `(x, −y, z)` 并在角点展开 UV。原始顶点厘米值精确一致，UV 单分量最大偏差低于 3×10⁻⁸，法线方向最大差低于 0.000012°。FBX 的单位倍率元数据约为 0.999999978，Z 轴旋转标签约为 180.000005°，以 Blender 单精度核对。
- 基于旧 FBX 加载后保存在 Blender 的自定义分裂法线存在量化差，标定前最大夹角低于 0.27102°。用 [首轮差异登记程序](../RIBS/preserve.py) 对照 UE 生熟包逐角法线，两者给出同一修正量。单独保留 [法线差值](Inputs/normal_delta.json)，每顶点 3 个有符号 16 位数，以 1/4,000,000 为单位。这一层不含顶点、面、UV 或完整法线。仅当前顶点、面序和原始法线指纹全部符合时，在私有导出进程的法线去重前应用修正，不改写 Blender 安装、场景母版或已生成文件。如造型、法线或导出器有意修改，应重新核定。
- 两个阶段的 `evidence.json` 记录实际输入、图像指纹、几何、方向误差及原始导入依据。恢复时保留本目录和 [RIBS 共用工具](../RIBS/) 的 `rebuild.py`、`worker.py`、`compare.py`、`preserve.py`，以及 [WeaponCloseout](../../WeaponCloseout/) 的 `blocks.py` 和 `mesh_layers.py`，保持相对层级。
