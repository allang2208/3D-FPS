"""Select the V3 action bundle. Geometry, weights and rest rig stay on V2."""
from V2.paths import (BASE, DATA, PROJECT, RIG, FBX, FPS, PREFIX, CONTRACT,
                      SAMPLES as PREVIOUS, CLIPS as OLD_CLIPS)

VERSION = "Motion_V3_20261224"
OUT = BASE / VERSION
ANIMS = OUT / "Rig/BelltailSerpent_Anims_V3.blend"
CLIPS = OUT / "FBX/Animations"
SAMPLES = OUT / "Samples"
REVIEW = DATA / "ArtReviews/BelltailSerpent" / VERSION
RECEIPT = DATA / "ArtProduction/BelltailSerpent" / VERSION
WORK = PROJECT / "Work/BelltailSerpent" / VERSION
