"""Read the approved inventory layout into a new offline folder. Never patch the five old C++ targets."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    entry = Path(__file__).resolve().parents[2] / 'SourceAssets/ProductionMasters_20261228/WorldRoutes/WRT-BAG-R01/rebuild.py'
    runpy.run_path(str(entry), run_name='__main__')
