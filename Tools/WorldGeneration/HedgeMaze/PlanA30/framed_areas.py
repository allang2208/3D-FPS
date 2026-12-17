from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30")
src=base/"PlanA30"
import numpy as np, cv2
from collections import defaultdict
reviews=Path("F:/FPSGAMEData/ArtReviews/HedgeMaze")
old=reviews/"20261215-PlanA29"
new=reviews/"20261215-PlanA30"
def lum(file):
    p=cv2.imdecode(np.fromfile(str(file),np.uint8),cv2.IMREAD_COLOR)[:,:,::-1].astype("f")/255.
    return np.where(p<.04045,p/12.92,((p+.055)/1.055)**2.4)@np.array([.2126,.7152,.0722],np.float32)
def pair(phase,prev,filename,box):
    left,top,right,bottom=box
    vals=[]
    for source in (old/prev,new/phase):
        y=lum(source/(filename+".png"))[top:bottom,left:right]
        vals.append(round(float(y.mean()),7))
    return dict(id=filename,rect=box,old=vals[0],new=vals[1],change_pct=round((vals[1]/vals[0]-1.)*100.,2))
def compare(day,dusk):
    result=dict(day=[pair(day,'Final',k,b) for k,b in (('54_Sill',(220,695,1590,862)),('37_StoneCurb',(205,690,803,822)),('60_Torch',(833,830,1506,923)))],
        dusk=[pair(dusk,'Evening',k,b) for k,b in (('60_Torch',(440,525,1285,661)),('36_NearBed',(390,532,1357,790)),('62_Close',(277,541,910,799)),('56_Garden',(1142,471,1741,605)))])
    print(result)
    (batch/"framed_areas.json").write_text(json.dumps(result,indent=1))
if __name__=="__main__":
    import sys
    compare(sys.argv[1] if len(sys.argv)>1 else "Day",sys.argv[2] if len(sys.argv)>2 else "Dusk")
