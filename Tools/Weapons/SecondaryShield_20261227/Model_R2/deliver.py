"""SD-01 textured master, fitted library and LOD FBX. No UE writes."""
import bpy,sys,os,bmesh,math,ast,json,numpy as np
from mathutils import Vector,Matrix
from pathlib import Path
sys.dont_write_bytecode=True
dst,tmp=[Path(s) for s in sys.argv[sys.argv.index('--')+1:][:2]]
here=Path(__file__).resolve().parent
rl=here.parents[1]/'RedLaser_20261219'
sys.path[:0]=[str(here),str(here.parent/'Model_R1'),str(rl)]
from machined import refine
from tangents import new_mesh
from detail_lods import profiles
from stations import read_interfaces,load,xform,FLIP
TEX=dst/'Textures'
FBX=dst/'FBX'
SEAT=TEX
rev='Model R2'
library=ast.parse((rl/'deliver.py').read_text(encoding='utf-8-sig'))
library.body=[n for n in library.body if isinstance(n,ast.FunctionDef) and n.name in
              'group add lighting_view pack fragment combine part decimate marker material'.split()]
exec(compile(library,str(rl/'deliver.py'),'exec'))
def reset():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    scene.unit_settings.length_unit='MILLIMETERS'
    scene.render.engine='CYCLES'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene['Model']='SD-01 / AEGIS-S | Model_R2 | shared field core, R3 contact geometry'
    scene['Status']='Authoring only. No UE installation, fit validation or runtime test.'
    scene['UV']='UV0_PBR | T_SD01 4K • MikkGL (+Y) in Blender, DX (-Y) for UE'
def materials():
    # Inherit the same optical stack and tangent convention as the laser.
    # Route the texture names before loading to avoid tracking donor maps.
    global SDMaterial
    if 'SDMaterial' not in globals():
        shader=next(n for n in library.body if n.name=='material')
        class NativeMaterial(ast.NodeTransformer):
            def visit_Constant(self,n):
                if isinstance(n.value,str):n.value=n.value.replace('RL01','SD01').replace('RL-01','SD-01')
                return n
        shader=NativeMaterial().visit(shader)
        shader.name='SDMaterial'
        exec(compile(ast.Module(body=[shader],type_ignores=[]),str(rl/'deliver.py'),'exec'),globals())
    body=SDMaterial()
    body.name='M_SD01_Graphite_4K'
    p=next(n for n in body.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Emission Strength'].default_value=1.
    mask=body.node_tree.nodes.new('ShaderNodeTexImage')
    mask.image=bpy.data.images.load(str(TEX/'T_SD01_FieldMask_4K.png'),check_existing=True)
    mask.image.colorspace_settings.name='Non-Color'
    mask.label='R • Crystal   G • Enamel   B • Charge zones'
    mask.location=(-953,-550)
    body['FieldMask']='R gemstone / G blue inlay / B charge steps (1, 2, 3)/3'
    body['Wetness']='ShellMask'
    seat=bpy.data.materials.new('M_SD01_MachinedSeat_4K')
    seat.use_nodes=True
    graph=seat.node_tree
    p=graph.nodes.get('Principled BSDF')
    wire=graph.links.new
    for i,key in enumerate(['BaseColor','ORM','NormalGL']):
        im=graph.nodes.new('ShaderNodeTexImage')
        im.location=(-875,360-i*340)
        im.image=bpy.data.images.load(str(SEAT/('T_SD01_Seat_'+key+'_4K.png')),check_existing=True)
        im.image.colorspace_settings.name='sRGB' if i==0 else 'Non-Color'
        if i==0:wire(im.outputs[0],p.inputs['Base Color'])
        elif i==1:
            sep=graph.nodes.new('ShaderNodeSeparateColor');sep.location=(-365,-56)
            wire(im.outputs[0],sep.inputs[0]);wire(sep.outputs[1],p.inputs['Roughness']);wire(sep.outputs[2],p.inputs['Metallic'])
        else:
            nm=graph.nodes.new('ShaderNodeNormalMap');nm.location=(-365,-310);nm.uv_map='UV0_PBR'
            wire(im.outputs[0],nm.inputs['Color']);wire(nm.outputs['Normal'],p.inputs['Normal'])
    return body,seat
def save(filename):
    for im in bpy.data.images:
        if im.source=='FILE' and im.name.startswith(('T_SD01_','T_SD01_Seat_')):
            im.filepath='//'+Path(os.path.relpath(bpy.path.abspath(im.filepath),dst)).as_posix()
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/filename),relative_remap=False,compress=True)
    print('Written',filename,flush=True)

def mesh_obj(label,col,housing,foot):
    me=part(label,combine(housing,foot))
    ob=add(label,me,col)
    for mat in mats:me.materials.append(mat)
    ids=np.r_[np.zeros(len(housing['f']),dtype='i'),np.ones(len(foot['f']),dtype='i')]
    me.polygons.foreach_set('material_index',ids)
    me.update()
    return ob

def corners(jaw,R,t):
    # Keep the seat and internal keys completely intact. Small disconnected
    # side fittings can use lower tessellation outside the bearing band.
    p=(jaw['p']-t)@R
    f=jaw['f']
    expand=p[:,2]<.28
    while True:
        picks=expand[f].any(1)
        mixed=picks&(~expand[f].all(1))
        if not mixed.any():break
        expand[f[mixed].ravel()]=True
    if picks.all():return [jaw]*4
    if not picks.any():return [jaw]+[decimate(jaw,r) for r in (.53,.26,.13)]
    fixed=fragment(jaw,picks);outer=fragment(jaw,~picks)
    return [jaw]+[combine(fixed,decimate(outer,r)) for r in (.54,.23,.085)]

