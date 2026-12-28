"""Use the shared bound-book importer with a separate package root and receipt."""
import runpy
from pathlib import Path
import unreal

project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
runpy.run_path(str(project/'Tools/Items/EquipmentBlueprint/import_ue.py'),
               init_globals={'edition': 'AfternoonNotebook'})
