import sys,math,json,pickle,bpy,bmesh
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
import numpy as np
levels,spans=pickle.load((WORK/'patch.pkl').open('rb'))
def targeted(uv):
    x,y=uv.x*4096,uv.y*4096
    return any(a-.02<=x<=c+.02 and b-.02<=y<=d+.02 for a,b,c,d in spans)
def edit(ob,models,full):
    bm=bmesh.new();me=ob.data;bm.from_mesh(me)
    weights=bm.verts.layers.deform.verify()
    finish=bm.faces.layers.int.get('FinishID')
    uv=bm.loops.layers.uv.get('UV0')
    old=set(bm.verts) if full else {v for f in bm.faces if targeted(f.loops[0][uv].uv) for v in f.verts}
    if not old:raise RuntimeError(ob.name)
    if not full and any(vv not in old for v in old for e in v.link_edges for vv in e.verts):raise ValueError('Partial chart')
    bmesh.ops.delete(bm,geom=list(old),context='VERTS')
    for p in models:
        vs=[];tag=ob.vertex_groups[p['bone']].index
        for x,y,z in p['v']:
            v=bm.verts.new(((x-500)*.001,y*.001,z*.001));v[weights][tag]=1.;vs.append(v)
        faces={}
        for tri,st,mt,ch in zip(p['f'],p['uv'],p['finish'],p['chart']):
            f=bm.faces.new([vs[i] for i in tri]);f.smooth=True
            if finish is not None:f[finish]=int(mt)
            for l,t in zip(f.loops,st):l[uv].uv=tuple(t)
            faces[f]=ch
        bm.normal_update()
        for edge in set(e for v in vs for e in v.link_edges):
            if not edge.is_manifold:raise ValueError('Unjoined edge')
            a,b=edge.link_faces
            if edge.calc_face_angle()>1.18 or (faces[a]!=faces[b] and edge.calc_face_angle()>.45):
                edge.smooth=False
    bm.normal_update()
    leaks=sum(not e.is_manifold for e in bm.edges)
    reversed_edges=sum(not e.is_contiguous for e in bm.edges)
    flat=sum(f.calc_area()<1.e-16 for f in bm.faces)
    if leaks or reversed_edges or flat:raise RuntimeError((ob.name,leaks,reversed_edges,flat))
    bm.to_mesh(me);bm.free();me.update()
    ob['AP_detail']='R6 | recessed shading and open arcs'
    return {'triangles':len(me.polygons),'boundary_edges':leaks,'inconsistent_edges':reversed_edges,'degenerates':flat}
def seat_rounds(s):
    # Keep the full grip and flight paths. Ease only the final few art units, in the animated socket frame.
    matrices=np.load(BASE/'R5/poses.npz')['m'][1:].astype('d')
    ids=json.loads((BASE/'R5/Study/joints.json').read_text(encoding='utf8'))
    pivot=matrices[:,ids['tag_barrel_attach']]
    origins=np.linalg.inv(pivot)
    records={}
    def smooth(x):
        x=np.clip(x,0.,1.)
        return x*x*(3.-2.*x)
    for j,name in enumerate(['Live • A','Live • B','Ejected • A','Ejected • B']):
        obj=s.objects[name];current=matrices[:,j-4]
        relative=origins@current
        head=(relative@np.array([-.0175,0.,0.,1.]))[:,:3]
        centre=np.array([.11401,0.,.06787 if j%2==0 else .04817])
        gate=(1-smooth((np.linalg.norm(head-centre,axis=1)-.0007)/.011))*(np.linalg.norm(current[:,:3,0],axis=1)>.5)
        delta=(.11018-head[:,0])*gate
        target=current[:,:3,3]+pivot[:,:3,0]*delta[:,None]
        for seg in obj.animation_data.nla_tracks[0].strips:
            bag=seg.action.layers[0].strips[0].channelbag(seg.action_slot)
            for fc in bag.fcurves:
                if fc.data_path!='location':continue
                key=fc.keyframe_points;co=np.empty((len(key),2),'f')
                key.foreach_get('co',co.ravel())
                rows=np.rint(co[:,0]+seg.frame_start-seg.action_frame_start).astype(int)-1
                chosen=gate[rows]>.00001
                co[chosen,1]=target[rows[chosen],fc.array_index]
                key.foreach_set('co',co.ravel());fc.update()
        records[name]=int((gate>.00001).sum())
    s.frame_set(s.frame_current)
    return records

def author(animated):
    src=MOTION/'AutumnPheasant_Motion.blend' if animated else STATIC/'AutumnPheasant.blend'
    dst=FINAL/'AutumnPheasant_Motion.blend' if animated else MASTER/'AutumnPheasant.blend'
    bpy.ops.wm.open_mainfile(filepath=str(src))
    bpy.context.preferences.filepaths.save_version=0
    s=bpy.context.scene
    report={}
    for o in list(s.objects):
        if o.name.startswith('21 • Shadow insert'):bpy.data.objects.remove(o,do_unlink=True)
    for p in levels[0]:
        ob=s.objects[p['name']]
        report[ob.name]=edit(ob,[p],True)
    if not animated:
        for l in (1,2):
            ob=s.objects[f'AP_Bluing_LOD{l}']
            report[ob.name]=edit(ob,levels[l],False)
    for img in list(bpy.data.images):
        if not img.name.startswith('AP_Bluing_'):continue
        fn=Path(img.filepath).name
        if not fn.startswith('AP_Bluing_'):fn=img.name
        new=bpy.data.images.load(str(MASTER/'Textures/Bluing'/fn),check_existing=False)
        new.colorspace_settings.name=img.colorspace_settings.name;new.alpha_mode=img.alpha_mode
        new.pack();new.filepath='//Textures/Bluing/'+fn
        img.user_remap(new);bpy.data.images.remove(img);new.name=fn
    counts={'0':sum(len(o.data.polygons) for o in s.objects if o.get('joint'))}
    if not animated:
        for l in (1,2):counts[str(l)]=sum(len(o.data.polygons) for o in s.objects if o.type=='MESH' and o.name.endswith('_LOD'+str(l)))
    s['AP_model']='Autumn Pheasant • R6'
    if animated:
        s['AP_motion']='Motion R4 • retained R3 timing, articulated open tabs'
        report['seated_frames']=seat_rounds(s)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=False)
    print(dst,counts)
    return dict(mesh=report,triangles=counts,source=str(src))
result={k:author(k=='animation') for k in ('model','animation')}
(MASTER/'R6.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
