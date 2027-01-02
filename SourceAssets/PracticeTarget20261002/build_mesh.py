"""Compatibility entry for the approved offline production branch."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    project = next(p for p in Path(__file__).resolve().parents if (p/'FPSGAME.uproject').is_file())
    main = project / 'SourceAssets/ProductionMasters_20261228/WorldRoutes/WRT-TARGET-R01/rebuild.py'
    runpy.run_path(str(main), run_name='__main__')
