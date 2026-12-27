import bpy,sys,json,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
d=read(base/'extract.json')
for k,v in d.items():
    if not re.search(r'AP14_Sofa|Staff_CoffeeTable|AP_Floor_Living|AP7_TreadmillBelt|AP_MediaConsoleCellFront|AP13_WindowHead|KP_BaseFront|AP_Wall_East_|BP_BedRefined|AP5_Door_Balcony_Frame|AP13_TVBackdrop|AP_LivingRug|AP13_Soundbar|AC_Treadmill|AP7_WindowGlass|BP_ReadingFixture',k):continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(base/'Input'/(k+'.fbx')))
    o=next(x for x in bpy.context.scene.objects if x.type=='MESH')
    me=o.data
    me.transform(o.matrix_world.copy())
    bb=lambda vs:[[round(f(t.co[i] for t in vs)*100,3) for i in range(3)] for f in [min,max]]
    print('SLOTS',k[7:-7],v['slots'],[s.name for s in me.materials])
    print('BB',k[7:-7],[[round(x,3) for x in a] for a in v['bounds']],bb(me.vertices))
    if re.search('AP14_Sofa|Staff_CoffeeTable|AP_MediaConsoleCellFront|AP13_WindowHead|KP_BaseFront|AP_Floor_Living|AP13_TVBackdrop|AP_LivingRug|AP5_Door_Balcony_Frame',k):
        import bmesh
        bm=bmesh.new();bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
        seen=set();pieces=[]
        for v in bm.verts:
            if v in seen:continue
            q=[v];part=[]
            while q:
                vert=q.pop()
                if vert in seen:continue
                seen.add(vert);part.append(vert)
                q.extend(e.other_vert(vert) for e in vert.link_edges)
            b=bb(part);span=[hi-lo for lo,hi in zip(*b)]
            pieces.append((sum(span),b,list(set(f.material_index for t in part for f in t.link_faces))))
        print('PIECES',k[7:-7],[(b,i) for n,b,i in sorted(pieces,reverse=True)[:7]])
        bm.free()
