"""Offline recovery of authored hazel trees. Never register a CitySample mount."""
from pathlib import Path
import runpy
import sys
import uuid
project=Path(__file__).resolve().parents[2]
entry=project/'SourceAssets/ProductionMasters_20261228/NatureSources/ENV-FOREST-R01/rebuild.py'
api=runpy.run_path(str(entry))
index=api['json'].loads((entry.parent/'index.json').read_bytes())
out=project/'Work'/('Hazel-'+uuid.uuid4().hex)
api['build'](index,Path(api['os'].environ.get('FPSGAME_DATA_ROOT',index['dataRoot']))/'Content',out)
print(out/'capture.json')
