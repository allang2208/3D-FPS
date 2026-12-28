"""Independent R8 WhiteDragon package and native asset readback."""
from pathlib import Path
import runpy,unreal
p=Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
runpy.run_path(str(p/'Tools/GarmentLab/Afternoon/publish_ue.py'),init_globals={'contour_batch':True})
