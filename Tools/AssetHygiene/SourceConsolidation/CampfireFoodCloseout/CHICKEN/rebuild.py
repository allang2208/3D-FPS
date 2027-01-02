"""CHICKEN production. Keep the adjacent RACK runner and helpers."""
from pathlib import Path
import sys
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'RACK'))
    from rebuild import run
    run('CHICKEN',*sys.argv[1:])
