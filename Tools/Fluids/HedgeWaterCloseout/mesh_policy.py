"""Reusable final pass. Shared by current asset producers and the isolated closeout."""
import math
from pathlib import Path
import unreal as u

GRID={'SM_HM_A40_Pool','SM_HM_A40_Bowl','SM_CW2_Outflow'}
POM={'SM_HM_HP_'+s for s in ('SentinelPortalFrame','DescentCorridor','Room01_Shell','Corridor02','BossArena_Shell','TreasureVault_Shell')}
REVEALS={'SM_HM_A46_Open','SM_HM_A46_Closed','SM_HM_A52_Dock','SM_HM_A52_CampThroat',
    'SM_HM_A52_ExitThroat','SM_HM_A52_Boundary','SM_HM_A53_SentinelReturn'}
CORE={'SM_HM_A49_Body'+str(i) for i in range(8)}
SOIL={'SM_HM_A24_Nursery_'+i for i in 'ABC'}
TINY={'SM_HM_V7_Core_wall_courtyard','SM_HM_V7_Core_wall_t1_side_780','SM_HM_V7_Core_wall_vista_back',
      'SM_HM_V7_Core_wall_vista_cheek','SM_HM_V7_Core_wall_vista_lintel','SM_HM_V6_VistaParapet'}
WALK={'SM_HM_A41_Steps'}
DRIFT={'SM_HM_A41_Autumn'}
TARGETS=GRID|POM|REVEALS|CORE|SOIL|WALK|TINY|DRIFT
def apply(sm,folder=None):
    name=sm.get_name()
    if name not in TARGETS:return False
    sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    sm.modify()
    ns=sm.get_editor_property('nanite_settings')
    if ns.enabled:
        ns.enabled=False
        sub.set_nanite_settings(sm,ns,True)
    if name in TINY:return True
    radius=sm.get_bounds().sphere_radius
    if name in GRID:
        if folder is None:
            import os
            folder=Path(os.environ.get('FPS_HEDGE_LOD_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/HedgeWaterCloseout/20261217'))/'Meshes'
        for i in (1,2):
            f=Path(folder)/(name+'_L'+str(i)+'.fbx')
            if sub.get_lod_count(sm)<=i:
                if not f.exists() or sub.import_lod(sm,i,str(f))!=i:raise RuntimeError('Missing authored LOD '+str(f))
        if len(sm.get_editor_property('static_materials'))!=1:raise RuntimeError('Unexpected slots: '+name)
        distances=(3500,8000) if name!='SM_CW2_Outflow' else (3800,8000)
    else:
        # Do not let reduction alter the collision mesh. Only LOD1/2 are simplified.
        parts=(.55,.25)
        distances=(3600,7600)
        if name in SOIL:parts=(.60,.32);distances=(2400,5200)
        if name in CORE|REVEALS:parts=(.63,.35);distances=(4600,8800)
        if name in DRIFT:parts=(.64,.32);distances=(2500,4400)
        if name in WALK:parts=(.70,.42);distances=(3200,6800)
        if name in POM:parts=(.54,.23);distances=(3200,7000)
        if sub.get_lod_count(sm)<3:
            options=u.StaticMeshReductionOptions()
            options.auto_compute_lod_screen_size=False
            specs=[]
            for weight,size in zip((1.,)+parts,(1.,.28,.12)):
                tier=u.StaticMeshReductionSettings()
                tier.percent_triangles=weight;tier.screen_size=size;specs.append(tier)
            options.reduction_settings=specs
            sub.set_lods(sm,options)
    if sub.get_lod_count(sm)!=3:raise RuntimeError('Unexpected LOD count '+name)
    f=radius/math.tan(math.radians(37.5))
    s1=min(.86,f/distances[0]);s2=min(.60*s1,f/distances[1])
    if not sub.set_lod_screen_sizes(sm,[1.,s1,s2]):raise RuntimeError('Screens '+name)
    return True
