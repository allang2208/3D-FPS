# 药水背包图标和女巫小屋图标

IT-POT-ICON-R01 的正式复取入口是同目录的 `entry.json` 和 `rebuild.py`。从 FPSGAME 工程根使用 Python 3.11，原制作环境使用 NumPy 2.4.6、Pillow 12.3.0、zlib 1.2.13。每次指定新批次名，脚本拒绝覆盖已有目录。

```powershell
python -B -I -X utf8 Tools/AssetHygiene/SourceConsolidation/PotionCloseout/ICON/rebuild.py official icon-02
```

- 输入为 `PotionModelUpgrade20261220/FinalIconRenders` 的 11 张背包成图母版与 1 张三瓶组合母版，以及 `Tools/AlchemyWorkbench/render_potion_icons_v2_20261220.py` 的正式配方。早期 `PotionIcons20261220/Backup`、旧回执和游戏成品不能作生成输入。
- 独立进程将每张 512×1024 RGBA 母版解码，再从像素计算 PNG 行滤波、压缩数据、CRC，保留颜色和作者信息。512 像素的三瓶组合图调用原合成步骤，以 Lanczos 缩至 256 像素。两种输出均写在 `Work/PotArt-01a2cd38/ICON-<批次名>/output`。
- 子进程退出后，逐文件核对成品 SHA-256、RGBA 像素、尺寸、相机元数据和对应模型。记录 5 份可编辑工程、44 张 2K 贴图及升级轨道 11 取用入口，批次根目录的 `evidence.json` 保存依据。
- 首次登记用 `trial` 从认可母版生成指纹和分支关系。已存在的索引不会覆盖。若重新设计瓶体、相机、材质或灯光，须另行登记并使用原正式渲染脚本在隔离环境重新生产成图母版。本入口限于从已认可的成图母版复建分发图片，不运行 Cycles、生成审阅图或启动 UE。
