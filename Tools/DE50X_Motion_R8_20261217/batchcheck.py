import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0,str(_Path(__file__).parent))
from setup8 import load7
_sys.path.insert(0,str(_Path(__file__).parent))
load7('batchcheck.py',globals(),[["'equip','inspect','reload','idle'","'inspect','fire'"],["'equip','idle','inspect','reload'","'inspect','fire'"]])
