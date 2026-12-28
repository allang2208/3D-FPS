import sys,bpy,bmesh,json,numpy as np
from mathutils import Matrix,Vector
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import studio as st
from studio import work,review,master,args
scene=bpy.context.scene
st.scene=scene
rig=next(ob for ob in scene.objects if ob.type=='ARMATURE')
report={'opened':bpy.data.filepath,'objects':{},'textures':{},'fit':{}}
for ob in scene.objects:
    if ob.type!='MESH' or 'Slate' in ob.name:continue
    g=ob.data
    b=bmesh.new();b.from_mesh(g)
    issues=sum(not e.is_manifold for e in b.edges)
    flat=sum(f.calc_area()<1.e-16 for f in b.faces)
    neg=sum(not e.is_contiguous for e in b.edges)
    uv=np.empty((len(g.loops),2),np.float32);g.uv_layers.active.data.foreach_get('uv',uv.ravel())
    a,u,v=uv.reshape(-1,3,2).transpose(1,0,2)
    u-=a;v-=a
    bad=sum(np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])<1e-15)
    report['objects'][ob.name]=dict(faces=len(g.polygons),boundary=issues,flipped=neg,flat=flat,zero_uv=int(bad),
        weighted=all(len(v.groups)==1 and abs(v.groups[0].weight-1)<1.e-5 for v in g.vertices))
    b.free()
for pic in bpy.data.images:
    if pic.name.startswith("AP_"):report["textures"][pic.name]=dict(size=list(pic.size),packed=bool(pic.packed_file))
print('issues',[(k,v) for k,v in report['objects'].items() if v['boundary'] or v['flipped'] or v['flat'] or v['zero_uv'] or not v['weighted']],flush=True)
def clear():
    for b in rig.pose.bones:b.matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
def fit():
    for file,samples in json.loads((work/'fit_samples.json').read_text()).items():
        proof=[]
        for frame,angle,mat in samples:
            clear()
            for name,delta in mat.items():
                pb=rig.pose.bones[name]
                pb.matrix=Matrix(delta)@pb.bone.matrix_local
                bpy.context.view_layer.update()
            deps=bpy.context.evaluated_depsgraph_get()
            error=0;count=0
            for o in scene.objects:
                if 'joint' not in o:continue
                bone=o['joint']
                owner={'tag_barrel_attach':'j_barrel','tag_guard_attach':'j_barrel'}.get(bone,bone)
                T=np.array(mat.get(owner,np.eye(4)))
                oc=o.evaluated_get(deps)
                def coords(ob):
                    v=np.empty((len(ob.data.vertices),3),'f')
                    ob.data.vertices.foreach_get("co",v.ravel())
                    return v
                src=coords(o);dst=coords(oc)
                e=np.linalg.norm(dst-(src@T[:3,:3].T+T[:3,3]),axis=1)
                error=max(error,e.max());count+=len(e)
            proof.append(dict(frame=frame,opening_deg=angle*180/np.pi,vertices=count,max_delta_art_space=float(error)))
            if angle>.7 and file.startswith("vm") and 'pose' in args:
                st.camera('Fit',1700)
                c=scene.camera
                c.location=(.546,-.84,.52);st.look(c,(.094,0,.067));c.data.ortho_scale=.274
                st.devices();scene.cycles.samples=16;scene.render.resolution_y=1140
                scene.render.filepath=str(review/'Opening.png');bpy.ops.render.render(write_still=True)
        report['fit'][file]=proof
        print(file,proof,flush=True)
    clear()
if 'check' in args:
    fit()
    (master/'GeometryAndBinding.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
if 'final' in args:
    for v,w,n in [('Hero',3840,40),('Chase',2560,36),('Stock',2400,32),('Fore',2200,28),('Reverse',2880,28),('Portrait',2560,32),('Side',3200,30)]:
        st.render(v,w,n)
if 'quick' in args:
    for v in ['Hero','Chase','Stock']:st.render(v,1580,12,'Sample_')
