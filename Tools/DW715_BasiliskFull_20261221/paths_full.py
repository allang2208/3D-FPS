"""Paths for DW715_BasiliskFull_20261221 (MW2022 Basilisk full non-reload single-wield suite)."""
from pathlib import Path
import os

tool = Path(__file__).resolve().parent
project = tool.parents[1]
job = project / 'Work' / tool.name
r1_tool = project / 'Tools' / 'DW715_Basilisk_20261219'
r1_job = project / 'Work' / 'DW715_Basilisk_20261219'
production = Path(os.environ.get('FPS_ART_PRODUCTION', 'F:/FPSGAMEData/ArtProduction'))
version = 'R1'
assets = production / 'SourceAssets' / 'Weapons' / tool.name / version
review = production.parent / 'ArtReviews' / 'Weapons' / tool.name / version
batch = production / tool.name / version

arms = 'SK_Manny_Arms_Export'
model = 'SK_DW715_Manny'
source = project / 'SourceAssets' / 'DanWesson715PalmClearance20260915' / 'DanWesson715_PalmClearance_Editable.blend'
detail = project / 'SourceAssets' / 'DanWesson715Detail20260914' / 'Textures'
gma_pistols = Path(os.environ.get(
    'FPS_GMOD_PISTOLS',
    'E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma',
))
gma_base = Path(os.environ.get(
    'FPS_GMOD_BASE',
    'E:/SteamLibrary/steamapps/workshop/content/4000/2459720887/gmpublisher.gma',
))
