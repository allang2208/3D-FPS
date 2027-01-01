# 沙漠之鹰 B-02 · 标准动作取源

[正式入口](../../DE50X_Thumb_R12_20261217/README.md) · [收束凭据](../../../Docs/Production/DesertEagle-B02-20270101/README.md) · [项目工作流](../../../Docs/Production/CloseoutWorkflow.md)

## 制作

使用 Python 3.11、项目已安装的 Blender 5.1、NumPy 和现有 Round13 空目录构建工具。从工程根运行，指定尚未使用的工作名称。

```powershell
python -B -X utf8 Tools/AssetHygiene/DesertEagle-B02-20270101/assemble.py DE50X_Edit01
```

[assemble.py](assemble.py) 从 [沙鹰制作索引](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/DesertEagleCollection_20261230.json) 的 standard_actions 段取出 R12、当前动作时间表和右食指局部修正数据，按相对路径放入 14 张共用贴图。启动前检查 Blender 库、贴图、字体和写入边界。后台执行正式 [set12.py](../../DE50X_Thumb_R12_20261217/set12.py)，重排七个动作条，保留演出相机、六条已内嵌声音及接触校正，生成两个可编辑场景。R13 的 615 帧、每帧 1,144 个顶点从认可的局部修正数组施加。数组中的旧机器绝对路径不作为加载入口。

两个分支分别保存和复开。Products 目录的几何 FBX 与动作曲线流分开，不能用骨架动画替代包含接触形态键的 Blender 母版。当前命令不会写入现役 Content、改写母版、启动游戏或自动退役文件。

## 边界

- 标准 R12、R13 是不同的认可用途。R12 负责完整七段与空仓拇指，R13 叠加普通检视食指。对照采用原有审核记录和从现役 R13 单独提取的只读指纹。
- 单持战术冲刺、双持、Ferro、金色子弹、配件和 V9 绑定供体仍从 [HG04 正式制作索引](../../../SourceAssets/ProductionMasters_20261228/PistolEditions/DesertEagle.json) 及专用入口取用。未移动这些源，也不重跑已核销的整枪专项。
- [archive.py](archive.py) 为这次备份和回读工具，保留操作依据，不能作为下一批退役的授权。历史复原在独立目录进行。原包中 Project 表示 D 盘正式工程根，FData 表示 F 盘 FPSGAMEData 根。当前重建不读取历史归档。
