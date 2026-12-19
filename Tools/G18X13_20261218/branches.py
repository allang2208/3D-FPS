"""Retain the stock and conversion takes offline on the same G18 rig, separate from active parts."""
from pathlib import Path
import subprocess,sys,os
for branch in ['conv','stock']:
    print('Baking',branch,flush=True)
    subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('bake.py'))],env={**os.environ,'X13_BRANCH':branch},check=True)
