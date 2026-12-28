"""Local player for Star. 60 fps film and orbit view share one clock."""
import sys,json,os,runpy
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
out=Path(os.environ['TIDE_REVIEW'])
take=Path(os.environ['STAR'])/'Tracks/Star.npz'
runpy.run_path(str(here.parent/'orbit_data.py'),init_globals={'take_paths':[take]})
markers=np.load(take)['marker'][:,10:12]
html=(here/'player.html').read_text('utf8').replace('@@ORBIT@@',(here.parent/'orbit.js').read_text('utf8'))
html=html.replace('@@TOES@@',json.dumps(markers.round(3).astype(float).tolist(),separators=(',',':')))
(out/'Star.html').write_text(html,encoding='utf8')
print(out/'Star.html')
