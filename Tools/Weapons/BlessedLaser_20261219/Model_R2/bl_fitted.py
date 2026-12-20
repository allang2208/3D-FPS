"""Deliver the B-marked BL-01 as editable 4K slot assemblies plus three baked FBX levels per slot."""
from pathlib import Path
import sys,os,bpy,json,numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
dst,tmp=[Path(v).resolve() for v in sys.argv[sys.argv.index('--')+1:][:2]]
rl=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
capture=Path(os.environ.get('RL01_CAPTURE',str(dst.parents[3]/'RedLaser_20261219'/'Game_R4')))
sys.path.insert(0,str(rl))
sys.dont_write_bytecode=True
# Share material wiring and the stock-preserving triangle fitter with the red release.
src=(rl/'deliver.py').read_text(encoding='utf8').split('\nreset()\n')[0]
src=src.replace("variants=info('fitted');","").replace("rev=os.environ.get('RL01_BUILD','R2')","rev='R2'")
src=src.replace('RL01','BL01').replace('RL-01','BL-01').replace('=14\n','=22\n').replace('43.7','42.43')
exec(compile(src,str(rl/'deliver.py'),'exec'))
reset()
F=dst/'FBX'
materialset={'Polymer715':material(True),'Graphite':material()}
stock=[read('stock%d'%j) for j in range(3)]
jobs=json.loads((capture/'Rails/jobs.json').read_text())
plans=info('Fitted/seats')
base=info('base')
origin0=None
original=(rl/'Game_R4'/'assemble.py').read_text(encoding='utf8')
a=original.index('def read(path,T)');b=original.index('    for j,(p,f,n,uv) in enumerate(objects):')
func=original[a:b].replace("F/(name+'.npz')","tmp/'Fitted'/(name+'.npz')").replace("batch/'Rails'","capture/'Rails'").replace('in enumerate(data)','in enumerate(stock)')
exec(compile(func+'    return T,objects,correction,counts\n',str(rl/'Game_R4'/'assemble.py'),'exec'))
catalog={}
for k in ['M4A1_1']+sorted(set(plans)-{'M4A1_1'}):
    row=plans[k];job=jobs[row['job'][:-2]]
    T,objects,adj,counts=export(k,row)
    # TacticalDeviceComponent uses a separate longitudinal bearing centre when it attaches a
    # blessed module to the underside of the M16 or either Black Falcon AKM rail.
    dy=(31.97367-31.24774)*10 if job['definition'] in ('ue_m16a2','ue_akm') else 0.
    T[1,3]+=dy
    sockets={s:[v[0],v[1]-.1*dy,v[2]] for s,v in row['sockets_ue_cm'].items()}
    folder=F/k;folder.mkdir(exist_ok=True)
    m=materialset['Polymer715' if k=='DanWesson715' else 'Graphite']
    col=group(k);files=[]
    bpy.ops.object.select_all(action='DESELECT')
    for j,(p,f,n,uv) in enumerate(objects):
        name='SM_BL01_'+k+'_LOD'+str(j)
        pos=p@T[:3,:3].T+T[:3,3]
        norm=n@np.linalg.inv(T[:3,:3])
        norm/=np.maximum(1e-10,np.linalg.norm(norm,axis=2,keepdims=True))
        mesh=new_mesh(name,pos*.001,f,norm,uv)
        obj=add(name,mesh,col,m);obj.select_set(True);bpy.context.view_layer.objects.active=obj
        marks=[]
        if j==0:
            for key,v in sockets.items():
                e=marker('SOCKET_'+key,(v[0]*10,-v[1]*10,v[2]*10),col,obj)
                marks.append(e);e.select_set(True)
        path=folder/(name+'.fbx')
        state=bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH','EMPTY'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='RELATIVE',embed_textures=False)
        if 'FINISHED' not in state:raise RuntimeError(str(path))
        files.append(dict(file=path.relative_to(dst).as_posix(),triangles=len(f)))
        if j==0:
            for e in marks:e.name=k+'__'+e.name;e.select_set(False)
            obj.select_set(False)
            if origin0 is None:
                origin0=obj
                centre=(T@[-42.43,0,4,1])[:3]*.001
                direction=T[:3,:3]@[.97,-1,-.502]
        else:
            bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(mesh)
    col.hide_render=col.hide_viewport=(k!='M4A1_1')
    catalog[k]=dict(definition=job['definition'],body=job['body'],slot=int(row['job'][-1]),capture=row['job'],grips=row['grips'],seat='profiled' if row['insert'] else 'direct',
       sockets_ue_cm=sockets,files=files,material=m.name,frame_mm=T.tolist(),scale=row['scale'],longitudinal_compensation_mm=dy,outward_mm=adj,
       triangle_contacts_at_seating=counts,uv_area=float(base['bake']['uv_area_body']+abs(np.linalg.det(uv[len(stock[2]['f']):,1:]-uv[len(stock[2]['f']):,:1])).sum()*.5))
    print('Fitting',k,[x['triangles'] for x in files],flush=True)
bpy.context.view_layer.objects.active=origin0
lighting_view(tuple(centre),.157,tuple(direction))
scene['Artwork']='BL-01 B   /   R2    •    individual rail assemblies'
notes(['One visible slot at a time. Select and focus the intended LOD0 after changing collections.','Files in FBX retain weapon local origins and the pair of sockets in LOD0.','Prepared in Blender. No engine installation.'])
save('BL01_Fitted.blend')
summary=dict(guns=len({r['definition'] for r in catalog.values()}),configurations=len(jobs)-1,
   slots=len(catalog),export_count=sum(len(r['files']) for r in catalog.values()),grip_combinations=sum(r['grips'] for r in catalog.values()),
   direct=sum(r['seat']=='direct' for r in catalog.values()),profiled=sum(r['seat']=='profiled' for r in catalog.values()))
summary['configurations']=len({(r['definition'],r['body']) for r in catalog.values()})
(dst/'BL01_manifest.json').write_text(json.dumps(dict(revision='BL-01 R2',lettering='B',primary_uv='UV0_PBR',source='../Concept_R1b/BL01_Concept.blend',capture=str(capture/'Rails'),runtime_tested=False,installed=False,**base,summary=summary,variants=catalog),indent=2),encoding='utf8')
print('BL01',summary,flush=True)
