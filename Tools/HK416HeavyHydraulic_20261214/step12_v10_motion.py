"""V10 presentation assets. Start with V9's baked model; retain its atlas and rig.
Export static bind geometry, then add the authoring-only animation controls.
"""
import bpy,bmesh,json,math,sys,runpy
from pathlib import Path
from mathutils import Vector
TOOLS=Path(__file__).resolve().parent
v7=runpy.run_path(str(TOOLS/'step1b_build_heavy_hydraulic_blender.py'))
BASE=v7['BASE']
SOURCE=BASE/'V9_Surface_20261215'
OUT=BASE/'V10_Molten_20261215'
EXP=OUT/'Exports'
BLEND=OUT/'Blend'
for d in (BLEND,EXP): d.mkdir(parents=True,exist_ok=True)
to_local=v7['T_WORLD_TO_MM']
to_world=v7['T_MM_TO_WORLD']
FBX=EXP/'SK_HK416_HeavyHydraulic_Manny.fbx'
BEAM='SM_HK416_HH_MoltenWake'
# A is a rigid part index divided by eight, G selects the phase and B is emissive.
# Top saddles are static despite sharing the same material as the animated parts.
TRAVEL={0:1.,1:.39,2:.06,4:-.075,6:0.,8:.40}
def stamp(bm,verts,part,row,mark=None):
    col=bm.loops.layers.color.get('Color')
    for v in verts:
        for l in v.link_loops:
            old=l[col]
            l[col]=(old[0],float(row),old[2] if mark is None else float(mark),part/8.)

def make_top(slider):
    bm=bmesh.new()
    bm.from_mesh(slider.data)
    groups={'band':set(),'tube':set()}
    for v in bm.verts:
        p=to_local@v.co
        if p.y<150 or p.y>236:
            stamp(bm,[v],1,p.z>79.55,0)
        if p.x<0 and p.z>79.55:
            groups['band' if 199<p.y<231 else 'tube'].add(v)
    chunks={}
    for k,vs in groups.items():
        chunks[k]=list(vs)+[e for e in bm.edges if all(v in vs for v in e.verts)]+[f for f in bm.faces if all(v in vs for v in f.verts)]
    for side in (-1,1):
        # Two exposed top shuttles occupy the lips of the window, not the sight line.
        for kind,y0,y1,scale,part in (('tube',249.,341.,.49,6),('band',247.,256.,.69,6),
                                      ('band',334.,343.,.69,6),('band',306.,330.,.579,0)):
            src0,src1=(100.,253.5) if kind=='tube' else (207.,224.7)
            result=bmesh.ops.duplicate(bm,geom=chunks[kind])
            vs=[v for v in result['geom'] if isinstance(v,bmesh.types.BMVert)]
            for v in vs:
                x,y,z=to_local@v.co
                v.co=to_world@Vector((side*17.02+(x+25.4)*scale,
                     y0+(y-src0)*(y1-y0)/(src1-src0),116.84+(z-94.5)*scale))
            stamp(bm,vs,part,side<0,0 if part==6 else None)
    bm.normal_update()
    bm.to_mesh(slider.data);bm.free();slider.data.update()
    slider.data.color_attributes.active_color=slider.data.color_attributes['Color']
    slider['UE_Motion']='A:0 slider, 1/8 stem, 6/8 top saddle. G:row. B:luminous inlay.'

def controls(obj,is_housing):
    scene=bpy.context.scene
    me=obj.data
    colors=me.color_attributes['Color'].data
    tags={}
    for face in me.polygons:
        if is_housing and 'Pistons' not in me.materials[face.material_index].name: continue
        c=colors[face.loop_start].color
        for i in face.vertices: tags[i]=(int(round(c[3]*8)),c[1]>.5)
    obj.shape_key_add(name='Basis',from_mix=False)
    delta=to_world.to_3x3()@Vector((0,-42.5,0))
    for upper,suffix in ((True,'Upper'),(False,'Lower')):
        key=obj.shape_key_add(name='HH '+suffix+(' sleeves' if is_housing else ''),from_mix=False)
        for i,(part,row) in tags.items():
            if upper==row:
                key.data[i].co=me.vertices[i].co+delta*TRAVEL[part]
        driver=key.driver_add('value').driver
        driver.type='SCRIPTED'
        for name,path in (('s','["HH_Stacks"]'),('t','["HH_StrokeMS"]'),('h','["HH_Heavy"]'),
                          ('a','["HH_Idle"]'),('f','render.fps'),('b','render.fps_base'),
                          ('p','["HH_IdlePeriod"]'),('kick','["HH_Fire'+suffix+'"]')):
            var=driver.variables.new()
            var.type='SINGLE_PROP';var.name=name
            var.targets[0].id_type='SCENE';var.targets[0].id=scene;var.targets[0].data_path=path
        wave='smoothstep(.03,.97,.5-.5*cos(6.2831853*((frame-1)*b*(1+s*.19+h*.25)/(f*p)+'+('0' if upper else '.5')+')))'
        driver.expression='min(1,kick+a*smoothstep(160,490,t)*(17.5+2.75*s)/42.5*'+wave+')'

