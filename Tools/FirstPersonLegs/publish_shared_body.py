"""Recover the current owner and world bindings, without replaying the three-shirt publisher."""
from pathlib import Path
import argparse
import json
import sys
from datetime import datetime, timezone
import subprocess

def export(project, target):
    runner = project / 'SourceAssets/ProductionMasters_20261228/PlayerSources/PLR-BODY-R01/rebuild.py'
    subprocess.run([sys.executable, '-I', '-B', str(runner), str(target), '--project', str(project)], check=True)
    print('Body source export:', target)
    return json.loads((target / 'shared.json').read_bytes())

if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    export(root, args.output or root / 'Work/PLR-BODY-R01' / datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%f'))
