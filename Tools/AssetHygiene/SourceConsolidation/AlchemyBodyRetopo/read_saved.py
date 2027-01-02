from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name("author_ue.py")),init_globals={"READBACK":True})