def bind_curves():
    scene=bpy.context.scene
    scene['HH_IdlePeriod']=1.0
    for up,name in ((True,'Upper'),(False,'Lower')):
        fc=next(x for x in scene.animation_data.drivers if x.data_path=='["HH_Fire'+name+'"]')
        lag='0' if up else '(31-11*s/6 if h else 17-s)'
        hold='(40-2*s if h else 15-s*.6)'
        release='(115-31*s/6 if h else 64-s*4)'
        a='1' if up else 'smoothstep(0,'+lag+',t)'
        fc.driver.expression='(4.2*h+(27.3+11*s/6 if h else 24+2.5*s)*'+a+'*(1-smoothstep('+lag+'+'+hold+','+lag+'+'+hold+'+'+release+',t)))/42.5'
    mat=bpy.data.materials['M_HK416_HeavyHydraulic_Pistons']
    tree=mat.node_tree
    bs=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    mul=bs.inputs['Emission Strength'].links[0].from_node
    mul.inputs[1].driver_add("default_value").driver.expression="1.15+.37*s+3*max(0,1-t/(153 if h else 74))"
    bs.inputs["Emission Color"].default_value=(1.,.49,.018,1.)

def make_wake():
    # Three single-draw concentric UV shells, authored on local X. Circumferential
    # UV drives the wrapping filaments, binary RGB selects shell in the material.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bm=bmesh.new()
    uv=bm.loops.layers.uv.new('UVMap')
    colors=bm.loops.layers.color.new('Color')
    for layer,(radius,n) in enumerate(((.016,20),(.037,28),(.057,32))):
        rows=[]
        for i,t in enumerate((0.,.02,.06,.14,.29,.46,.65,.82,.94,.985,1.)):
            r=radius*(.73+.27*min(1.,t*14.))
            rows.append((t,[bm.verts.new((t,r*math.cos(2*math.pi*j/n),r*math.sin(2*math.pi*j/n))) for j in range(n)]))
        for (u0,left),(u1,right) in zip(rows,rows[1:]):
            for j in range(n):
                k=(j+1)%n
                face=bm.faces.new((left[j],left[k],right[k],right[j]))
                face.smooth=True
                for loop,coord in zip(face.loops,((u0,j/n),(u0,(j+1)/n),(u1,(j+1)/n),(u1,j/n))):
                    loop[uv].uv=coord
                    loop[colors]=(float(layer==0),float(layer==1),float(layer==2),1.)
    me=bpy.data.meshes.new(BEAM)
    bm.to_mesh(me);bm.free();me.update()
    ob=bpy.data.objects.new(BEAM,me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.new('M_HK416_HH_MoltenWake'))
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND/'HK416_MoltenWake_Editable.blend'))
    bpy.ops.export_scene.fbx(filepath=str(EXP/(BEAM+'.fbx')),use_selection=True,object_types={'MESH'},
         axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',colors_type='SRGB',use_tspace=False)

bpy.ops.wm.open_mainfile(filepath=str(SOURCE/'Blend/HK416_HeavyHydraulic_V9_Editable.blend'))
bpy.context.preferences.filepaths.save_version=0
housing=bpy.data.objects['HH_HydraulicHousing']
slider=bpy.data.objects['HH_HydraulicPistons']
for ob in (housing,slider):
    ob.shape_key_clear()
make_top(slider)
keep=json.loads((SOURCE/'idle_build_receipt.json').read_text(encoding='utf-8'))['exported']
bpy.ops.object.select_all(action='DESELECT')
arm=bpy.data.objects['SK_M4_Infima']
for name in keep+[arm.name]:
    ob=bpy.data.objects[name]
    ob.hide_viewport=False; ob.hide_set(False);ob.select_set(True)
bpy.context.view_layer.objects.active=arm
bpy.ops.export_scene.fbx(filepath=str(FBX),use_selection=True,object_types={'ARMATURE','MESH'},
    add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',colors_type='SRGB',use_tspace=False)
controls(slider,False);controls(housing,True);bind_curves()
model=BLEND/'HK416_HeavyHydraulic_V10_Editable.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(model),relative_remap=True)
make_wake()
(OUT/'blender_build_receipt.json').write_text(json.dumps({'model':str(model),'rig':str(FBX),
    'fx':str(EXP/(BEAM+'.fbx')),'travel':TRAVEL},indent=2),encoding='utf-8')
print('HH10_MODEL_READY',model,flush=True)
