"""Paths for the preserved fitting scene. No earlier modeling stage is needed."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'R5'))
import base
out=base.OUT.parent/'Game_R2'
review=base.REV.parent/'Game_R2'
