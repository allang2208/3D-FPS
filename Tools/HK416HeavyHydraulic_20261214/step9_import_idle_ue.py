"""Apply V8 idle to the existing Heavy Hydraulic mesh without reimporting V7 textures."""
from pathlib import Path
import runpy

base = Path(__file__).with_name("step2_import_heavy_hydraulic_ue.py")
runpy.run_path(str(base))["main"](idle=True)
