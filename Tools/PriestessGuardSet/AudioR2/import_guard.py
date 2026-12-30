"""Queue-only release, scoped to fresh PriestessGuard R2 packages."""
from pathlib import Path
import json
import os
import sys

tools = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(tools / "Build"))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)

import unreal
sys.path.insert(0, str(tools / "AudioPipeline"))
from import_audio_ue import run_import

root = (tools.parent / "Content").resolve().parent
batch = "AudioR2_20261229"
spec = root / "ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Audio" / batch / "import_spec.json"
receipt = root / "ArtProduction/PriestessGuardSet20261222/Stage5Lord" / batch / "import_receipt.json"
for item in json.loads(spec.read_text(encoding="utf-8"))["sounds"]:
    pkg = item["destination_path"] + "/" + item["asset_name"]
    if not pkg.startswith("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/Audio/R2/SW_PG_") or unreal.EditorAssetLibrary.does_asset_exist(pkg):
        raise RuntimeError("Not a fresh PriestessGuard R2 package: " + pkg)
os.environ["FPSGAME_AUDIO_IMPORT_SPEC"] = str(spec)
os.environ["FPSGAME_AUDIO_IMPORT_RECEIPT"] = str(receipt)
run_import()
