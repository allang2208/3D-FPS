from pathlib import Path
import os,json,hashlib,shutil
here=Path(__file__).resolve().parent
project=here.parents[2]
stage=project/'Work/WaterV2/GardenStage'
batch=stage/'GardenReceipts'
if batch.resolve()!=batch:raise RuntimeError("Garden records must remain in the private host")
out='/Game/Fluids/GardenWeather'
def record(file,data):
    target=batch/(file+'.json')
    if target.parent!=batch or target.resolve()!=target or (target.exists() and target.stat().st_nlink!=1):
        raise RuntimeError("Unexpected record path "+str(target))
    target.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
