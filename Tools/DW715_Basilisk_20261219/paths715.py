"""All permanent outputs use the configured external production root."""
from pathlib import Path
import os
tool=Path(__file__).resolve().parent
project=tool.parents[1]
job=project/'Work'/tool.name
production=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
version='R1'
assets=production/'SourceAssets'/'Weapons'/tool.name/version
batch=production/tool.name/version
arms='SK_Manny_Arms_Export'
model='SK_DW715_Manny'
source=project/'SourceAssets'/'DanWesson715PalmClearance20260915'/'DanWesson715_PalmClearance_Editable.blend'
detail=project/'SourceAssets'/'DanWesson715Detail20260914'/'Textures'
