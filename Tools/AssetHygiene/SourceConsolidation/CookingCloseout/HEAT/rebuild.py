"""This edition shares only the offline worker and comparator with BENCH."""
import sys
from pathlib import Path
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'BENCH'))
    from rebuild import run
    run('HEAT',*sys.argv[1:])
