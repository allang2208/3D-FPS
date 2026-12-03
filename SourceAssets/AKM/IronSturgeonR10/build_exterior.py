"""Author the equal-section Red Ridge game exterior from its packed R9 master."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from finish_layout import CROWN, JOIN, NOSE, SIDE, chart

LAST_TRANSITION = -.124


def mix(a, b, f):
    return a + (b-a)*f


def clamp(value):
    return max(0., min(1., value))


def fade(a, b, value):
    t=clamp((value-a)/(b-a))
    return t*t*(3-2*t)


def table(keys, value):
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if value<=b:
            return mix(x,y,clamp((value-a)/(b-a)))
    return keys[-1][1]


def evaluated_cloud(objects):
    graph=bpy.context.evaluated_depsgraph_get()
    triangles=[]
    for obj in objects:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        vertices=[tuple(evaluated.matrix_world @ v.co) for v in mesh.vertices]
        for tri in mesh.loop_triangles:
            pts=tuple(vertices[i] for i in tri.vertices)
            ys=[p[1] for p in pts]
            triangles.append((min(ys),max(ys),pts))
        evaluated.to_mesh_clear()
    return triangles


class Slice:
    def __init__(self, triangles, y):
        self.segments=[]
        for low,high,points in triangles:
            if not low<=y<high:
                continue
            cut=[]
            for a,b in zip(points,points[1:]+points[:1]):
                if (a[1]<=y<b[1]) or (b[1]<=y<a[1]):
                    k=(y-a[1])/(b[1]-a[1])
                    cut.append((mix(a[0],b[0],k),mix(a[2],b[2],k)))
            if len(cut)==2:
                self.segments.append(tuple(cut))
        pts=[p for edge in self.segments for p in edge]
        if not pts:
            raise ValueError(f"No exterior surface at illustration station {y}")
        self.left=min(p[0] for p in pts)
        self.right=max(p[0] for p in pts)
        self.bottom=min(p[1] for p in pts)
        self.top=max(p[1] for p in pts)
        self.peak=(max(pts,key=lambda p:p[0])[1]-self.bottom)/(self.top-self.bottom)

    def side(self,t,sign):
        z=mix(self.bottom,self.top,t)
        hits=[]
        for a,b in self.segments:
            if min(a[1],b[1])<=z<=max(a[1],b[1]) and abs(a[1]-b[1])>1e-9:
                hits.append(mix(a[0],b[0],(z-a[1])/(b[1]-a[1])))
        return (max(hits) if sign>0 else min(hits))*sign

    def roof(self,x,upper):
        hits=[]
        for a,b in self.segments:
            if min(a[0],b[0])<=x<=max(a[0],b[0]) and abs(a[0]-b[0])>1e-9:
                hits.append(mix(a[1],b[1],(x-a[0])/(b[0]-a[0])))
        if not hits:
            return self.top if upper else self.bottom
        return max(hits) if upper else min(hits)

    def record(self):
        return dict(width=self.right-self.left,height=self.top-self.bottom,
                    sides=[self.left,self.right],crown=self.top,hem=self.bottom)


def context(obj):
    return any(c.name.startswith("90 ") for c in obj.users_collection)


def protected_trim(obj):
    return any(c.name.startswith("09 ") for c in obj.users_collection)


def cut_rear(old):
    retained=[]
    graph=bpy.context.evaluated_depsgraph_get()
    for obj in old:
        if protected_trim(obj):
            retained.append(obj)
            continue
        ys=[(obj.matrix_world @ v.co).y for v in obj.data.vertices]
        if max(ys)<JOIN+.00001:
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        if min(ys)<JOIN:
            # The crossing segments include the old relief keys and bevels in
            # their evaluated form. Their UVs and normals arrive with that mesh.
            mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(graph),
                         preserve_all_data_layers=True,depsgraph=graph)
            obj.modifiers.clear()
            obj.data=mesh
            bm=bmesh.new()
            bm.from_mesh(mesh)
            result=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                plane_co=(0,JOIN,0),plane_no=(0,1,0),dist=1e-8,clear_inner=True)
            edges=[e for e in result["geom_cut"] if isinstance(e,bmesh.types.BMEdge)
                   and e.is_valid and e.is_boundary]
            if edges:
                caps=bmesh.ops.holes_fill(bm,edges=edges,sides=0)["faces"]
                uv=bm.loops.layers.uv.active
                for face in caps:
                    for loop in face.loops:
                        loop[uv].uv=(.52,.052)
            bm.to_mesh(mesh)
            bm.free()
            mesh.update()
        retained.append(obj)
    return retained


class Exterior:
    def __init__(self, anchor, material):
        self.ref=anchor
        self.mat=material
        self.group=bpy.data.collections.new("12 Continuous graphite and garnet skin")
        bpy.context.scene.collection.children.link(self.group)
        self.stations=[]
        self.parts=[]

    def plane(self,y,t,sign,inset=0.):
        h=self.ref.top-self.ref.bottom
        z=self.ref.bottom+h*t
        half=self.ref.right if sign>0 else -self.ref.left
        corner=table([(0,.77),(.035,.89),(.073,1),(.914,1),(.962,.920),(1,.78)],t)
        # Use the real rear cross-section at the handoff, preserving its compound
        # shoulder. The larger central expanse shares a constant graphic envelope.
        f=fade(LAST_TRANSITION,JOIN,y)
        rear=self.ref.side(max(.00001,min(.99999,t)),sign)
        lip=fade(0,.014,abs(t-self.ref.peak))
        x=mix(half*corner-inset*lip,rear,f)
        return (sign*x,y,z)

    def make(self,name,verts,faces,uvs,smooth=None):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        mesh.materials.append(self.mat)
        uv=mesh.uv_layers.new(name="ReferenceFinish")
        for i,p in enumerate(mesh.polygons):
            for loop,coord in zip(p.loop_indices,uvs[i]):
                uv.data[loop].uv=coord
            p.use_smooth=bool(smooth and smooth[i])
        obj=bpy.data.objects.new(name,mesh)
        self.group.objects.link(obj)
        self.parts.append(obj)
        return obj

    def add_station(self,y_of_t,heights,depths):
        self.stations.append((y_of_t,heights,depths))

    def layout(self):
        # Eight face bands share their vertices. Gaps are actual setbacks.
        # From bottom to top: dark skirt, lower face, bevel, broad lower skin,
        # seam, bright edge, upper plane, upper shoulder.
        cap=[.035,.075,.115,.395,.448,.472,.482,.515,.914,.962]
        cap_d=[0,0,.0006,.00015,.00060,.0025,.0013,.00020,0,0]
        diag=lambda t:mix(-.361,-.315,t)
        def fixed(y): return lambda t:y
        # Nose casting has a narrow rounded perimeter, then reaches full size.
        for y,d in ((NOSE,.0017),(NOSE+.0011,.00075),(NOSE+.0037,0),
                    (NOSE+.008,0),(-.461,0),(-.411,0)):
            self.add_station(fixed(y),cap,[v+d for v in cap_d])
        for near,d in ((-.0028,0),(-.0014,.00055),(0,.00130),
                       (.00058,.0004),(.00148,.00015),(.0022,.0007)):
            self.add_station(lambda t,k=near:diag(t)+k,cap,[v+d for v in cap_d])
        # This step interpolates the artwork over its oblique cut. The garnet
        # sail narrows upward; beneath it the twill broadens and joins the receiver.
        def bands(lower,upper):
            return [.035,.073,lower,lower+.008,(lower+upper)*.5,upper,upper+.007,
                    upper+.023,.914,.962]
        depths=[0,0,.00135,.0010,.0008,.0012,.00035,.00020,0,0]
        for f,low,high in ((.017,.085,.18),(.13,.091,.28),(.31,.12,.44),
                           (.52,.16,.62),(.73,.26,.77),(.88,.37,.866)):
            self.add_station(lambda t,w=f:mix(diag(t),JOIN,w),bands(low,high),depths)
        # The upper red plane ends on a thin dark return. The original rear crest is black.
        for f,low in ((.90,.395),(.945,.427),(.98,.453),(1.00012,.465)):
            self.add_station(lambda t,w=f:mix(diag(t),JOIN,w),bands(low,.882),
                             [0,0,.0012,.0008,.00055,.00065,.00055,.0004,0,0])

    def flank(self,sign):
        vertices=[]; faces=[]; uvs=[]
        sections=[]
        extra=[i/48. for i in range(2,47)]+[self.ref.peak-.001,self.ref.peak,self.ref.peak+.001]
        for yfun,levels,depths in self.stations:
            section=[]
            indices={}
            for band,(a,b) in enumerate(zip(levels,levels[1:])):
                ts=sorted({a,b,*[v for v in extra if a+.00001<v<b-.00001]})
                line=[]
                for t in ts:
                    if t not in indices:
                        depth=mix(depths[band],depths[band+1],(t-a)/(b-a))
                        indices[t]=len(vertices)
                        vertices.append(self.plane(yfun(t),t,sign,depth))
                    line.append(((t-a)/(b-a),indices[t]))
                section.append(line)
            sections.append(section)
        for j in range(len(sections)-1):
            for k in range(len(sections[j])):
                left,right=sections[j][k],sections[j+1][k]
                i=h=0
                while i<len(left)-1 or h<len(right)-1:
                    vl=left[i+1][0] if i+1<len(left) else 2
                    vr=right[h+1][0] if h+1<len(right) else 2
                    if abs(vl-vr)<1e-7:
                        face=(left[i][1],right[h][1],right[h+1][1],left[i+1][1])
                        i+=1;h+=1
                    elif vl<vr:
                        face=(left[i][1],right[h][1],left[i+1][1])
                        i+=1
                    else:
                        face=(left[i][1],right[h][1],right[h+1][1])
                        h+=1
                    if sign<0: face=face[::-1]
                    faces.append(face)
                    # All side bands share the same artwork projection, including the oblique join.
                    uvs.append([chart(SIDE,(vertices[n][1]-NOSE)/(JOIN-NOSE),
                                      (vertices[n][2]-self.ref.bottom)/(self.ref.top-self.ref.bottom)) for n in face])
        self.make("Inlaid longitudinal fascia "+("L" if sign>0 else "R"),vertices,faces,uvs)

    def rail(self,upper):
        t=.962 if upper else .035
        outer=self.ref.top if upper else self.ref.bottom
        across=[-1,-.94,-.83,-.74,-.67,-.52,-.36,0,.36,.52,.67,.74,.83,.94,1]
        verts=[]; faces=[]; uvs=[]
        ystations=sorted({s[0](t) for s in self.stations}|
                         {-.515,-.507,-.493,-.478,-.464,-.194,-.185,-.174,-.160,-.142,-.119,-.101,-.091})
        for y in ystations:
            for frac in across:
                sign=1 if frac>=0 else -1
                nose_edge=max(0,1-(y-NOSE)/.0037)*.0017
                x,_,seam=self.plane(y,t,sign,nose_edge)
                x*=abs(frac)
                z=mix(outer,seam,clamp((abs(frac)-.77)/.23))
                old=self.ref.roof(x,upper)
                z=mix(z,old,fade(LAST_TRANSITION,JOIN,y))
                if abs(frac)==1:
                    z=seam
                if upper:
                    hood=(fade(-.516,-.506,y)*(1-fade(-.492,-.470,y))
                          +fade(-.201,-.181,y)*(1-fade(-.119,-.090,y)))
                    z-=.012*hood*(1-fade(.36,.74,abs(frac)))
                verts.append((x,y,z))
        n=len(across)
        for j in range(len(ystations)-1):
            for k in range(n-1):
                a=j*n+k
                face=(a,a+1,a+n+1,a+n)
                if not upper: face=face[::-1]
                faces.append(face)
                uvs.append([chart(CROWN,(verts[i][1]-NOSE)/(JOIN-NOSE),
                                  .5+verts[i][0]/(self.ref.right-self.ref.left)) for i in face])
        self.make("Continuous crown" if upper else "Continuous undercut",verts,faces,uvs)
        return [verts[k] for k in range(n)]

    def front(self,roof,hem):
        levels=self.stations[0][1]
        depths=self.stations[0][2]
        # A closed decorative end with an inset brushed-metal face and a rounded rim.
        left=[self.plane(NOSE,t,1,d) for t,d in zip(levels,depths)]
        right=[self.plane(NOSE,t,-1,d) for t,d in zip(levels,depths)]
        loop=left+roof[-2:0:-1]+right[::-1]+hem[1:-1]
        mid=(self.ref.top+self.ref.bottom)/2
        verts=[];faces=[];uvs=[]
        for scale,dy in ((1.,0),(.989,-.0005),(.966,-.0013),(.925,-.0013),(.906,-.0010)):
            verts.extend((x*scale,NOSE+dy,mid+(z-mid)*scale) for x,y,z in loop)
        n=len(loop)
        for j in range(4):
            for k in range(n):
                h=(k+1)%n;a=j*n+k;b=j*n+h
                face=(a,b,b+n,a+n)
                faces.append(face)
                uvs.append([chart(SIDE,.105+verts[i][0]*1.90,
                                  .67+.52*(verts[i][2]-mid)) for i in face])
        faces.append(tuple(reversed(range(4*n,5*n))))
        uvs.append([chart(SIDE,.145+verts[i][0]*2.25,.65+.67*(verts[i][2]-mid)) for i in faces[-1]])
        obj=self.make("Blunt graphite face and rolled bezel",verts,faces,uvs)
        bm=bmesh.new();bm.from_mesh(obj.data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        # Open rear end of this shallow casting means a global orientation guess is
        # ambiguous; ensure the visible end faces the front of the illustration.
        if max(bm.faces,key=lambda f:f.calc_area()).normal.y>0:
            bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(obj.data);bm.free();obj.data.update()


def export(master,output):
    output.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(master))
    old=[obj for obj in bpy.context.scene.objects if obj.type=="MESH" and not context(obj)]
    body=[obj for obj in old if not protected_trim(obj) and not any(
        c.name.startswith("06 ") for c in obj.users_collection)]
    source=evaluated_cloud(body)
    anchor=Slice(source,JOIN+.000015)
    kept=cut_rear(old)
    material=bpy.data.materials["RR_HexReliefFinish"]
    for node in material.node_tree.nodes:
        if node.type!="TEX_IMAGE" or not node.image:
            continue
        original=node.image
        filename=Path(bpy.path.abspath(original.filepath)).name
        replacement=bpy.data.images.load(str(output/"Textures"/filename),check_existing=False)
        replacement.colorspace_settings.name=original.colorspace_settings.name
        replacement.pack()
        node.image=replacement
    front=Exterior(anchor,material)
    front.layout()
    front.flank(1);front.flank(-1)
    crown=front.rail(True);sole=front.rail(False)
    front.front(crown,sole)
    pieces=kept+front.parts
    graph=bpy.context.evaluated_depsgraph_get()
    finished=evaluated_cloud([p for p in pieces if not protected_trim(p)])
    stations={"front_shoulder":NOSE+.008,"cap_mid":-.446,"oblique_joint":-.344,
              "fore_end":-.235,"body_transition":-.135,"join_front":JOIN-.0002,
              "join_body":JOIN+.0002}
    records={name:Slice(finished,y).record() for name,y in stations.items()}
    details=dict(reference_method="triangle/plane section of the existing rear skin; ornaments and sights excluded",
        units="Blender art units", reference_station=JOIN,reference=anchor.record(),sections=records,
        concept="AKM_IronSturgeon_RedRidge_R10_UniformExterior.png", editable_parts=len(pieces))
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=front.parts[0]
    bpy.context.preferences.filepaths.save_version=0
    stem="AKM_RedRidge_R10"
    bpy.ops.wm.save_as_mainfile(filepath=str(output/(stem+"_Master.blend")))
    flattened=[]
    for part in pieces:
        mesh=bpy.data.meshes.new_from_object(part.evaluated_get(graph),
                    preserve_all_data_layers=True,depsgraph=graph)
        obj=bpy.data.objects.new("Export "+part.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        flattened.append(obj)
    for obj in flattened: obj.select_set(True)
    joined=flattened[0]
    bpy.context.view_layer.objects.active=joined
    bpy.ops.object.join()
    joined.name=joined.data.name="SM_AKM_RedRidge_Exterior"
    tri=joined.modifiers.new("Export triangles","TRIANGULATE")
    tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    joined.data.validate(clean_customdata=False)
    joined.data.update()
    details["triangles"]=len(joined.data.polygons)
    details["material_slots"]=len(joined.data.materials)
    bpy.ops.export_scene.fbx(filepath=str(output/(stem+"_Exterior.fbx")),use_selection=True,
              object_types={"MESH"},axis_forward="-Y",axis_up="Z",use_tspace=True,
              bake_anim=False,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(output/(stem+"_Exterior.glb")),export_format="GLB",
              use_selection=True,export_tangents=True,export_animations=False,
              export_cameras=False,export_lights=False)
    (output/"exterior_sections.json").write_text(json.dumps(details,indent=2),encoding="utf8")
    (output/"R10_SurfaceReady.json").write_text(json.dumps({"fbx":stem+"_Exterior.fbx",
        "finish":"R10 registered side and crown", "textures": ["BaseColor","NormalGL","ORM","Coat"]},indent=2),encoding="utf8")
    print(f"R10_UNIFORM_EXTERIOR parts={len(pieces)} triangles={details['triangles']} slots={details['material_slots']}",flush=True)


if __name__=="__main__":
    source,dest=sys.argv[sys.argv.index("--")+1:]
    export(Path(source).resolve(),Path(dest).resolve())
