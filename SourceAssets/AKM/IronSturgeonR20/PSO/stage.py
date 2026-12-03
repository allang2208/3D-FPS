"""Reuse the established Red Ridge glass, socket and material-slot importer."""
import os
import hashlib
from pathlib import Path
import runpy

HERE=Path(__file__).resolve()
PROJECT=HERE.parents[4]
DATA=(PROJECT/"Content").resolve().parent
SOURCE=DATA/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon/R20_ReceiverFit/PSO"
fbx_hash=hashlib.sha256((SOURCE/"SM_AKM_RedRidge_PSO1.fbx").read_bytes()).hexdigest()
HOST=DATA/"ArtProduction/AKMIronSturgeon/R20_ReceiverFit/PSOHosts"/fbx_hash[:16]
is_unreal=os.environ.pop("RR_PSO_PRIVATE_IMPORT",None)=="1"
if not is_unreal:
    os.environ["UE_SKIP_UBT_SDK_SETUP"]="1"
old=runpy.run_path(str(HERE.parents[2]/"IronSturgeonR19/PSO/save_mesh.py"))
entry=old["author" if is_unreal else "stage"]
entry.__globals__.update(HERE=HERE,OUT=SOURCE,HOST=HOST)
entry()
if not is_unreal:
    (SOURCE/"staged_host.txt").write_text(str(HOST),encoding="utf8")
