"""Queued UE Python entry. Writes only new CandleHusk R1 sounds."""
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
batch = "AudioR1_20261229"
spec = root / "ArtProduction/SourceAssets/Monsters/CandleHusk/Audio" / batch / "import_spec.json"
receipt = root / "ArtProduction/CandleHusk" / batch / "import_receipt.json"
for item in json.loads(spec.read_text(encoding="utf-8"))["sounds"]:
    pkg = item["destination_path"] + "/" + item["asset_name"]
    if not pkg.startswith("/Game/Monsters/CandleHusk/Audio/R1/SW_CH_") or unreal.EditorAssetLibrary.does_asset_exist(pkg):
        raise RuntimeError("Not a fresh R1 package: " + pkg)
os.environ["FPSGAME_AUDIO_IMPORT_SPEC"] = str(spec)
os.environ["FPSGAME_AUDIO_IMPORT_RECEIPT"] = str(receipt)
run_import()
