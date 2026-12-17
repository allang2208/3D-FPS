"""Exclude the optional GameFeatures editor scan from this private material host only."""
from paths import *
cfg=stage/'Config/DefaultGame.ini'
if not cfg.resolve().is_relative_to(stage.resolve()) or stage==project:raise RuntimeError('Private config only')
data=cfg.read_bytes()
cfg.write_bytes(b''.join(l for l in data.splitlines(keepends=True) if not (l.startswith(b'+PrimaryAssetTypesToScan=') and b'/Script/GameFeatures.GameFeatureData' in l)))
