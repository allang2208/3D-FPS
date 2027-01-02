"""Independent entry for the active outlet and mould surface."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "FURNACE"))
from rebuild import run

if __name__ == "__main__":
    run("FLOW", *sys.argv[1:])
