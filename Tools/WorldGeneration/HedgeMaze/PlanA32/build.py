"""Blender 5.1, centimetre authoring. Pavilion imports use original split indices, UVs and normals."""
from pathlib import Path
import bpy, math, numpy as np, os, json, random
from math import sin,cos,pi,tau
root=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))/"PlanA32"
dest=root/"Meshes"
dest.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
manifest={}
def emit(name,positions,tri,channels,normals=None,mat="Offering",smooth=None):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata((np.array(positions)*.01).tolist(),[],np.array(tri).tolist())
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.data.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    vi=np.empty(len(mesh.loops),dtype='int32')
    mesh.loops.foreach_get("vertex_index",vi)
    for i,ch in enumerate(channels):
        layer=mesh.uv_layers.new(name="UV%d"%i,do_init=False)
        layer.data.foreach_set("uv",np.ascontiguousarray(np.asarray(ch,dtype=np.float32)[vi]).ravel())
    mesh.uv_layers.active_index=0
    for p in mesh.polygons:p.use_smooth=True if smooth is None else smooth[p.index]
    if normals is not None:mesh.normals_split_custom_set_from_vertices(normals.tolist())
    mesh.update()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(dest/(name+".fbx")),use_selection=True,
        apply_unit_scale=True,apply_scale_options="FBX_SCALE_ALL",axis_forward="-Y",axis_up="Z",
        mesh_smooth_type="FACE",use_mesh_modifiers=False,use_tspace=True,add_leaf_bones=False,bake_anim=False)
    manifest[name]=dict(triangles=len(tri),vertices=len(positions))
    return obj

g=np.load(root/"Pavilion.npz")
source=g["pos"].copy()
raw=emit("SM_HM_A32_PavilionOriginal",source,g['index'],[g['uv'],g['tag']],g['normal'],"Pavilion")
raw.hide_set(True)
# Keep the same topology, normals, atlas, platform and shell. Only slide the hanging
# fixture as a rigid object, taking up the excess length of its thin suspension rod.
placed=source.copy()
z=source[:,2]
r=np.linalg.norm(source[:,:2],axis=1)
lift=103.0
lamp=(z>150)&(z<=319)&(r<62)
chain=(z>319)&(z<433)&(r<24)
placed[lamp,2]+=lift
placed[chain,2]+=lift*(433.-z[chain])/(433.-319.)
emit("SM_HM_A32_MoonCourtPavilion",placed,g['index'],[g['uv'],g['tag']],g['normal'],"Pavilion")

