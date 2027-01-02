"""Soda production entry. The isolated exporter is shared with the adjacent WATER edition."""
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'WATER'))
    from rebuild import run
    run('SODA',*sys.argv[1:])
