"""Read-only FBX exports require initialized mesh resources, even with no viewport."""
from pathlib import Path
import sys,unreal
project=Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve()
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
recipe=Path(__file__).with_name('harvest_long.py')
source=recipe.read_text(encoding='utf8')
assert source.count("/'Harvest'/k")==1
exec(compile(source.replace("/'Harvest'/k","/'Capture'/k"),str(recipe),'exec'),globals())
