"""Use the food branch's common isolated recipe engine."""
import sys
from pathlib import Path

if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'FOOD'))
    from rebuild import run
    run('DISH',*sys.argv[1:])
