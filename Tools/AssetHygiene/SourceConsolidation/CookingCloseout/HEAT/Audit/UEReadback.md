# UE 5.8 命令行交叉复核

[炉具来源核对](README.md)已在包内源码网格和生产 FBX 两侧独立完成。另用项目 V4.2 队列只读提取五件模型的 Source Model，结果保存在 [UE 交叉复核回执](F:/FPSGAMEData/ArtProduction/StorageLayout/CookClose-20270101-01a2cd38/CK-HEAT-R01/UEReadback.json)。未保存游戏资产，未启动游戏。

首次探针 `read_source.py` 使用只在编辑器中有实例的子系统，命令行未能读取，保留在原回执中用于追溯。实际完成入口为 [read_lods.py](read_lods.py)，直接读取已登记的 LOD0、LOD1、LOD2。执行记录为 `0639344007431264701-e234412a41a54202b256e211235546b9`。只有在需要再次复核时，从项目根目录通过 `Tools/Build/Invoke-UEPython.ps1` 排队，以 `-ScriptPath` 指向该脚本，`-OutputPath` 指定独占日志，使用无界面参数 `-NullRHI` 和 `-NoShaderCompile`。不要绕过队列启动。读取结束后，使用 Python 3.11 从工程根目录执行下列对照，参数指向本次提取生成的全新目录。

~~~powershell
python -B -I -X utf8 Tools/AssetHygiene/SourceConsolidation/CookingCloseout/HEAT/Audit/compare_engine.py Work/CookClose-01a2cd38/source-<本次票号>
~~~

两侧共 15 档的顶点、面索引、逐角 UV、法线及逐面材质序号完全一致。各模型的碰撞盒尺寸、位置、旋转也一致。将保存包的 SectionInfoMap 分区映射应用到全局材质槽后，炒锅 LOD1 和 LOD2 对应 0、1、3、2，推杆对应 0、2、1。其余均按原顺序对应。按槽位名称核对，木材和金属没有互换。只对这一组资产和 UE 序列化结构有效。

原始数据和复核脚本另附在同目录的 UEReadback.zip 中，可按 UEReadback.json 的成员清单核对。目录及包内容变更后应重新取证。