# One batch per LOD. UV0 is the surface coordinate, UV1.x selects a material zone
# plus its fractional variation, UV1.y is the local height of the wick or profile.
def cluster(lod):
    v=[];uv=[];attr=[];tri=[];smooth=[]
    def vertex(pos,tag,t):
        x,y,z=pos
        uv.append((x*.056+y*.021,1-y*.054-z*.046))
        attr.append((tag,1.-t))
        v.append(pos)
        return len(v)-1
    def face(a,b,c,s=True):
        tri.append((a,b,c));smooth.append(s)
    def skin(n,tag,sections,point,flat=False,closed=True):
        last=None
        for sec in sections:
            row=[vertex(point(tau*i/n,*sec),tag,sec[-1]) for i in range(n)]
            if last is None:
                if closed:
                    for i in range(1,n-1):face(row[0],row[i+1],row[i],False)
            else:
                for i in range(n):
                    j=(i+1)%n
                    face(last[i],last[j],row[j],not flat)
                    face(last[i],row[j],row[i],not flat)
            last=row
        if closed:
            for i in range(1,n-1):face(row[0],row[i],row[i+1],not flat)
    # Weathered chamfered slate, narrow moulding, dark bronze foot and rolled lip.
    def slate(a,r,h,t):
        a+=pi/8
        f=r*.924/max(abs(cos(a)),abs(sin(a)))
        return (f*22*cos(a),f*18.5*sin(a),h+.065*sin(3*a))
    skin(8,.32,[(.94,.0,0),(1,.62,.14),(.992,1.4,.27),(.955,1.67,.34),
               (.96,2.9,.65),(1,3.18,.7),(.996,3.96,.89),(.955,4.47,1)],slate,True)
    def dish(a,r,h,t):return (r*18.65*cos(a),r*14.9*sin(a),h)
    skin([48,26,14][lod],1.41,[(.86,4.32,0),(.9,4.49,.2),(.986,5.06,.43),
           (1,5.5,.52),(.986,5.72,.6),(.962,5.72,.72),(.945,5.23,.81),(.84,4.87,.94),(.61,4.82,1)],dish)
    def pool(x,y,w,d,h,phase,n):
        def drop(a,r,z,t):
            f=r*(1+.113*sin(3*a+phase)+.074*sin(5*a-phase)+.047*cos(8*a))
            return (x+w*f*cos(a),y+d*f*sin(a),h+z+.045*sin(a*3+phase)*t)
        skin(n,2.3,[(.88,-.32,0),(1,0,.3),(.925,.21,.8),(.67,.29,1)],drop)
    # Radial offsets, height and diameter vary even among neighboring candles.
    candles=[(-9.2,3.9,15.8,2.23),(-2.6,6.7,20.6,2.6),(5.4,6.25,11.6,1.96),
             (10.8,.48,16.8,2.1),(.86,.05,24.6,2.86),(-5.74,-1.25,12.3,2.17),
             (-10.5,-5.3,7.35,1.86),(-.91,-7.16,9.55,2.28),(6.65,-5.68,13.6,2.05)]
    for k,(x,y,h,r) in enumerate(candles):
        rng=random.Random(985+k*711)
        ph=(k+.5)/len(candles);p=ph*tau
        bx,by=rng.uniform(-.47,.47),rng.uniform(-.38,.38)
        base=4.95
        if lod<2:
            pool(x,y,1.69*r,r*1.42,4.99+.045*(k%3),p,[27,14][lod])
        if not lod:
            pool(x+r*1.1*cos(p),y+r*1.1*sin(p),r*.94,r*.79,5.02,p,19)
        def brim(a):return .34*sin(3*a+p)+.145*cos(5*a-p)+.28*sin(a+3*p)+.12*cos(7*a)
        def body(a,d,z,w,t):
            f=d*r*(1+.018*cos(4*a+p)+.013*sin(3*a+z*.34+p))
            return (x+bx*t+f*cos(a),y+by*t+f*sin(a),base+z+w*brim(a))
        rings=[(1.09,-.14,0,0),(1.024,.85,0,.06),(1.006,h*.42,0,.42),
               (.994,h-2,.2,.8),(1.015,h-.66,.83,.94),(1.011,h-.18,1,.99),
               (.953,h,1,1),(.825,h-.078,.97,1),(.69,h-.54,.6,.99),(.61,h-1.07,.11,.982),(.48,h-1.16,0,.98)]
        if lod==1:rings=[rings[i] for i in [0,1,3,5,6,8,10]]
        if lod==2:rings=[rings[i] for i in [0,3,6,10]]
        skin([32,17,9][lod],3+ph,rings,body)
        # Raised cling runs. Narrow neck beneath the rim, swollen rounded drop at the end.
        for j in range([5,2,0][lod]):
            a=p+j*2.39996+rng.uniform(-.37,.37)
            length=h*rng.uniform(.13,.66)
            width=rng.uniform(.135,.32)
            def run(theta,d,s,t):
                az=a+.039*sin(5*s+p)
                z=h+brim(az)-length*(1-s)-.22
                u=max(0,z/h)
                f=r*.987+width*d*cos(theta)
                return (x+bx*u+f*cos(az)-width*d*sin(theta)*sin(az),
                        y+by*u+f*sin(az)+width*d*sin(theta)*cos(az),base+z)
            skin(8 if lod==0 else 5,4+ph,[(.18,.0,.4),(.93,.037,.45),(1.03,.092,.54),
                    (.64,.17,.6),(.42,.36,.7),(.59,.72,.8),(.99,.93,.96),(.8,1,1)],run)
        cx,cy,cz=x+bx,y+by,base+h-1.065
        def lathe(a,d,z,t):return (cx+d*cos(a),cy+d*sin(a),cz+z)
        if lod<2:
            skin([23,12][lod],5+ph,[(r*.61,-.22,0),(r*.625,.08,.8),(r*.45,.039,1)],lathe)
            def wick(a,d,z,t):return (cx+.3*t*t*cos(p)+d*cos(a),cy+.3*t*t*sin(p)+d*sin(a),cz+z)
            skin([8,5][lod],6+ph,[(.135,-.1,0),(.124,.57,.5),(.084,1.155,1)],wick)
        flame_h=3.95+.84*cos(3*p)+.47*sin(p)
        def flame(a,d,z,t):
            f=d*(.695+.085*sin(p))
            return (cx+.22*cos(p)+.78*z*z+.26*sin(5*z+p)*z+f*cos(a),
                    cy+.2*sin(p)+.4*sin(p*3)*z*z+f*sin(a),cz+.84+flame_h*z)
        fl=[(.2,0,0),(.64,.059,.059),(.92,.155,.155),(1,.27,.27),(.875,.438,.438),(.6,.61,.61),(.32,.795,.795),(.11,.948,.948),(.015,1,1)]
        if lod:fl=[fl[i] for i in [0,2,3,5,6,8]]
        skin([15,9,6][lod],7+ph,fl,flame)
    name="SM_HM_A32_CourtVotives"+("_LOD%d"%lod if lod else "")
    obj=emit(name,v,tri,[uv,attr],smooth=smooth)
    obj.location.x=7.+lod*1.25
for i in range(3):cluster(i)
bpy.ops.wm.save_as_mainfile(filepath=str(root/"MoonCourt.blend"),compress=True)
(root/"models.json").write_text(json.dumps(manifest,indent=2))
print(manifest)
