"""Runs only inside an isolated, offline Blender worker."""
from pathlib import Path
import json
import os
import runpy
import sys
import bpy

HERE=Path.cwd().resolve()
if HERE!=Path(__file__).resolve().parent or HERE.parent.parent.name!='CookStove-01a2cd38':
    raise RuntimeError('Run through rebuild.py')
group=sys.argv[sys.argv.index('--')+1]
root=HERE/'Project'
properties=root/'Tools/CookingWorkbench'
allow=Path(bpy.app.binary_path).resolve().parent
reads=set()
def check(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):
        raise PermissionError(event)
    if event=='open' and not isinstance(args[0],int):
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(HERE):
            reads.add(p.relative_to(HERE).as_posix())
        elif not p.is_relative_to(allow):
            raise PermissionError(str(p))
sys.addaudithook(check)
sys.dont_write_bytecode=True
sys.path.insert(0,str(properties))
def fail_render(*a,**kw):
    raise RuntimeError('Unexpected rendering call')
bpy.app.handlers.render_pre.append(fail_render)
if group=='BENCH':
    import author_cooking_workbench_v2 as bench
    bench.main()
    sys.argv.append('--clean-stage')
    bench.main()
elif group in ('HEAT','POTS'):
    import author_cooking_props_and_stage as kit
    kit.configure_cycles_optix=lambda:None
    if group=='HEAT':
        sys.argv.extend(['--only-stove-controls','--no-qa'])
    else:
        kit.ASSETS=[asset for asset in kit.ASSETS if asset[0] in ('SM_CookingStewPot','SM_CookingStewLid','SM_CookingBrothSurface')]
        # In the full publishing sequence a preceding icon creates this World.
        # Reinstate its ambient field here without running Cycles or an icon pass.
        def retain_studio_world():
            world=bpy.data.worlds.new('StudioWorld')
            world.color=(.05,.05,.05)
            bpy.context.scene.world=world
        kit.configure_cycles_optix=retain_studio_world
    kit.main()
    if group=='POTS':
        import author_claypot_and_soup as pot
        import author_cooking_hourglass as timer
        pot.main()
        timer.main()
else:
    raise ValueError(group)
with (HERE/'trace.json').open('x',encoding='utf8')as f:
    json.dump(dict(group=group,python_io=sorted(reads),blender=bpy.app.version_string,rendered=False),f,indent=2)
