# 第一人称手部 · V10 独立制作母版

本轮版本 `HandMaster_20261229_0104`。工程根由 `FPSGAME.uproject` 确定。统一从 [M4 原生绑定母版](Master/M4_BareArmsV10.blend) 和 [独立重建入口](rebuild_v10.py) 开始。所有支撑数据放在同一功能目录的 [Foundation](Foundation/) 内。[表面研究场景](Master/Hands_V10.blend) 只展示 V10，单位厘米。米制武器资产继续使用原生绑定母版。对象名 `M4_BareArmsV6` 和早期对象属性为现有工具保留。

## 从独立目录重建

在工程根使用 Python 3.11、NumPy、SciPy、Pillow 和 Blender 5.1。输出名必须是新的英文、数字、下划线或短横线组合。默认从本机 E 盘选择 Blender，可以用 `--blender` 指定安装位置。

```powershell
python -B -I SourceAssets/BareSkinV10_20261226/rebuild_v10.py --name MyHandRebuild
```

- 输入为本目录的制作代码、`Foundation`、`Textures` 内的认可底色和遮罩。基础重放从已烘焙的高精度切线法线开始，重新生成 DirectX 法线和食指鞍部修正。重新雕刻及烘焙时，另在工作副本中按 `fields.py` 和 `bake.py` 处理，需要 Numba。研究场景默认不渲染。
- 在 `Work/MyHandRebuild/` 读取 `result.json`、`native.json`、`cpu.log`、`Work/BareSkinV10_20261226/binding_readback.json` 及同名制作源目录内的重建结果。脚本不启动 UE、不接入正式 Content、不执行编译。它使用独立工作目录，不读取旧版手部目录。默认保留四份核心派生输入，其余 188 份在工作目录临时流中计算散列。
- `--keep-patches` 保存全套 192 份二进制输入，`--include-packages` 将已核对的 V10 皮肤包和 R12 形变表复制到隔离的 `Delivery/Content`。这些文件是恢复资料，不能据此回退当前游戏包。
- 工具按认可版本核对输入和产物。新的制作修订先另存母版、配方和目标包指纹，再建立新的基线。不能只更新散列来掩盖几何、权重或形变差异。

## 数据与版本

1. `surface.npz` 和 `rig.json` 整合了早期的区域标注、焊接和分裂顶点关系、初始表面、解剖特征、参考骨架、UV 和蒙皮权重。`surface_mask.png` 保留原始指甲及掌面区域。手部算法使用 `hand_basis.py` 和 `hand_correctives.py`，不需要加载历史版求解脚本。
2. `Armature.blend` 只保存 101 根骨骼的原生参考骨架，`Armature.json` 记录绑定约定。通用版有 20,485 个分裂顶点、37,086 个三角面、52 个蒙皮组、4 层 UV 和 16 个中性状态关节形变。M4 单独的 27 顶点细修仅应用于该武器导出。三弓、M870、Super90 的独立形变保留在各自的 NPZ 中。
3. `Profiles` 固定 192 份原生绑定输入和修正参数，含男女角色、44 份手套边界、示例姿势、手指缝修正与换布局分支。180 份常规补丁和 12 份布局转换按各自的基准散列核对。移植新枪时按实时骨架和顶点顺序重新采集，不能把任何枪的顶点补丁直接套到另一把枪上。
4. `Corrections/installed.json` 以 T11 后的 R12 为准，共 183 份外部形变表和 9 条不需要外部表的路由。绯红蔷薇使用 R12 后的 `50c954afbfc2fd54c5044dbd72a150ef.bin`。正式加载目录仍为 `/Game/ColdSteelData/FirstPersonArms/V10/` 对应的数据目录。
5. `Corrections/active.json` 记录 514 个现役候选包的角色和两次指纹，含 298 个独立手套网格。这套清单与 192 份基础绑定的统计口径不同。与 R12 发布指纹不同的包必须先获取新输入，再决定是否接入。旧版 36 个历史包不参加新母版派生。
6. `MaterialProfile` 保存 V10 男女实例、母材质、散射配置与使用的贴图包。材质重建仅使用 V10 散射配置。没有该配置时应先从本轮恢复材料取出，不能悄悄借用旧版。
7. [本批回执](F:/FPSGAMEData/ArtProduction/Characters/HandMaster_20261229_0104/) 和 [Y 盘备份](Y:/备份/FPSGAME_HandMaster_20261229_0104/) 分开保存整合前的制作源、正式包、恢复来源与独立母版。正式资产分卷按 `Production.json` 的逐文件 archive 字段查找，不能按 ZIP 文件名猜测最新版。新版本历史回放不覆盖正式包。

## 保留边界

早期流程仍有外部消费者。绑定标注和旧版快照仍保留原路径，符合条件的大 JSON 只启用 NTFS 透明压缩。旧导入、旧版迁移检查和纯历史复现脚本的旧路径不属于独立重建入口。原始制作资料的来源见本批 `Recovered.json` 和 `lineage.json`。
