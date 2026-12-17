from pathlib import Path
import os,json,hashlib,shutil
here=Path(__file__).resolve().parent
project=here.parents[2]
stage=project/'Work/WaterV2/GardenStage'
batch=Path('F:/FPSGAMEData/ArtProduction/GardenWeather/20261217')
shots=Path('F:/FPSGAMEData/ArtReviews/GardenWeather/20261217')
src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/GardenWeather/20261217')
out='/Game/Fluids/GardenWeather'
river=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1/Terrain/river-lake.bin')
def record(file,data):
    (batch/(file+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
