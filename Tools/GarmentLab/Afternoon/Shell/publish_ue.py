"""R6 wool, leather and keratin. Leave earlier packages and the R2 battle head intact."""
from pathlib import Path
import runpy,unreal
p=Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
runpy.run_path(str(p/'Tools/GarmentLab/Afternoon/publish_ue.py'),init_globals={'shell_batch':True})
