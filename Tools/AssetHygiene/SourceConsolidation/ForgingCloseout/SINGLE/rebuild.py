"""Rebuild only FG-SINGLE-R01 from FPSGAME root."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'DAO'))
from variants import run
if __name__=='__main__':
    run('SINGLE',*sys.argv[1:])
