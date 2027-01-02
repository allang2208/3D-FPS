"""Rebuild only the 30 cm food mesh and recover the five source JPEGs."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'LOAF'))
from rebuild import run
if __name__=='__main__':run('BAGUETTE',*sys.argv[1:])
