# 11 款药水的 V2 腰封

IT-POT-LABEL-R01 的正式复取入口是同目录的 `entry.json` 和 `rebuild.py`。从 FPSGAME 工程根使用 Python 3.11，原制作环境使用 NumPy 2.4.6、Pillow 12.3.0。每次指定新批次名，脚本拒绝覆盖已有目录。

```powershell
python -B -I -X utf8 Tools/AssetHygiene/SourceConsolidation/PotionCloseout/LABEL/rebuild.py official label-02
```

1. `entry.json` 按物品保存已认可的 11 张 LabelsAI_R2 原画指纹、裁边、工艺和 UE 键。保留 `Tools/AlchemyWorkbench/author_potion_waistband_v2.py` 的原始生产算法，跳过导入时的生产目录初始化和无关的模型步骤。
2. 在新的 `Work/PotArt-01a2cd38/LABEL-<批次名>` 内，用独立 Python 进程运行原有的 `build_all_textures` 和 `height_to_normal_dx`。子进程的素材读取只允许本轮输入。生产的 PNG 和纹理清单写在 `output`。
3. 退出后由父进程按相对路径、SHA-256 核对 44 张 2K 贴图与 33 张 UE 贴图，再核对导入回执、11 个物品的腰封材质、共享主材质及材质包内三种纹理资产路径。详见批次根目录 `evidence.json`。不调用 UE，不更改正式纹理、材质和配置。

第一次建立索引时用 `trial` 从正式脚本和原画生成。已存在的索引不会覆盖。脚本、原画或版本发生变化后须单独登记差量。本项排除定神熏香油及其他饮料。
