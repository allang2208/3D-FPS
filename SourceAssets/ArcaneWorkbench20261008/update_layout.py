"""Offline source recovery only. The old in-place editor writer is retired."""
from pathlib import Path
import runpy
import sys

if __name__ == '__main__':
    if 'unreal' in sys.modules:
        raise RuntimeError('Historical write disabled. Use the offline FieldWorks production entry.')
    root = Path(__file__).resolve().parents[2]
    tool = root / 'Tools/AssetHygiene/SourceConsolidation/FieldWorks/recover_mesh.py'
    index = root / 'SourceAssets/ProductionMasters_20261228/FieldWorks/FW-STATIONS-R01/index.json'
    sys.argv = [str(tool), str(index), *sys.argv[1:]]
    runpy.run_path(str(tool), run_name='__main__')
