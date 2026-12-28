"""Retessellate CAD profiles on the authored rings and keep all texture chart boundaries."""
import bpy,pickle,json
from pathlib import Path
from collections import defaultdict
import numpy as np
work=Path(__file__).resolve().parents[3]/'Work'/Path(__file__).resolve().parent.name/'R3'

def lower(p,level):
    v=p['v'];n=int(p['f'][0].max())-1
    loop=p['name'].startswith(('04 ','06 '))
    m=(len(v)-(0 if loop else 2))//n
    rev=int(p['f'][0][0])!=0
    orig=p['uv'][:,::-1] if rev else p['uv']
    sh=p['sheet']
    if sh==2:
        if level==2 and (p['mat']==6 or (np.ptp(v,axis=0).max()<2.0)):return None
        if level==2 and p['name'].startswith('31 ') and m>20:return None
        count=6 if level==1 else 4
        nr=max(4,round(m*(.65 if level==1 else .40)))
        I=np.unique(np.round(np.linspace(0,m-1,nr)).astype(int))
    else:
        count=max(6,round(n/(1.55 if level==1 else 2.6)))
        count=min(n,4*round(count/4))
        if m>=30 and not loop:
            I=np.unique(np.r_[0,1,np.arange(0,m-1,2 if level==1 else 3),m-2,m-1])
        else:I=np.arange(m+int(loop))
    J=np.round(np.linspace(0,n,count+1)).astype(int)
    if sh==2 and n in (10,11):J[-2]=n-1
    V=v[:m*n].reshape(m,n,3)[I[:-1] if loop else I][:,J[:-1]].reshape(-1,3)
    faces=[];uv=[]
    for i,(a,b) in enumerate(zip(I,I[1:])):
        for j,(c,d) in enumerate(zip(J,J[1:])):
            l=i*count+j;r=i*count+(j+1)%count
            ll=(l+count)%len(V);rr=(r+count)%len(V)
            faces.extend([(l,r,rr),(l,rr,ll)])
            u00=orig[2*(a*n+c),0];u01=orig[2*(a*n+d-1),1]
            u11=orig[2*((b-1)*n+d-1),2];u10=orig[2*((b-1)*n+c)+1,2]
            uv.extend([(u00,u01,u11),(u00,u11,u10)])
    if not loop:
        V=np.vstack((V,v[-2:]))
        for side in (0,1):
            off=2*n*(m-1)+side*n
            r=side*(len(I)-1)*count
            for j,(c,d) in enumerate(zip(J,J[1:])):
                a,b=j,(j+1)%count
                faces.append((r+a,r+b,len(V)-2+side) if side else (r+b,r+a,len(V)-2))
                uv.append((orig[off+c,0],orig[off+d-1,1],orig[off+c,2]) if side else (orig[off+d-1,0],orig[off+c,1],orig[off+c,2]))
    faces=np.array(faces);uv=np.array(uv)
    return (V,faces[:,::-1],uv[:,::-1]) if rev else (V,faces,uv)

def build(rig):
    pieces=pickle.load((work/'seated.pkl').open('rb'))
    report={}
    for level in [1,2]:
        col=bpy.data.collections.new(f'0{level+2}  /  LOD{level} • reference');bpy.context.scene.collection.children.link(col)
        report[level]=0
        for sh,label in enumerate(['Walnut','Bluing','Chase']):
            verts=[];faces=[];coords=[];groups=defaultdict(list)
            for p in pieces:
                if p['sheet']!=sh:continue
                z=lower(p,level)
                if z is None:continue
                vs,fs,uv=z
                groups[p['bone']].extend(range(len(verts),len(verts)+len(vs)))
                faces.extend(fs+len(verts));verts.extend(vs);coords.extend(uv)
            geo=bpy.data.meshes.new('AP_'+label+'_LOD'+str(level))
            geo.from_pydata(((np.array(verts)-[500,0,0])*.001).tolist(),[],np.asarray(faces).tolist())
            geo.update();geo.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
            tex=geo.uv_layers.new(name='UV0')
            tex.data.foreach_set("uv",np.array(coords,np.float32).ravel())
            geo.materials.append(bpy.data.materials['AP  /  '+label])
            obj=bpy.data.objects.new(geo.name,geo);col.objects.link(obj)
            obj.parent=rig
            for joint,ix in groups.items():
                obj.vertex_groups.new(name=joint).add(ix,1.,'REPLACE')
            mod=obj.modifiers.new('Rigid bone follower','ARMATURE');mod.object=rig
            report[level]+=len(faces)
        col.hide_render=True;col.hide_viewport=True
    print('LOD',report);(work/'levels.json').write_text(json.dumps(report))
