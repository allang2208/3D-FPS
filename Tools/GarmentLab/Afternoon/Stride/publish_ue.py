"""Separate release for the R10 joint-driven travel outfit."""
import runpy,unreal
from pathlib import Path
p=Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
runpy.run_path(str(p/'Tools/GarmentLab/Afternoon/publish_ue.py'),init_globals={'stride_batch':True})
