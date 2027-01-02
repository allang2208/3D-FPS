"""Offline reconstruction. Outputs to Work by default, never overwrites a master."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    runpy.run_path(str(project / 'SourceAssets/ProductionMasters_20261228/HubBuildAudio/HBA-SWALLOW-R01/rebuild.py'), run_name='__main__')
