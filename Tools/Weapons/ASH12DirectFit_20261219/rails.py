"""Accepted EX shoulders and Roseline A. The rail itself belongs to the receiver and the one-piece clamp belongs to the item."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from common import *
from handfit import tree
sys.path.append(str(Path(__file__).resolve().parent.parent/'RailLock_20261219/Direct_R3'))
import forge as a
bpy=a.bpy
from mathutils import Matrix,Vector
layouts={'EX_L':(1,1,55.75,12.1,27.962,7.55),'EX_R':(1,-1,55.75,12.1,27.262,7.55),
         'RL_L':(2,1,43.5,12.7,27.45,6.74),'RL_Nose':(2,1,142.,-26.05,28.94,6.15)}
def layout(key):
    i,s,y,z,d,h=layouts[key]
    return np.diag([s,1.,s]),np.array([s*d,y,z])
def base_shape(key):
    i,s,y,z,d,h=layouts[key]
    if i==1:
        absolute=[(28.05,13.77),(29.63,12.19),(33.54,12.19),(42.38,6.45),(80.87,6.45),(83.45,9.03),(83.45,15.21),(81.23,17.43),(30.31,17.43),(28.05,15.17)]
        return [(u-y,(v-z)*s) for u,v in absolute]
    return a.poly(0,0,55.64,10.84 if key=='RL_L' else 10.42,1.92)
def plate(key):
    i,s,y,z,d,h=layouts[key]
    poly=base_shape(key)
    # Single rail casting: swept root follows the solid upper shoulder and clears the sloping cuts.
    a.slab('Contour-matched flat foot',poly,0.,1.83,0,.185)
    a.slab('Rail neck',a.poly(0,0,53.6,10.12,1.72),1.72,2.13,1,.12)
    for j in range(-2,3):
        cy=j*9.52
        xz=[(1.91,-h+.94),(2.84,-h),(3.39,-h),(5.11,-h+1.63),(5.11,h-1.63),(3.39,h),(2.84,h),(1.91,h-.94)]
        a.form('Tooth '+str(j+3),[(cy-2.42,xz),(cy+2.42,xz)],1,.122,along=True)
    for sign in (-1,1):
        y0=sign*24.09
        z0=1.84*s if i==1 and sign==-1 else 0.
        a.slab('Recess',a.circ(y0,z0,2.11),2.02,2.25,4,.071)
        a.form('Countersunk collar',[(x,a.circ(y0,z0,rad)) for x,rad in [(2.1,1.98),(2.38,1.87),(2.5,1.55),(2.33,1.31),(2.1,1.31)]],3,0,loop=True)
        rings=[]
        for d0,rad,star in [(2.17,1.25,0),(2.34,1.26,0),(2.4,1.16,0),(2.4,.65,1),(2.31,.56,1),(2.21,.56,1)]:
            face=[]
            for j in range(24):
                theta=np.pi*j/12
                r=rad*(1+star*.153*np.cos(6*theta))
                face.append((y0+r*np.cos(theta),z0+r*np.sin(theta)))
            rings.append((d0,face))
        a.form('Torx socket',rings,1,0,loop=True)
        a.slab('Drive floor',a.circ(y0,z0,.72,12),2.243,2.26,4,0)
    for j in (-1,1):
        for index in (0,):
            a.slab('Index',a.poly(j*(14.3+index*9.52),-3.8,.65,1.05,.142),2.079,2.176,5 if i==2 else 3,.029)
    return poly

def main():
    report={}
    for i,keys in ((1,['EX_L','EX_R']),(2,['RL_L'])):
        a.blank();a.mat=a.trim_material();a.collection=bpy.context.collection
        seq=[];total=0
        for k in keys:
            a.pieces=[];plate(k)
            p,t,n,uv=a.collect()
            M,o=layout(k);o+=M[:,0]*json.loads((batch/'Inputs/concept.json').read_text())[k]['shift']
            o+=M[:,0]*.00034
            v=p@M.T+o
            for ob in a.pieces:
                ob.matrix_world=Matrix(M.tolist()).to_4x4();ob.location=(o*[.001,-.001,.001]).tolist()
            seq.append((v,t+total,n@M.T,uv));total+=len(v)
        P,T,N,U=[np.vstack(items) for items in zip(*seq)]
        G=np.array([[0.,1,0],[-1,0.,0],[0,0,1.]])
        key='Rail_'+str(i)
        write_mesh(src/(key+'.bin'),P@G.T,T,N@G.T,U)
        np.savez(w/(key+'.npz'),p=P,f=T)
        V,F=get(old/f'assembly_{i}___angled.npz')
        hits=len(tree(V,F).overlap(tree(P,T)))
        if hits:raise RuntimeError((key,hits))
        report[key]=dict(rail_tris=len(T),faces=len(T),sites=keys)
        ref=bpy.data.meshes.new('Body reference');ref.from_pydata((V*[.001,-.001,.001]).tolist(),[],F.tolist());ref.update()
        host=bpy.data.objects.new('Handguard • guide only',ref);a.collection.objects.link(host);host.hide_select=True
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':
                z=area.spaces.active;z.clip_start=.00001;z.clip_end=16.
                z.region_3d.view_distance=.182;z.region_3d.view_rotation=Vector((-1,-.22,-.27)).to_track_quat('-Z','Y')
                z.region_3d.view_location=(.025,-.048,.012);z.overlay.show_overlays=False
        bpy.ops.wm.save_as_mainfile(filepath=str(src/(key+'.blend')),compress=True,relative_remap=True)
    (src/'rails.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
