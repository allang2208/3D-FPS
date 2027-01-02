"""Read-only compatibility route. The old scene writer is retired."""
from pathlib import Path
import subprocess
import sys

USAGE = 'Historical publisher BRN-ENCOUNTER-R01 retired. Offline recovery from the project root: python -B SourceAssets/ProductionMasters_20261228/Branches69/BRN-ENCOUNTER-R01/rebuild.py Work/BRN-ENCOUNTER-R01-Export'
if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--export" or "unreal" in sys.modules:
        raise SystemExit(USAGE)
    root = Path(__file__).resolve().parents[2]
    subprocess.run([sys.executable, "-I", "-B", "-X", "utf8",
                    str(root / 'SourceAssets/ProductionMasters_20261228/Branches69/BRN-ENCOUNTER-R01/rebuild.py'), sys.argv[2]], cwd=root, check=True)
