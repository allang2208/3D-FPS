# 四份旧 Fab 模型来源的核对与贴图复取

七个失效的模型导入项分别对应烤鸡腿一件及羊肋排、香肠、大羊排各自的生熟两件。后面三对的 UE 源几何逐对相同，材质和挂点必须分开取用。生鸡腿原 FBX 仍在，不能用它覆盖烤鸡腿。

在工程根目录以本机 Python 3.11、NumPy、Pillow 和 UE 5.8 附带的本地解压库执行。读取 UE 编辑源数据时沿用 [WeaponCloseout](../../../WeaponCloseout/) 的 blocks.py 和 mesh_layers.py，不启动编辑器。标签取 CHICKEN、RIBS、SAUSAGE 或 LAMB，每次指定新的输出目录名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/CHICKEN/Audit/restore_inputs.py CHICKEN LocalProof01
~~~

输出位于 `Work/RoastAudit-01a2cd38/<标签>-<批次>`。每组检查生熟两个包的 MeshDescription、材质和贴图，重组源数据并逐字节对照。对每组的五张 4K JPEG 核对 UE 记录的原始 MD5 并保留 SHA-256。此脚本不重新压制图像，也不复原失效 FBX 的历史字节。

正式复建使用各组的 `rebuild.py` 和输入清单。各组正式复取导出在 [本轮留存目录](F:/FPSGAMEData/ArtProduction/StorageLayout/RoastClose-20270101-01a2cd38/) 的编号子目录下，取 `SourceMap.json` 逐物品查找 `VerifiedExports` 及对应原图。该目录只留已经比对过的重导文件，不是制作母版。原始导入记录仅供追溯。不得直接回放仍指向旧 Fab 缓存的脚本。重导时先核对物品材质和纹理通道，按 V4.2 队列另行操作，禁止将临时目录作为新源。
