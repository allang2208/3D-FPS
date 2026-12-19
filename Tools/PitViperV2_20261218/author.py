"""Rebind V2 to each original skeleton without touching the live R3 actions."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source import *
dst=job/'Export'/'Rigs';dst.mkdir(parents=True,exist_ok=True)
motion=job.parent/'PistolFamily_20261217'/'PitViper2011'
names=np.load(motion/'rig.npz')['names'].tolist()
layout=json.loads((job/'layout.json').read_text())
manifest=dict(models={},slots={},groups=layout['groups'])
def make_clip(label,rig,clip):
    vals=clip['channels'];fps=int(clip['fps']);count=len(vals)
    sc=bpy.context.scene;sc.render.fps=fps;sc.render.fps_base=1.
    sc.frame_start=0;sc.frame_end=count-1
    a=bpy.data.actions.new(label)
    ad=rig.animation_data_create()
    slot=a.slots.new(id_type='OBJECT',name=rig.name);ad.action=a;ad.action_slot=slot
    bag=a.layers.new('Pit Viper / Game R3').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    t=np.arange(count)
    for i,n in enumerate(names):
        bone=rig.pose.bones[n]
        for j,y in enumerate(vals[:,i].T):
            xx=t if np.ptp(y)>1.e-7 else np.array([0,count-1])
            fc=bag.fcurves.new(bone.path_from_id('location' if j<3 else 'rotation_quaternion'),index=j if j<3 else j-3)
            pts=fc.keyframe_points;pts.add(len(xx))
            pts.foreach_set('co',np.array([xx,y[xx]],dtype='f').T.copy().ravel())
            for point in pts:point.interpolation='LINEAR'
            fc.update()
        if 'scales' in clip and clip['scales'][:,i].min()<1:
            for axis in range(3):
                fc=bag.fcurves.new(bone.path_from_id('scale'),index=axis)
                pts=fc.keyframe_points;pts.add(count)
                pts.foreach_set('co',np.array([t,clip['scales'][:,i]],dtype='f').T.copy().ravel())
                for point in pts:point.interpolation='CONSTANT'
                fc.update()
    sc.frame_set(0)
    a.use_fake_user=True
    a['frames']=count;a['fps']=fps
    return a

def surface(slot,g,tex):
    mat=bpy.data.materials.get(slot) or bpy.data.materials.new(slot)
    if not mat.use_nodes:mat.use_nodes=True
    tree=mat.node_tree;tree.nodes.clear()
    def node(typ,x,y):
        n=tree.nodes.new('ShaderNode'+typ);n.location=(x,y);return n
    def wire(a,out,b,i):tree.links.new(a.outputs[out],b.inputs[i])
    def image(kind,y):
        key='T_PV2_'+g+'_'+kind+'.png'
        if key not in tex:
            t=bpy.data.images.load(str(dst.parent/'Maps'/key))
            if kind!='BaseColor':t.colorspace_settings.name='Non-Color'
            t.pack();tex[key]=t
        n=node('TexImage',-920,y);n.image=tex[key];n.label=g+' / '+kind;return n
    bs=node('BsdfPrincipled',-70,220);out=node('OutputMaterial',270,240)
    wire(bs,0,out,'Surface')
    if slot.endswith('_tritium'):
        bs.inputs['Base Color'].default_value=(.12,.95,.28,1)
        bs.inputs['Emission Color'].default_value=(.12,1,.32,1)
        bs.inputs['Emission Strength'].default_value=1.35
        return mat
    c=image('BaseColor',400);p=image('ORM',30);n=image('NormalGL',-315)
    rgb=node('SeparateColor',-550,35);wire(p,0,rgb,0)
    ao=node('MixRGB',-300,340);ao.blend_type='MULTIPLY';ao.inputs[0].default_value=.30
    wire(c,0,ao,1);wire(rgb,0,ao,2);wire(ao,0,bs,'Base Color')
    wire(rgb,1,bs,'Roughness');wire(rgb,2,bs,'Metallic')
    normal=node('NormalMap',-410,-300);wire(n,0,normal,'Color');wire(normal,0,bs,'Normal')
    tree.nodes.active=c
    return mat

def select(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:o.hide_set(False);o.hide_select=False;o.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]

def author(side):
    r=open_base(side)
    bpy.ops.file.make_paths_absolute()
    r.animation_data_clear();r.data.pose_position='POSE'
    for b in r.pose.bones:b.rotation_mode='QUATERNION';b.matrix_basis=Matrix.Identity(4)
    for a in list(bpy.data.actions):bpy.data.actions.remove(a)
    arms=[]
    for ob in list(bpy.context.scene.objects):
        if ob.type!='MESH':continue
        if ob.get('inspect_skin_source') or 'Manny' in ob.material_slots[0].name:arms.append(ob)
        else:bpy.data.objects.remove(ob,do_unlink=True)
    root=r.data.bones['WPN_root'].matrix_local.copy()
    transform=root@Matrix.Diagonal((.001,.001,.001,1.))
    mats={};tex={};objs=[]
    with bpy.data.libraries.load(str(job/'Wrapped.blend'),link=False) as (old,new):
        new.objects=[k for k in old.objects if k in layout['parts']]
    for ob in new.objects:
        detail=layout['parts'][ob.name];g=detail['group'];slot=detail['slot']
        if detail['component']==10:slot='M_PitViper2011_FactoryCompensator'
        if slot.endswith('_copper') and g=='Upper':slot='M_PitViper2011_BarrelCopperV2'
        if slot not in mats:mats[slot]=surface(slot,g,tex)
        manifest['slots'][slot]=g;ob['slot']=slot
        bpy.context.scene.collection.objects.link(ob)
        me=ob.data;me.materials.clear();me.materials.append(mats[slot])
        normals=[root.to_3x3()@v.vector for v in me.corner_normals]
        me.transform(transform);me.normals_split_custom_set(normals);me.update()
        ob.parent=r;ob.matrix_parent_inverse=Matrix.Identity(4);ob.matrix_basis=Matrix.Identity(4)
        ob.vertex_groups.clear()
        ob.vertex_groups.new(name=detail['bone']).add(list(range(len(me.vertices))),1.,'REPLACE')
        ob.modifiers.clear();ob.modifiers.new('PV2 mechanics','ARMATURE').object=r
        objs.append(ob)
    # Only combine copies in the export view. Keep every named piece editable in the master.
    merged=[]
    for o in objs:
        tmp=o.copy();tmp.data=o.data.copy();bpy.context.scene.collection.objects.link(tmp);merged.append(tmp)
    select(merged);bpy.ops.object.join();body=merged[0];body.name='ZZ_PV2_Mechanics'
    select([r]+arms+[body]);bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(dst/(r.name+'.fbx')),use_selection=True,object_types={'ARMATURE','MESH'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,use_mesh_modifiers=True,mesh_smooth_type='FACE',use_tspace=False,path_mode='STRIP')
    bpy.data.objects.remove(body,do_unlink=True)
    actions={}
    for take in (('Single','Left') if side=='single' else (side,)):
        for f in sorted((motion/take).glob('*.npz')):
            with np.load(f) as data:clip=dict(data)
            actions[take+' / '+f.stem]=make_clip(take+' / '+f.stem,r,clip)
    idle=actions[('Single' if side=='single' else side)+' / idle']
    ad=r.animation_data_create();ad.action=idle;ad.action_slot=idle.slots[0]
    scene=bpy.context.scene;scene.frame_start=0;scene.frame_end=idle['frames']-1;scene.render.fps=idle['fps'];scene.frame_set(0)
    scene.timeline_markers.clear();select([r])
    manifest['models'][side]=dict(mesh=r.name,parts=len(objs),actions=list(actions))
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/('PitViper_V2_'+side+'.blend')),compress=True,relative_remap=True)
    print('Saved rig',r.name,len(objs),len(actions),flush=True)

for x in ('single','r','l'):author(x)
(dst.parent/'manifest.json').write_text(json.dumps(manifest,indent=2))
