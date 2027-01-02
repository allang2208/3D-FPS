# 罐装汽水独立制作入口 · IT-DRINK-SODA-R01

适用版本为 `SodaCan20261003`。保存 [Dkalq Studio 来源记录](https://www.fab.com/listings/685c71b6-e33d-4262-9149-0a01787e0d85) 及项目使用范围。已恢复生产所需三张 PNG，原 Fab 的 FBX、元数据与旧 TIFF 未找回。不要将这些游戏制作文件视为原 Fab 下载包。

从 FPSGAME 工程根运行，使用 Python 3.11、NumPy 和 Blender 5.1.2。每次选择新的批次名。

```powershell
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/DrinkCloseout/SODA/rebuild.py official can-next
```

1. [输入清单](inputs.json)使用罐体和独立图标两份编辑母版。运行器与相邻 [WATER 目录](../WATER/) 共享 `rebuild.py`、`export_blender.py` 和 `compare_fbx.py`，离线复取时须一同保留这三个文件。汽水不读取矿泉水的制作数据。
2. 两份母版各自带有完整 4096×4096 的 Color、Roughness、Metalness PNG。逐张比对两份内嵌数据，取出一致的原始字节，在独立副本重绑为 `//Textures/` 相对路径。旧导入材质遗留的四个 TIFF 数据块未接入现役网格材质，仅在工作副本中解除。保留图标母版相机。
3. 新生成的 `Work/DrinkFab-01a2cd38/SODA-<批次>/isolated` 内包含 `Local_SodaCan_Authored.blend`、`Local_SodaCan_InventoryIcon.blend`、`Textures`、`Export/SM_SodaCan.fbx` 及 `manifest.json`。新清单用本次解出的三张 PNG 替代旧制作脚本指向的已缺失缓存。勿回放旧 `author_soda.py`，勿将临时目录登记成 UE 长期导入源。日后实际重导时先按制作规则把批准的输出落盘，在正式入口更新取用位置，再按项目 V4.2 队列执行。
4. `trial` 与 `official` 各自重新生产，后者先检查索引再取材。生产进程退出后才读取历史对照 FBX 和 UE 包。原作者按厘米导出，转回米制后保存工程。再次导出的 17 组数组中 14 组完全一致。顶点与定稿按原单精度单位往返算法对应，最大差异 9.54×10⁻⁷ cm。法线去重表及索引随浮点变化，展开全部 36,064 个面角后的法线最大夹角 0.02138°。碰撞、UV、材质与拓扑均一致。三份 PNG 与 UE 导入摘要逐一相符。
5. 保留现用 FBX 和游戏包。详情记录在批次内的 `evidence.json`。本命令不写正式资产，不执行 UE 导入或图标渲染。
