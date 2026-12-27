import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(base/'Kit').resolve():raise RuntimeError('Kit host only')
from finishes import create_all
create_all()
