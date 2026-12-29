"""Publish only the R3 shader set via the common cuff graph."""
import runpy
import sys
from pathlib import Path

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[3]/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
graph=runpy.run_path(str(here.parent/'BlueMageCuffR1/publish.py'),run_name='blue_cuff_graph')
graph['publish'](3)
