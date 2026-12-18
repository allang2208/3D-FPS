"""V9 uses the V8 motion tags and freshly baked WS1.1 segmented surfaces together."""
from pathlib import Path
import runpy
runpy.run_path(str(Path(__file__).with_name("step2_import_heavy_hydraulic_ue.py")))["main"](v9=True)
