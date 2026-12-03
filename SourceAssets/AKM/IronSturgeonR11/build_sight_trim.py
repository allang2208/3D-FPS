"""Sculpt the raised irons of the Red Ridge cosmetic on its packed R10 game master."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

R10 = Path(__file__).resolve().parents[1] / "IronSturgeonR10"
sys.path.insert(0, str(R10))
from finish_layout import SIDE, chart


def mix(a, b, f):
    return a + (b-a)*f


def atlas(surface, a, b):
    # The graphite sample is on the R10 nose, above its enamel seam. Twill and
    # wine come from adjoining areas of the actual R10 colour/normal/coat chart.
    if surface == "graphite":
        return chart(SIDE, .07+.16*a, .58+.24*b)
    if surface == "twill":
        return chart(SIDE, .716+.080*a, .33+.16*b)
    if surface == "wine":
        return chart(SIDE, .527+.055*a, .80+.08*b)
    if surface == "copper":
        return .34+.14*a, .213+.016*b
    if surface == "satin":
        return .35+.18*a, .042+.023*b
    raise ValueError(surface)


class Trim:
    def __init__(self, collection, material, roof, center, length, half, rise, label):
        self.collection=collection
        self.material=material
        self.roof=roof
        self.center=center
        self.length=length
        self.half=half
        self.rise=rise
        self.label=label
        # Side shoulders on both sides of the R10 recess establish the body crest.
        self.deck=max(self.surface(x,center) for x in (-half,0,half))

    def surface(self, x, y):
        point,_,_,_=self.roof.ray_cast(Vector((x,y,1)),Vector((0,0,-1)))
        if point is None:
            raise ValueError("Decoration footprint leaves the R10 crown")
        return point.z

    def world(self, p):
        x,y,z=p
        return x*self.half,self.center+(y-.5)*self.length,self.deck+z*self.rise

    def mesh(self, name, points, faces, finishes, edge):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(points,[],faces)
        mesh.update()
        lookup={tuple(sorted(face)):finish for face,finish in zip(faces,finishes,strict=True)}
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        uv=mesh.uv_layers.new(name="ReferenceFinish")
        for face in mesh.polygons:
            finish=lookup[tuple(sorted(face.vertices))]
            normal=face.normal
            # Consistent projected texel scale over each family of faces.
            for i in face.loop_indices:
                x,y,z=mesh.vertices[mesh.loops[i].vertex_index].co
                u=(y-self.center)/self.length+.5
                v=(z-self.deck)/self.rise
                if abs(normal.z)>.67:
                    v=.5+x/(2*self.half)
                elif abs(normal.y)>.70:
                    u=.5+x/(2*self.half)
                clamp=lambda f:max(.005,min(.995,f))
                uv.data[i].uv=atlas(finish,clamp(u),clamp(v))
        mesh.materials.append(self.material)
        obj=bpy.data.objects.new(self.label+" | "+name,mesh)
        self.collection.objects.link(obj)
        if edge:
            bevel=obj.modifiers.new("Arris highlight","BEVEL")
            bevel.width=edge*self.rise
            bevel.segments=3
            bevel.limit_method="ANGLE"
            bevel.angle_limit=math.radians(21)
            bevel.harden_normals=True
            normals=obj.modifiers.new("Planar face normals","WEIGHTED_NORMAL")
            normals.keep_sharp=True
        return obj

    def shell(self, name, rings, walls, cap, edge, *, open_ring=False):
        n=len(rings[0])
        faces=[]
        finishes=[]
        if not open_ring:
            faces.append(tuple(reversed(range(n))))
            finishes.append(cap)
        count=len(rings) if open_ring else len(rings)-1
        for i in range(count):
            j=(i+1)%len(rings)
            for k in range(n):
                h=(k+1)%n
                faces.append((i*n+k,i*n+h,j*n+h,j*n+k))
                finishes.append(walls[i][k] if isinstance(walls[i],list) else walls[i])
        if not open_ring:
            faces.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
            finishes.append(cap)
        return self.mesh(name,[p for ring in rings for p in ring],faces,finishes,edge)

    def foot(self, hand):
        # Each foot follows the real crown across its full footprint. Corrugations
        # die out through the first rings, leaving a recessed hairline in the rim.
        outline=[(.37,.028),(.63,.017),(.86,.083),(.98,.18),(.98,.81),(.87,.91),
                 (.64,.983),(.38,.961),(.31,.87),(.31,.17)]
        contour=[]
        for (x,y),(nx,ny) in zip(outline,outline[1:]+outline[:1]):
            steps=max(1,math.ceil(abs(ny-y)*18))
            contour.extend((mix(x,nx,k/steps),mix(y,ny,k/steps)) for k in range(steps))
        rings=[]
        for scale,lift,level in ((1.,-.045,0),(.997,.020,.08),(.968,.062,.28),
                                  (.929,.083,.52),(.935,.105,.70),(.78,.167,1.)):
            ring=[]
            for x,y in contour:
                px,py,_=self.world((hand*mix(.63,x,scale),mix(.5,y,scale),0))
                skin=self.surface(px,py)
                ring.append((px,py,mix(skin,self.deck,level)+self.rise*lift))
            rings.append(ring)
        self.shell("Contoured shoulder foot",rings,["graphite","graphite","satin","wine","graphite"],
                   "graphite",.008)

    def side_panel(self, name, hand, outline, inside, outside, face, rim, edge):
        rings=[[self.world((hand*x,y,z)) for y,z in outline] for x in (inside,outside)]
        return self.shell(name,rings,[rim],face,edge)

    def front(self):
        # The faceted hood is open on either side. The deep inset, lip and crest
        # remain separate planes even with a single shared game material.
        outline=[(.125,.115),(.125,.55),(.255,.92),(.364,1.05),
                 (.554,1.05),(.685,.83),(.882,.36),(.835,.12)]
        hollow=[(.278,.30),(.276,.52),(.340,.70),(.390,.80),
                (.490,.80),(.554,.68),(.661,.43),(.644,.30)]
        inlay=[(.612,.846),(.663,.779),(.814,.435),(.781,.451)]
        for side in (-1,1):
            self.foot(side)
            specs=((outline,.515),(outline,.705),(hollow,.705),(hollow,.515))
            rings=[[self.world((side*x,y,z)) for y,z in poly] for poly,x in specs]
            self.shell("Open chamfered cheek",rings,["graphite","graphite","satin","graphite"],
                       "graphite",.020,open_ring=True)
            self.side_panel("Wine slash",side,inlay,.698,.721,"wine","copper",.006)
        crest=[(.268,.14),(.281,.45),(.374,.784),(.453,.816),(.510,.756),
               (.524,.451),(.587,.227),(.56,.142)]
        self.side_panel("Central graphite crest",1,crest,-.10,.10,"graphite","satin",.015)
        self.center_pad(.223,.623,.192)

    def center_pad(self,start,end,top):
        # Relief fills the decorative saddle under the middle crest.
        corners=[(-.47,start),(.47,start),(.58,start+.05),(.58,end-.05),
                 (.43,end),(-.43,end),(-.58,end-.05),(-.58,start+.05)]
        rings=[]
        for upper in (False,True):
            ring=[]
            for x,y in corners:
                px,py,pz=self.world((x,y,top))
                ring.append((px,py,pz if upper else self.surface(px,py)-.035*self.rise))
            rings.append(ring)
        self.shell("Inset graphite saddle",rings,["graphite"],"graphite",.014)

    def rear(self):
        shoulder=[(.070,.116),(.089,.259),(.230,.412),(.435,.545),(.615,.786),
                  (.674,.985),(.822,.985),(.912,.826),(.934,.258),(.883,.116)]
        relief=[(.172,.240),(.255,.340),(.468,.463),(.655,.752),(.702,.834),
                (.795,.819),(.826,.718),(.701,.551),(.435,.333),(.254,.230)]
        line=[(.244,.240),(.431,.348),(.685,.560),(.724,.565),
              (.701,.517),(.452,.314),(.292,.239)]
        tooth=[(.741,.816),(.759,.838),(.811,.762),(.793,.740)]
        for side in (-1,1):
            self.foot(side)
            self.side_panel("Stepped graphite shoulder",side,shoulder,.432,.718,
                            "graphite","graphite",.025)
            self.side_panel("Recessed twill facet",side,relief,.711,.747,
                            "twill","satin",.012)
            self.side_panel("Inset wine sweep",side,line,.740,.758,
                            "wine","graphite",.006)
            self.side_panel("Copper end stitch",side,tooth,.741,.757,
                            "copper","graphite",.006)
        # A dark recessed bridge connects the two shoulders below their crown.
        self.center_pad(.54,.87,.40)


def export(master, dest):
    dest.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(master))
    body_info=json.loads((master.parent/"exterior_sections.json").read_text(encoding="utf8"))
    old=bpy.data.collections["09 Iron sight exterior finish"]
    prior=list(old.objects)
    art=bpy.data.collections.new("13 Raised Red Ridge sight finish")
    bpy.context.scene.collection.children.link(art)
    crown=bpy.data.objects["Continuous crown"]
    graph=bpy.context.evaluated_depsgraph_get()
    surface=BVHTree.FromObject(crown,graph)
    material=bpy.data.materials["RR_HexReliefFinish"]
    ref=body_info["reference"]
    for role,label,span,breadth,height in (
        ("Front","Front visor",1.33,.73,.375),("Rear","Rear shoulders",1.23,.77,.32)):
        coords=[o.matrix_world @ v.co for o in prior if o.name.startswith(role+" sight")
                for v in o.data.vertices]
        low=min(p.y for p in coords)
        high=max(p.y for p in coords)
        trim=Trim(art,material,surface,(low+high)/2,(high-low)*span,
                  ref["width"]*breadth/2,ref["height"]*height,label)
        if role=="Front":
            trim.front()
        else:
            trim.rear()
    for o in prior:
        bpy.data.objects.remove(o,do_unlink=True)
    parts=[o for o in bpy.context.scene.objects if o.type=="MESH" and
           not any(col.name.startswith("90 ") for col in o.users_collection)]
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active=art.objects[0]
    stem="AKM_RedRidge_R11"
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(dest/(stem+"_Master.blend")),relative_remap=True)
    copies=[]
    for part in parts:
        mesh=bpy.data.meshes.new_from_object(part.evaluated_get(graph),
                                             preserve_all_data_layers=True,depsgraph=graph)
        obj=bpy.data.objects.new("Export "+part.name,mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world=part.matrix_world.copy()
        copies.append(obj)
    for obj in copies:
        obj.select_set(True)
    joined=copies[0]
    bpy.context.view_layer.objects.active=joined
    bpy.ops.object.join()
    joined.name=joined.data.name="SM_AKM_RedRidge_Exterior"
    tri=joined.modifiers.new("Game triangles","TRIANGULATE")
    tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bpy.ops.export_scene.fbx(filepath=str(dest/(stem+"_Exterior.fbx")),use_selection=True,
        object_types={"MESH"},axis_forward="-Y",axis_up="Z",use_tspace=True,bake_anim=False,path_mode="RELATIVE")
    bpy.ops.export_scene.gltf(filepath=str(dest/(stem+"_Exterior.glb")),export_format="GLB",
        use_selection=True,export_tangents=True,export_animations=False,export_cameras=False,export_lights=False)
    record=dict(revision="R11_RaisedSightTrim",fbx=stem+"_Exterior.fbx",donor=master.as_posix(),
                source_finish="R10_UniformBody",material_slots=len(joined.data.materials),
                editable_parts=len(parts),raised_trim_parts=len(art.objects),triangles=len(joined.data.polygons))
    marker=dest/"R11_SurfaceReady.json"
    temp=marker.with_suffix(".tmp")
    temp.write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")
    temp.replace(marker)
    print("R11_EXTERIOR",record,flush=True)


if __name__=="__main__":
    parent,output=sys.argv[sys.argv.index("--")+1:]
    export(Path(parent).resolve(),Path(output).resolve())
