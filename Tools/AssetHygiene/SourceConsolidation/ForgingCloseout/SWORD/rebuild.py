from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'TOOLS'))
from rebuild import run
if __name__=='__main__':run('SWORD',*sys.argv[1:])
