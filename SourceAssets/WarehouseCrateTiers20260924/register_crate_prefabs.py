"""Use only the guarded, approved five V2 palette entries."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name('reimport_derived.py')), run_name='__main__')
