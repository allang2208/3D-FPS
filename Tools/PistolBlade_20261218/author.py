"""Recess the hidden metal grip tang beneath the polymer panels on both sides."""
from pathlib import Path
import bpy, json
from mathutils import Matrix
tool = Path(__file__).resolve().parent
work = tool.parents[1]/'Work'
job = work/tool.name
archive = work/'ViperSlideRear_20261218/Export/Rigs'
def ramp(a,b,x):
    t = max(0.,min(1.,(x-a)/(b-a)))
    return t*t*(3.-2.*t)

def select(seq):
    bpy.ops.object.select_all(action='DESELECT')
    for o in seq:
        o.hide_set(False)
        o.hide_select=False
        o.select_set(True)
    bpy.context.view_layer.objects.active=seq[0]

def build(side):
    source = (work/'PairSprintV5_20261218/Export/PitViper2011/r/Viper_V9_Dual_Right.blend'
              if side=='v5' else archive/side/f'Viper_Rear_{side}.blend')
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.make_paths_absolute()
    gun = [o for o in bpy.context.scene.objects if o.type=='MESH' and 'slot' in o]
    arms = [o for o in bpy.context.scene.objects if o.type=='MESH' and 'slot' not in o]
    shell = next(o for o in gun if o.name=='PV2 / Chassis')
    r = shell.parent
    if r is None or r.type!='ARMATURE':
        r=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE' and 'WPN_root' in o.data.bones)
    space = r.data.bones['WPN_root'].matrix_local @ Matrix.Diagonal((.001,.001,.001,1.))
    inv = space.inverted()
    data=shell.data
    normals=[n.vector.copy() for n in data.corner_normals]
    count=0
    for v in data.vertices:
        p=inv@v.co
        x,y,z=p
        # Tang and shell share a 13.70 mm plane. Preserve rails, trigger bow,
        # outer hardware and the inner magazine well. Fade into the top fillet.
        width=ramp(11.65,13.48,abs(x))*(1.-ramp(13.90,15.05,abs(x)))
        zone=ramp(-6.,-1.8,y)*(1.-ramp(9.48,12.24,z))*(1.-ramp(69.,75.,y))
        if width*zone < 1e-5:continue
        p.x -= (.56 if x>0 else -.56)*width*zone
        v.co=space@p
        count+=1
    if count==0: raise ValueError('Unrecognised chassis coordinate frame')
    data.update()
    data.normals_split_custom_set(normals)
    dst=job/'Export/Rigs'/side
    dst.mkdir(exist_ok=True,parents=True)
    select([r])
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/f'Viper_Tang_{side}.blend'),compress=True,relative_remap=True)
    select(gun)
    bpy.ops.object.join()
    body=gun[0]
    body.name='ZZ_PV2_Mechanics'
    select([r]+arms+[body])
    bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(dst/(r.name+'.fbx')),axis_forward='-Y',axis_up='Z',
        add_leaf_bones=False,use_selection=True,bake_anim=False,mesh_smooth_type='FACE',
        use_mesh_modifiers=side in ('l','r'),path_mode='STRIP',embed_textures=False,
        object_types={'ARMATURE','MESH'},use_tspace=False)
    print('TANG',side,r.name,count,flush=True)
for variant in ('single','mixed','l','r','v5'): build(variant)
