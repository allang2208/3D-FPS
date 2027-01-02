from pathlib import Path
import runpy
R=Path(__file__).resolve().parent
def apply(w,req):
    # The historical incremental scene recipe is only safe on a separate authoring copy.
    import unreal as u
    if Path(u.Paths.project_dir()).resolve() != (R/'RenderHost').resolve():
        raise RuntimeError('Never replay the old station layout on the live map')
    project = R.parents[1]
    import sys
    sys.path.insert(0, str(project/'Tools/Build'))
    import ue_python_queue
    ue_python_queue.require_ue_ticket(__file__)
    if any((R/'RenderHost'/part).resolve() != R/'RenderHost'/part for part in ['Content','Content/GameMaps','Content/GameMaps/Design','Content/SceneTests']):
        raise RuntimeError('Do not follow a shared Content junction')

    lighting=runpy.run_path(str(R/'lighting.py'))['apply'](w,req)
    walls=runpy.run_path(str(R/'install_walls.py'))['apply'](w,req)
    patina=runpy.run_path(str(R/'install_patina.py'))['apply'](w,req)
    return dict(lighting=lighting,walls=walls,patina=patina)
