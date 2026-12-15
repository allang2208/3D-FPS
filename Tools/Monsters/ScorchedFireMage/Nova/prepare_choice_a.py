"""Make the approved 60 Hz joint take from the two immutable Colab inputs."""
import json
import sys
from pathlib import Path
import numpy as np
from impact_audition import make, STUDIES

base = Path(sys.argv[1])
out = base/'Masters'/'ChoiceA'
out.mkdir(exist_ok=True,parents=True)
if STUDIES[0][:2] != ('15.2','8.4'):
    raise ValueError("Choice A requires R15 v02 + R8 v04")
p, fps, provenance = make(base, 0)
if (provenance['raise_source']['seed'],provenance['slam_source']['seed']) != (71863,47264):
    raise ValueError("Wrong Colab sources for selected A")
np.savez_compressed(out/'NovaA_60.npz', joints=p, fps=fps)
provenance.update(selection='A', user_selected=True, preview_only=False,
                  runtime_tested=False, pose_source='impact_audition.make(root, 0)')
(out/'selection.json').write_text(json.dumps(provenance,indent=2),encoding='utf8')
print('Selected A, Jason retarget source:',out)
