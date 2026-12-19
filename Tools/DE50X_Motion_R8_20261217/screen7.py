import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0,str(_Path(__file__).parent))
from setup8 import load7
_sys.path.insert(0,str(_Path(__file__).parent))
load7('screen7.py',globals(),[["R7","R8"]])
