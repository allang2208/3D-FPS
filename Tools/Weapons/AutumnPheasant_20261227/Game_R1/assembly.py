"""R6 game workbench pieces. Retain per-loop normals and all R6 sheet assignments."""
import sys,bpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from mathutils import Matrix,Vector
bpy.ops.wm.open_mainfile(filepath=str(R6/'AutumnPheasant.blend'))
directory=SOURCE/'Assembly'
directory.mkdir(exist_ok=True)
mapping={'tag_stock_attach':'stock','tag_guard_attach':'forend','tag_barrel_attach':'barrel',
         'j_ejectorbottom':'barrel','j_ejectortop':'barrel','j_trigger':'trigger'}
groups={}
for obj in list(bpy.context.scene.objects):
    if obj.type=='MESH' and obj.get('joint'):
        groups.setdefault(mapping.get(obj['joint'],'body'),[]).append(obj)
mat=[bpy.data.materials.new('AP725_'+s) for s in ('Walnut','Bluing','Chase')]
table=Matrix(((0,0,-1,0),(-1,0,0,0),(0,1,0,0),(0,0,0,1)))
loose={'barrel':(57,-8,9),'stock':(109,20,-15),'forend':(107,-22,24),'trigger':(62,34,-42)}
labels={'barrel':'上下双管','stock':'胡桃木枪托','forend':'胡桃木护木','trigger':'镀金扳机'}
recipe={'parts':[]}
for key in ['body','barrel','stock','forend','trigger']:
    name='SM_725_'+key
    vs=[];fs=[];uv=[];ns=[];sheets=[]
    for o in groups[key]:
        me=o.data
        first=len(vs)
        vs.extend([table@v.co for v in me.vertices])
        for p in me.polygons:
            sheets.append(o['sheet'])
            fs.append(tuple(first+i for i in p.vertices))
            for li in p.loop_indices:
                uv.extend(me.uv_layers[0].data[li].uv)
                ns.append(table.to_3x3()@me.corner_normals[li].vector)
    a=Vector([min(v[i] for v in vs) for i in range(3)])
    b=Vector([max(v[i] for v in vs) for i in range(3)])
    center=(a+b)*.5
    extent=(b-a)*50
    slots=sorted(set(sheets))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([v-center for v in vs],[],fs)
    for s in slots:mesh.materials.append(mat[s])
    mesh.polygons.foreach_set('material_index',[slots.index(s) for s in sheets])
    mesh.polygons.foreach_set('use_smooth',[True]*len(fs))
    mesh.uv_layers.new(name='R6').data.foreach_set('uv',uv)
    mesh.update()
    mesh.normals_split_custom_set(ns)
    bpy.ops.object.select_all(action='DESELECT')
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(directory/(name+'.fbx')),use_selection=True,object_types={'MESH'},
        axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',path_mode='STRIP')
    pos=[84+center.x*100,-100*center.y,98+100*center.z]
    asset=ROOT+'/Assembly/'+name
    if key=='body':
        recipe.update(body_mesh=asset,body_position=pos)
    else:
        x,y,yaw=loose[key]
        recipe['parts'].append(dict(id=key,name=labels[key],mesh=asset,target=pos,extent=list(extent),
              loose=[x,y,95.3+extent.z],angle=yaw,radius=max(3.5,extent.x+1.5)))
write(SOURCE/'assembly.json',recipe)
