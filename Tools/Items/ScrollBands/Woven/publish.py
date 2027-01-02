"""Check current scroll visuals. Pass --restore-missing to install only absent approved icons."""
import runpy
from pathlib import Path

if __name__ == "__main__":
    script = Path(__file__).resolve().parents[4] / "Tools/AssetHygiene/SourceConsolidation/WovenCloseout/visuals.py"
    runpy.run_path(str(script), run_name="__main__")
