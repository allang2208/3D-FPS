"""Run via the project bridge only. No level transition, PIE stop, or live asset replacement."""
import runpy,unreal as u
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if root!=Path('D:/FPS3D/FPSGAME').resolve():raise RuntimeError("Not the production project")
runpy.run_path(str(root/"Tools/WorldGeneration/HedgeMaze/PlanA53/publish.py"),run_name='__main__')
