from pathlib import Path
import os,json,hashlib,shutil
here=Path(__file__).resolve().parent
project=here.parents[2]
stage=project/'Work/WaterV2/RainStage'
batch=Path('F:/FPSGAMEData/ArtProduction/ClearwaterV2/20261217-Rain')
shots=Path('F:/FPSGAMEData/ArtReviews/ClearwaterV2/20261217-Rain')
src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/ClearwaterV2/20261217-Rain')
out='/Game/Fluids/ClearwaterV2Rain'
river=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1/Terrain/river-lake.bin')
def record(file,data):
    (batch/(file+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