def family(k):
    return {'M4':'ue_m4a1','HK416':'ue_hk416','AKM':'ue_akm','M16':'ue_m16a2',
     'A762':'ue_a762','ASH12':'ue_ash12','QBZ191':'ue_qbz191','PKM':'ue_pkm_lowpoly',
     'LMG201':'ue_lmg201','M24':'ue_m24','SVD':'ue_svd','SVCH':'ue_svch',
     'S12K':'ue_saiga12k','M870':'ue_m870','Super90':'ue_super90'}[k.split('_')[0]]
def marks(R,t):
    return {key:R@np.array([x,0.,20.72])+t for key,x in [('Emitter',-39.31),('AimGuide',-69.31)]}
def save_fbx(name,ob,col,points):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    helpers=[]
    for k,p in points.items():
        a=marker('SOCKET_'+k,p,col,ob)
        a.select_set(True);helpers.append(a)
    path=FBX/col.name/(name+'.fbx')
    path.parent.mkdir(exist_ok=True,parents=True)
    res=bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH','EMPTY'},
            axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',
            use_tspace=True,path_mode='RELATIVE',embed_textures=False)
    if 'FINISHED' not in res:raise RuntimeError(str(path))
    for a in helpers:
        a.name=col.name+'__'+a.name
        a.select_set(False)
    ob.select_set(False)
    return dict(file=path.relative_to(dst).as_posix(),triangles=len(ob.data.polygons))
def overview(R,t):
    center=(R@np.array([0,0,16.3])+t)*.001
    lighting_view(tuple(center),.162,tuple(R@np.array([.82,1,-.46])))

reset()
low=dict(np.load(tmp/'low.npz'))
low.update(uv=np.load(tmp/'uv.npy'))
tags=load(tmp/'low.json')
# Keep the same profile stations on the rubber ribs and recessed screws down
# through LOD2. LOD3 retains the principal silhouette and main front sapphire.
levels=profiles(low,tags,fragment,combine,decimate)
essential=np.array([not t[0].startswith(('Crown tread','Tail tread','Heel rib','Shadow in flute',
    'Crown flute','Window shadow','Charge marks')) for t in tags])
far=fragment(low,essential[low['i']])
levels.append(decimate(far,.092))
mats=materials()
all_frames=list(read_interfaces(dst,mats[1]))
key,R,t,cast,extra,route=all_frames[0]
native=xform(cast,R.T,-R.T@t)
feet=refine(key,native,np.eye(3),np.zeros(3),fragment,combine,corners)
detail=group('01 | SD-01 • PBR • M4 local')
sections={i:group(title,detail) for i,title in enumerate(['Case','Shield crystal and bezel','Top controls','Tail buffer'],1)}
for i,(label,cat,_,_) in enumerate(tags):
    g=fragment(low,low['i']==i)
    ob=add(label,part(label,g),sections[cat],mats[0])
    mid=Vector((g['p'].max(0)+g['p'].min(0))*.0005)
    ob.data.transform(Matrix.Translation(-mid));ob.location=mid
add('Direct R3 | M4_0_1',part('M4 clamp',feet[0]),detail,mats[1])
for label,loc in marks(np.eye(3),np.zeros(3)).items():marker('SOCKET_'+label,loc,detail)
for j,h in enumerate(levels):
    c=group('0%d | M4 local LOD%d'%(j+2,j),hide=True)
    mesh_obj('SM_SD01_Local_LOD%d'%j,c,h,feet[j])
overview(np.eye(3),np.zeros(3))
save('SD01_Master.blend')

reset()
mats=materials()
catalog={}
for key,R,t,jaw,extra,route in all_frames:
    local=refine(key,jaw,R,t,fragment,combine,corners)
    col=group(key)
    sockets=marks(R,t)
    files=[]
    for j,h in enumerate(levels):
        name='SM_SD01_'+key+'_LOD%d'%j
        seat=combine(local[j],extra[min(2,j)]) if extra else local[j]
        ob=mesh_obj(name,col,xform(h,R,t),seat)
        ob['station']=key;ob['source_frame']=route
        files.append(save_fbx(name,ob,col,sockets if j==0 else {}))
        if j:
            me=ob.data
            bpy.data.objects.remove(ob,do_unlink=True)
            bpy.data.meshes.remove(me)
    col.hide_render=col.hide_viewport=(key!='M4_0_1')
    if key=='M4_0_1':overview(R,t)
    row=dict(weapon=family(key),frame=route,rotation_bl=R.tolist(),translation_mm=t.tolist(),
             sockets_ue_cm={k:(v*FLIP*.1).tolist() for k,v in sockets.items()},files=files)
    if key=='LMG201_0_1':row['shared_with']='LMG201_0_2'
    catalog[key]=row
    print('Fitted',key,[f['triangles'] for f in files],flush=True)
save('SD01_Fitted.blend')
report=dict(model='SD-01 Aegis-S',version='Model_R2',concept='../Concept_R2/SD01_Aegis_Concept_R2.blend',
    materials=[m.name for m in mats],uv=load(tmp/'density.json'),high_body_triangles=len(np.load(tmp/'high.npz')['f']),
    body_triangles=[len(g['f']) for g in levels],textures=sorted(p.name for p in TEX.glob('T_SD01_*.png')),
    weapons=sorted({r['weapon'] for r in catalog.values()}),files=sum(len(r['files']) for r in catalog.values()),
    ranges=[[min(r['files'][j]['triangles'] for r in catalog.values()),max(r['files'][j]['triangles'] for r in catalog.values())] for j in range(4)],
    assemblies=len(catalog),published=False,runtime_tested=False,fit_tested=False,variants=catalog)
(dst/'SD01_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('DELIVERED',len(report['weapons']),report['assemblies'],report['files'],report['body_triangles'],report['ranges'],flush=True)
