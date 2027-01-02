# 穿戴模型制作与恢复

先从[制作索引](../../../../Docs/Production/WearableCloseout-20270101.md)确认物品、版本和保留分支。使用同一工程内的 [WearableEditions](../../../../SourceAssets/ProductionMasters_20261228/WearableEditions/) 和已安装的 Blender 5.1。Python 需要 3.11 或以上，整件取用要有 Pillow。若 Blender 不在工程默认位置，可设置 `FPS_BLENDER_EXE`。所有命令在 FPSGAME 根目录执行，工作名每次换用未占用的新名称。

## 只取一个模型

用完整包名查 `Shared/index.json` 的 `modelOwners`。例如复取只在怪物身上使用的观星长袍。

```powershell
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/WearableCloseout/retrieve_model.py /Game/Characters/ModularOutfit20260924/ObservatoryScholarSet20261208/Robe/Jason/Pavel/SK_Pavel_ScholarRobe_A PavelRobe01
```

`Work/PavelRobe01` 下的 FBX 为可移植的 LOD0 交换文件，`scene-00/Editable` 含重新打开过的 Blender 工程。查看 `Source.json` 中的材质槽、骨架和分段。槽号以 `renderLevels[].sections` 为准，`editorSlots` 可含表示不覆盖的负值。外部武器、工具和图纸宿主保持各自的制作入口。

## 整件取用

```powershell
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/WearableCloseout/build.py ue_field_hat FieldHat01
```

查 `Work/FieldHat01/ue_field_hat/Bindings` 中的选型、依赖、图标和裁片。按 `geometry.json` 的键查各个 `scene-*/Editable` 中的文件。将物品 ID 换成 `Shared` 可生成独立的公共模型与手部宿主表。每件包含自身选择涉及的公共模型，跨件统计用包名去重。

## 版本边界

- 以 UE 正式材质及应用程序有效覆盖规则为准。保留身型、本人视角、世界、拾取和配对键，避免将只参与选择的网格当成最终显示件。
- 英雄道具、角色及蒙皮的高模、雕刻、布料、碰撞、物理约束和其他 LOD 请沿用相应作者资料及原生包。重建的 FBX 不能替代这些输入。工具不执行重导或修改项目配置。
- 只读采集、归档工具用于本批证据。日常只用上述两个入口。历史工程恢复先查物品编号对应的回执与恢复卷，另解到干净工作区，勿把归档卷当作生成器输入。
