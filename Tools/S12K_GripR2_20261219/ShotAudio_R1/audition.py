from pathlib import Path
import numpy as np
import soundfile as sf
import json,os
T=Path(__file__).resolve().parent
B=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
R=B.parent/'ArtReviews'/T.parent.name/T.name
data={}
for label in ('Open','Suppressed'):
    x,sr=sf.read(R/f'S12K_{label}_Demo.wav')
    y=np.max(np.abs(x),axis=1)
    data[label]=dict(duration=len(y)/sr,values=[round(.65+43*float(g.max())**.65,2) for g in np.array_split(y,400)])
html=(T/'audition.html').read_text('utf8')
(R/'S12K_Listen.html').write_text(html.replace('__WAVE_DATA__',json.dumps(data)),'utf8')
print(R/'S12K_Listen.html')
