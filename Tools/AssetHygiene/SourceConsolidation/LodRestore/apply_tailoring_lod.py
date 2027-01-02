"""Build the tailoring branch in a queued, disposable host only. Never install into production."""
from pathlib import Path
import sys
import unreal as u

PROJECT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(PROJECT/"Tools/Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
sys.path.insert(0,str(PROJECT/"Tools/AssetHygiene/SourceConsolidation/LodRestore"))
from lod_guard import Batch, checked_levels
batch=Batch(u,__file__,"tailoring")
ed=batch.editor
assets=batch.lib
tools=u.AssetToolsHelpers.get_asset_tools()


# The historical installer is pinned by TF-SHARED-R01. Repair only the staged 3-LOD asset.
for name,row in batch.rows.items():
    mesh=batch.nodes[name]
    if mesh.get_editor_property("nanite_settings").enabled or not mesh.find_socket("TailorWorkOrigin"):
        raise RuntimeError("Expected the signed R2 workbench and work socket")
    checked_levels(ed,mesh,row,True)
    batch.stage(mesh)
batch.commit()
