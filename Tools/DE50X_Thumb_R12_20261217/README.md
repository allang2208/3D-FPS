# DE-50X × V9　R12 空仓换弹拇指校正

[制作目录](../../Docs/Production/README.md) · [B-02 迁移和恢复](../../Docs/Production/DesertEagle-B02-20270101/README.md) · [动作分支说明](../../Tools/AssetHygiene/DesertEagle-B02-20270101/README.md)

R12 是标准七段时间轴和空仓换弹的认可可编辑源。[R12 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Thumb_R12/DE50X_V9_Standard_R12.blend)保留原骨架、手部校正、枪机、相机和声音。空仓动作使用 6322–6730 帧，保留枪身控制轨 R11_CatchLift。R13 只在普通检视增加右食指局部修正，[R13 文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Index_R13/DE50X_V9_Standard_R13.blend)保留作为正式成品与比对依据。

## 当前制作入口

在正式工程根使用以下命令，工作名必须未被占用。由 [assemble.py](../AssetHygiene/DesertEagle-B02-20270101/assemble.py) 按[现役索引](F:/FPSGAMEData/ArtProduction/SourceAssets/ProductionMasters_20261228/Editions/DesertEagleCollection_20261230.json)装入登记的输入，再在隔离目录中执行 [set12.py](set12.py)。

```powershell
python -B -X utf8 Tools/AssetHygiene/DesertEagle-B02-20270101/assemble.py DE50X_Action_Edit01
```

生成的两份可编辑工程位于该工作目录的 Assets/Weapons/DesertEagleArt20261216/Generated12 和 Generated13，几何 FBX 和配套动作曲线分开放在 Products。使用时保留生成目录的相对贴图层次。编辑时可以修改现役动作、蒙皮修正和独立检视数据，认可结果发生变化时另行签收，不能沿用本次比对结论。

## 历史制作与审阅

原压力手势求解、空仓片段交换与原始截图见 [Notes.md](Notes.md)。原始 set12.py 与前版组装过程已归入 B-02，旧流程的工作缓存不参与当前重建。独立控制轨的旧名保留，不得据此删除现役数据。
