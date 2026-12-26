"""Shared locations for Blender and the standalone motion solver."""
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[4]
DATA = Path(os.environ.get("FPSGAME_DATA", (PROJECT / "Content").resolve().parent))
BASE = DATA / "ArtProduction/SourceAssets/Monsters/BelltailSerpent"
VERSION = "Motion_V2_20261224"
OUT = BASE / VERSION
SAMPLES = OUT / "Samples"
REVIEW = DATA / "ArtReviews/BelltailSerpent" / VERSION
RECEIPT = DATA / "ArtProduction/BelltailSerpent" / VERSION
RIG = OUT / "Rig/BelltailSerpent_Rig_V2.blend"
ANIMS = OUT / "Rig/BelltailSerpent_Anims_V2.blend"
FBX = OUT / "FBX"
CLIPS = FBX / "Animations"
PREFIX = "A_Belltail_"
CONTRACT = "belltail_anim_contract.json"
FPS = 60
