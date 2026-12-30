"""Queue-only release, scoped to fresh BelltailSerpent R2 packages."""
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
spec = root / "ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio" / batch / "import_spec.json"
receipt = root / "ArtProduction/BelltailSerpent" / batch / "import_receipt.json"
for item in json.loads(spec.read_text(encoding="utf-8"))["sounds"]:
    if item["asset_name"] in {"SW_BT_Gather", "SW_BT_Resonate", "SW_BT_Release", "SW_BT_Whip", "SW_BT_Shriek"}:
        raise RuntimeError("Retired Belltail event in release manifest")
    pkg = item["destination_path"] + "/" + item["asset_name"]
    if not pkg.startswith("/Game/Monsters/BelltailSerpent/Audio/R2/SW_BT_") or unreal.EditorAssetLibrary.does_asset_exist(pkg):
        raise RuntimeError("Not a fresh BelltailSerpent R2 package: " + pkg)
os.environ["FPSGAME_AUDIO_IMPORT_SPEC"] = str(spec)
os.environ["FPSGAME_AUDIO_IMPORT_RECEIPT"] = str(receipt)
run_import()
