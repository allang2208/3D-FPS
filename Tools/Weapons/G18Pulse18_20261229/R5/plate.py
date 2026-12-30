"""Reuse the family plotter with the revised irons in model space."""
import sys,runpy
from paths import TOOL
import design
sys.path.append(str(TOOL.parent/'R2'))
runpy.run_path(str(TOOL.parent/'R2/plate.py'),run_name='__main__')
